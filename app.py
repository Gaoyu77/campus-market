import os
from contextlib import contextmanager
from decimal import Decimal
from typing import Literal

import pyodbc
from fastapi import FastAPI, HTTPException, Query, Header
from pydantic import BaseModel, Field, field_validator
from fastapi.responses import FileResponse
from pathlib import Path

from market_assistant import router as assistant_router

app = FastAPI(title='同学集市 API', version='0.1')
app.include_router(assistant_router)
DB_SERVER = os.environ.get('MARKET_DB_SERVER', 'localhost')
DB_NAME = os.environ.get('MARKET_DB_NAME', 'CampusMarket')
DEMO_OWNER = 'demo-gaoyu'
DEMO_USERS = {'demo-gaoyu': '小高同学', 'demo-2': '小张同学'}


def identity(value: str | None):
    user = value or DEMO_OWNER
    if user not in DEMO_USERS:
        raise HTTPException(400, '无效的演示身份')
    return user


@app.get('/', include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / 'index.html')


@app.get('/product-art.js', include_in_schema=False)
def product_art():
    return FileResponse(Path(__file__).with_name('product-art.js'), media_type='text/javascript')


@contextmanager
def db():
    connection = pyodbc.connect(f'DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={DB_SERVER};DATABASE={DB_NAME};Trusted_Connection=yes;TrustServerCertificate=yes;')
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


class ProductInput(BaseModel):
    title: str = Field(min_length=1, max_length=45)
    category: str = Field(min_length=1, max_length=30)
    condition: Literal['全新未用', '几乎全新', '正常使用']
    price: Decimal = Field(ge=0, le=999999, decimal_places=2)
    campus: Literal['东校区', '西校区', '南校区']
    description: str = Field(min_length=1, max_length=1000)
    image_data: str | None = Field(default=None, max_length=14_000_000)

    @field_validator('title', 'description', 'category')
    @classmethod
    def nonblank(cls, value):
        value = value.strip()
        if not value:
            raise ValueError('不能只填写空格')
        return value

    @field_validator('image_data')
    @classmethod
    def image_type(cls, value):
        if value is not None and not value.startswith(('data:image/jpeg;base64,', 'data:image/png;base64,', 'data:image/webp;base64,')):
            raise ValueError('图片须为 JPEG、PNG 或 WebP 数据')
        return value


class StatusInput(BaseModel):
    status: Literal['on_sale', 'off_shelf']


class WantedPostInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=30)
    campus: Literal['东校区', '西校区', '南校区']
    budget: Decimal = Field(ge=0, le=999999, decimal_places=2)
    description: str = Field(min_length=1, max_length=500)

    @field_validator('title', 'description', 'category')
    @classmethod
    def wanted_nonblank(cls, value):
        value = value.strip()
        if not value:
            raise ValueError('不能只填写空格')
        return value


class WantedResponseInput(BaseModel):
    product_id: int = Field(gt=0)


class ReviewInput(BaseModel):
    rating: int = Field(ge=1, le=5, strict=True)
    comment: str = Field(default='', max_length=500)


FIELDS = 'id,owner_id,title,category,condition,price,campus,description,image_data,status,created_at'


def serialize(row):
    return dict(zip(FIELDS.split(','), row))


@app.get('/api/health')
def health():
    with db() as conn:
        name = conn.cursor().execute('SELECT DB_NAME()').fetchval()
    return {'status': 'ok', 'database': name}


@app.get('/api/users')
def users():
    with db() as conn:
        return [{'id': r.id, 'name': r.display_name} for r in conn.cursor().execute('SELECT id,display_name FROM dbo.Users WHERE is_demo=1 ORDER BY id').fetchall()]


@app.get('/api/favorites')
def favorites(x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        return [r.product_id for r in conn.cursor().execute('SELECT product_id FROM dbo.Favorites WHERE user_id=?', identity(x_demo_user)).fetchall()]


@app.put('/api/favorites/{product_id}', status_code=204)
def add_favorite(product_id: int, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        row = c.execute("SELECT id FROM dbo.Products WHERE id=? AND (status<>'off_shelf' OR owner_id=?)", product_id, user).fetchone()
        if not row:
            raise HTTPException(404, '商品不存在')
        c.execute('IF NOT EXISTS (SELECT 1 FROM dbo.Favorites WITH (UPDLOCK,HOLDLOCK) WHERE user_id=? AND product_id=?) INSERT dbo.Favorites(user_id,product_id) VALUES (?,?)', user, product_id, user, product_id)


@app.delete('/api/favorites/{product_id}', status_code=204)
def remove_favorite(product_id: int, x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        conn.cursor().execute('DELETE FROM dbo.Favorites WHERE user_id=? AND product_id=?', identity(x_demo_user), product_id)


@app.get('/api/favorite-products')
def favorite_products(x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        fields = ','.join('p.' + field for field in FIELDS.split(','))
        rows = conn.cursor().execute(f'SELECT {fields} FROM dbo.Favorites f JOIN dbo.Products p ON p.id=f.product_id WHERE f.user_id=? ORDER BY f.created_at DESC, p.id DESC', user).fetchall()
        return [serialize(row) for row in rows]


@app.get('/api/overview')
def overview():
    with db() as conn:
        c = conn.cursor()
        counts = {r.status:r.total for r in c.execute('SELECT status, COUNT(*) AS total FROM dbo.Products GROUP BY status').fetchall()}
        orders = c.execute("SELECT COUNT(*) AS total, COALESCE(SUM(price),0) AS amount FROM dbo.Orders WHERE status='completed'").fetchone()
        categories = [{'name':r.category,'count':r.total} for r in c.execute('SELECT category,COUNT(*) AS total FROM dbo.Products GROUP BY category ORDER BY total DESC,category').fetchall()]
        campuses = [{'name':r.campus,'count':r.total} for r in c.execute('SELECT campus,COUNT(*) AS total FROM dbo.Products GROUP BY campus ORDER BY total DESC,campus').fetchall()]
        return {'on_sale':counts.get('on_sale',0),'reserved':counts.get('reserved',0),'completed_orders':orders.total,'completed_amount':orders.amount,'categories':categories,'campuses':campuses}


@app.get('/api/products')
def products(mine: bool = False, include_sold: bool = False, q: str = Query(default='', max_length=100), campus: str = '', x_demo_user: str | None = Header(default=None), category: str = '', max_price: Decimal | None = Query(default=None, ge=0, le=999999)):
    user = identity(x_demo_user)
    clauses = ['owner_id = ?'] if mine else ["status IN ('on_sale','reserved','sold')" if include_sold else "status = 'on_sale'"]
    args = [user] if mine else []
    if campus:
        clauses.append('campus = ?')
        args.append(campus)
    if category:
        clauses.append('category = ?')
        args.append(category)
    if max_price is not None:
        clauses.append('price <= ?')
        args.append(max_price)
    if q.strip():
        clauses.append('CHARINDEX(?, title) > 0')
        args.append(q.strip())
    with db() as conn:
        rows = conn.cursor().execute(f"SELECT {FIELDS} FROM dbo.Products WHERE {' AND '.join(clauses)} ORDER BY created_at DESC, id DESC", *args).fetchall()
        return [serialize(row) for row in rows]


@app.get('/api/products/{product_id}')
def product(product_id: int, x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        row = conn.cursor().execute(f'SELECT {FIELDS} FROM dbo.Products WHERE id=? AND (status <> ? OR owner_id=?)', product_id, 'off_shelf', identity(x_demo_user)).fetchone()
        if not row:
            raise HTTPException(404, '商品不存在')
        return serialize(row)


@app.post('/api/products', status_code=201)
def create_product(data: ProductInput, x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        row = conn.cursor().execute(f'INSERT dbo.Products (owner_id,title,category,condition,price,campus,description,image_data) OUTPUT {", ".join("INSERTED." + f for f in FIELDS.split(","))} VALUES (?,?,?,?,?,?,?,?)', identity(x_demo_user), data.title, data.category, data.condition, data.price, data.campus, data.description, data.image_data).fetchone()
        return serialize(row)


@app.put('/api/products/{product_id}')
def update_product(product_id: int, data: ProductInput, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        cursor = conn.cursor().execute("UPDATE dbo.Products SET title=?,category=?,condition=?,price=?,campus=?,description=?,image_data=? WHERE id=? AND owner_id=? AND status IN ('on_sale','off_shelf')", data.title, data.category, data.condition, data.price, data.campus, data.description, data.image_data, product_id, user)
        if cursor.rowcount != 1:
            raise HTTPException(404, '商品不存在或不可编辑')
    return product(product_id, user)


@app.patch('/api/products/{product_id}/status')
def change_status(product_id: int, data: StatusInput, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        cursor = conn.cursor().execute("UPDATE dbo.Products SET status=? WHERE id=? AND owner_id=? AND status IN ('on_sale','off_shelf')", data.status, product_id, user)
        if cursor.rowcount != 1:
            raise HTTPException(404, '商品不存在或不可操作')
    return product(product_id, user)


@app.get('/api/orders')
def orders(x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        rows = conn.cursor().execute('SELECT o.id,o.product_id,p.title,o.buyer_id,o.seller_id,o.price,o.status,o.created_at,o.wanted_response_id,r.rating,r.comment FROM dbo.Orders o JOIN dbo.Products p ON p.id=o.product_id LEFT JOIN dbo.Reviews r ON r.order_id=o.id WHERE o.buyer_id=? OR o.seller_id=? ORDER BY o.id DESC', user, user).fetchall()
        return [dict(zip(('id','product_id','title','buyer_id','seller_id','price','status','created_at','wanted_response_id','review_rating','review_comment'), row)) for row in rows]


@app.post('/api/orders/{order_id}/review', status_code=201)
def create_review(order_id: int, data: ReviewInput, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        order = c.execute('SELECT buyer_id,status FROM dbo.Orders WITH (UPDLOCK,HOLDLOCK) WHERE id=?', order_id).fetchone()
        if not order:
            raise HTTPException(404, '订单不存在')
        if order.buyer_id != user:
            raise HTTPException(403, '只有本笔订单的买家可以评价')
        if order.status != 'completed':
            raise HTTPException(409, '交易完成后才能评价')
        if c.execute('SELECT id FROM dbo.Reviews WHERE order_id=?', order_id).fetchone():
            raise HTTPException(409, '这笔订单已经评价过了')
        row = c.execute('INSERT dbo.Reviews(order_id,rating,comment) OUTPUT INSERTED.id,INSERTED.order_id,INSERTED.rating,INSERTED.comment,INSERTED.created_at VALUES (?,?,?)', order_id, data.rating, data.comment.strip()).fetchone()
        return dict(zip(('id','order_id','rating','comment','created_at'), row))


@app.get('/api/users/{user_id}/reviews')
def seller_reviews(user_id: str):
    with db() as conn:
        c = conn.cursor()
        if not c.execute('SELECT id FROM dbo.Users WHERE id=?', user_id).fetchone():
            raise HTTPException(404, '用户不存在')
        rows = c.execute('SELECT r.id,r.order_id,r.rating,r.comment,r.created_at,u.display_name,p.title,AVG(CAST(r.rating AS DECIMAL(4,2))) OVER () AS average_rating FROM dbo.Reviews r JOIN dbo.Orders o ON o.id=r.order_id JOIN dbo.Users u ON u.id=o.buyer_id JOIN dbo.Products p ON p.id=o.product_id WHERE o.seller_id=? ORDER BY r.created_at DESC,r.id DESC', user_id).fetchall()
        fields = ('id','order_id','rating','comment','created_at','buyer_name','title')
        return {'count': len(rows), 'average': rows[0].average_rating if rows else None,
                'reviews': [dict(zip(fields, row)) for row in rows]}


@app.get('/api/products/{product_id}/wanted-matches')
def wanted_matches(product_id: int, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        product = c.execute('SELECT owner_id FROM dbo.Products WHERE id=?', product_id).fetchone()
        if not product:
            raise HTTPException(404, '商品不存在')
        if product.owner_id != user:
            raise HTTPException(403, '只能为自己的商品查找求购')
        rows = c.execute("""SELECT w.id,w.buyer_id,w.title,w.category,w.campus,w.budget,w.description,u.display_name
            FROM dbo.Products p JOIN dbo.WantedPosts w
              ON w.category=p.category AND w.campus=p.campus AND w.budget>=p.price
            JOIN dbo.Users u ON u.id=w.buyer_id
            WHERE p.id=? AND p.status='on_sale' AND w.status='open' AND w.buyer_id<>p.owner_id
              AND NOT EXISTS (SELECT 1 FROM dbo.WantedResponses r WHERE r.wanted_post_id=w.id AND r.product_id=p.id)
            ORDER BY w.created_at DESC,w.id DESC""", product_id).fetchall()
        return [dict(zip(('id','buyer_id','title','category','campus','budget','description','buyer_name'), row)) for row in rows]


InterestCategory = Literal['教材书籍', '数码电子', '生活好物', '运动出行', '服饰配件']


@app.get('/api/interests')
def interests(x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        rows = conn.cursor().execute('SELECT category FROM dbo.UserInterests WHERE user_id=? ORDER BY category', identity(x_demo_user))
        return [r.category for r in rows]


@app.put('/api/interests/{category}', status_code=204)
def follow_category(category: InterestCategory, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        conn.cursor().execute('''IF NOT EXISTS (SELECT 1 FROM dbo.UserInterests WITH (UPDLOCK,HOLDLOCK)
                                 WHERE user_id=? AND category=?)
                                 INSERT dbo.UserInterests(user_id,category) VALUES (?,?)''',
                              user, category, user, category)


@app.delete('/api/interests/{category}', status_code=204)
def unfollow_category(category: InterestCategory, x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        conn.cursor().execute('DELETE FROM dbo.UserInterests WHERE user_id=? AND category=?', identity(x_demo_user), category)


@app.get('/api/wanted-posts')
def wanted_posts(mine: bool = False, category: str = '', campus: str = '', budget_max: Decimal | None = Query(default=None, ge=0), x_demo_user: str | None = Header(default=None), following: bool = False):
    clauses = ['buyer_id=?'] if mine else ["status='open'"]
    args = [identity(x_demo_user)] if mine else []
    if following:
        clauses.append('EXISTS (SELECT 1 FROM dbo.UserInterests i WHERE i.user_id=? AND i.category=wp.category)')
        args.append(identity(x_demo_user))
    if category:
        clauses.append('category=?')
        args.append(category)
    if campus:
        clauses.append('campus=?')
        args.append(campus)
    if budget_max is not None:
        clauses.append('budget<=?')
        args.append(budget_max)
    with db() as conn:
        rows = conn.cursor().execute(
            f"SELECT id,buyer_id,title,category,campus,budget,description,status,created_at,(SELECT COUNT(*) FROM dbo.WantedResponses r WHERE r.wanted_post_id=wp.id) AS response_count FROM dbo.WantedPosts wp WHERE {' AND '.join(clauses)} ORDER BY created_at DESC,id DESC",
            *args,
        ).fetchall()
        fields = ('id','buyer_id','title','category','campus','budget','description','status','created_at','response_count')
        return [dict(zip(fields, row)) for row in rows]


@app.post('/api/wanted-posts', status_code=201)
def create_wanted_post(data: WantedPostInput, x_demo_user: str | None = Header(default=None)):
    with db() as conn:
        row = conn.cursor().execute(
            'INSERT dbo.WantedPosts(buyer_id,title,category,campus,budget,description) OUTPUT INSERTED.id,INSERTED.buyer_id,INSERTED.title,INSERTED.category,INSERTED.campus,INSERTED.budget,INSERTED.description,INSERTED.status,INSERTED.created_at VALUES (?,?,?,?,?,?)',
            identity(x_demo_user), data.title, data.category, data.campus, data.budget, data.description,
        ).fetchone()
        return dict(zip(('id','buyer_id','title','category','campus','budget','description','status','created_at'), row))


@app.get('/api/wanted-posts/{wanted_post_id}')
def wanted_post(wanted_post_id: int, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        row = conn.cursor().execute(
            "SELECT id,buyer_id,title,category,campus,budget,description,status,created_at FROM dbo.WantedPosts WHERE id=? AND (status='open' OR buyer_id=?)",
            wanted_post_id, user,
        ).fetchone()
        if not row:
            raise HTTPException(404, '求购信息不存在或已关闭')
        return dict(zip(('id','buyer_id','title','category','campus','budget','description','status','created_at'), row))


@app.get('/api/wanted-posts/{wanted_post_id}/responses')
def wanted_responses(wanted_post_id: int, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        owner = conn.cursor().execute('SELECT buyer_id FROM dbo.WantedPosts WHERE id=?', wanted_post_id).fetchone()
        if not owner:
            raise HTTPException(404, '求购信息不存在')
        if owner.buyer_id != user:
            raise HTTPException(403, '只有求购人可以查看应征列表')
        rows = conn.cursor().execute(
            'SELECT r.id,r.wanted_post_id,r.product_id,r.seller_id,r.status,r.created_at,p.title,p.category,p.price,p.campus,p.status AS product_status FROM dbo.WantedResponses r JOIN dbo.Products p ON p.id=r.product_id WHERE r.wanted_post_id=? ORDER BY r.created_at,r.id',
            wanted_post_id,
        ).fetchall()
        fields = ('id','wanted_post_id','product_id','seller_id','status','created_at','title','category','price','campus','product_status')
        return [dict(zip(fields, row)) for row in rows]


@app.post('/api/wanted-posts/{wanted_post_id}/responses', status_code=201)
def create_wanted_response(wanted_post_id: int, data: WantedResponseInput, x_demo_user: str | None = Header(default=None)):
    seller = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        row = c.execute(
            'SELECT wp.buyer_id AS buyer_id,wp.status AS wanted_status,p.owner_id AS owner_id,p.status AS product_status FROM dbo.WantedPosts wp JOIN dbo.Products p ON p.id=? WHERE wp.id=?',
            data.product_id, wanted_post_id,
        ).fetchone()
        if not row:
            raise HTTPException(404, '求购信息或商品不存在')
        if row.buyer_id == seller or row.owner_id != seller:
            raise HTTPException(403, '只能用自己的商品应征他人的求购')
        if row.wanted_status != 'open' or row.product_status != 'on_sale':
            raise HTTPException(409, '求购已不可应征，或商品不在售')
        exists = c.execute('SELECT id FROM dbo.WantedResponses WHERE wanted_post_id=? AND product_id=?', wanted_post_id, data.product_id).fetchone()
        if exists:
            raise HTTPException(409, '这件商品已经应征过该求购')
        response = c.execute(
            'INSERT dbo.WantedResponses(wanted_post_id,product_id,seller_id) OUTPUT INSERTED.id,INSERTED.wanted_post_id,INSERTED.product_id,INSERTED.seller_id,INSERTED.status,INSERTED.created_at VALUES (?,?,?)',
            wanted_post_id, data.product_id, seller,
        ).fetchone()
        return dict(zip(('id','wanted_post_id','product_id','seller_id','status','created_at'), response))


@app.post('/api/wanted-posts/{wanted_post_id}/close')
def close_wanted_post(wanted_post_id: int, x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        row = c.execute('SELECT buyer_id,status FROM dbo.WantedPosts WHERE id=?', wanted_post_id).fetchone()
        if not row:
            raise HTTPException(404, '求购信息不存在')
        if row.buyer_id != user:
            raise HTTPException(403, '只有求购人可以关闭求购')
        if row.status != 'open':
            raise HTTPException(409, '只有尚未预约的求购可以手动关闭')
        closed = c.execute("UPDATE dbo.WantedPosts SET status='closed' OUTPUT INSERTED.id WHERE id=? AND status='open'", wanted_post_id).fetchone()
        if not closed:
            raise HTTPException(409, '求购状态已变化')
        c.execute("UPDATE dbo.WantedResponses SET status='closed' WHERE wanted_post_id=? AND status='active'", wanted_post_id)
        return {'status': 'closed'}


@app.post('/api/products/{product_id}/reserve', status_code=201)
def reserve(product_id: int, wanted_response_id: int | None = None, x_demo_user: str | None = Header(default=None)):
    buyer = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        response = None
        if wanted_response_id is not None:
            response = c.execute(
                'SELECT r.wanted_post_id,r.product_id,r.seller_id,r.status AS response_status,wp.buyer_id,wp.status AS wanted_status FROM dbo.WantedResponses r JOIN dbo.WantedPosts wp ON wp.id=r.wanted_post_id WHERE r.id=?',
                wanted_response_id,
            ).fetchone()
            if not response:
                raise HTTPException(404, '应征记录不存在')
            if response.buyer_id != buyer:
                raise HTTPException(403, '只有求购人可以预约应征商品')
            if response.product_id != product_id:
                raise HTTPException(409, '应征记录与当前商品不匹配')
            if response.response_status != 'active' or response.wanted_status != 'open':
                raise HTTPException(409, '求购或应征状态已变化')
        row = c.execute("UPDATE dbo.Products SET status='reserved' OUTPUT INSERTED.owner_id,INSERTED.price WHERE id=? AND status='on_sale' AND owner_id<>? AND owner_id IN ('demo-gaoyu','demo-2')", product_id, buyer).fetchone()
        if not row:
            raise HTTPException(409, '商品不可预约，或不能预约自己的商品')
        if response:
            post = c.execute("UPDATE dbo.WantedPosts SET status='reserved' OUTPUT INSERTED.id WHERE id=? AND buyer_id=? AND status='open'", response.wanted_post_id, buyer).fetchone()
            if not post:
                raise HTTPException(409, '求购已被其他预约占用或关闭')
            accepted = c.execute("UPDATE dbo.WantedResponses SET status='accepted' OUTPUT INSERTED.id WHERE id=? AND product_id=? AND seller_id=? AND status='active'", wanted_response_id, product_id, row.owner_id).fetchone()
            if not accepted:
                raise HTTPException(409, '应征状态已变化')
            order = c.execute("INSERT dbo.Orders(product_id,buyer_id,seller_id,price,status,wanted_response_id) OUTPUT INSERTED.id VALUES (?,?,?,?,'reserved',?)", product_id, buyer, row.owner_id, row.price, wanted_response_id).fetchval()
        else:
            order = c.execute("INSERT dbo.Orders(product_id,buyer_id,seller_id,price,status) OUTPUT INSERTED.id VALUES (?,?,?,?,'reserved')", product_id, buyer, row.owner_id, row.price).fetchval()
        return {'order_id': order}


@app.post('/api/orders/{order_id}/{action}')
def change_order(order_id: int, action: Literal['cancel', 'complete'], x_demo_user: str | None = Header(default=None)):
    user = identity(x_demo_user)
    with db() as conn:
        c = conn.cursor()
        # Update the product first in every transaction to keep lock order consistent.
        row = c.execute('SELECT product_id FROM dbo.Orders WHERE id=?', order_id).fetchone()
        if not row:
            raise HTTPException(404, '订单不存在')
        p = c.execute("UPDATE dbo.Products SET status=? OUTPUT INSERTED.id WHERE id=? AND status='reserved'", 'on_sale' if action == 'cancel' else 'sold', row.product_id).fetchone()
        if not p:
            raise HTTPException(409, '订单状态已变化')
        o = c.execute("UPDATE dbo.Orders SET status=?,updated_at=SYSDATETIME() OUTPUT INSERTED.wanted_response_id WHERE id=? AND status='reserved' AND (seller_id=? OR (?='cancel' AND buyer_id=?))", 'cancelled' if action == 'cancel' else 'completed', order_id, user, action, user).fetchone()
        if not o:
            raise HTTPException(403, '无权操作或订单已结束')
        if o.wanted_response_id is not None:
            if action == 'cancel':
                response = c.execute("UPDATE dbo.WantedResponses SET status='active' OUTPUT INSERTED.wanted_post_id WHERE id=? AND status='accepted'", o.wanted_response_id).fetchone()
                if not response or not c.execute("UPDATE dbo.WantedPosts SET status='open' OUTPUT INSERTED.id WHERE id=? AND status='reserved'", response.wanted_post_id).fetchone():
                    raise HTTPException(409, '求购关联状态已变化')
            else:
                post = c.execute("UPDATE dbo.WantedPosts SET status='fulfilled' OUTPUT INSERTED.id WHERE id=(SELECT wanted_post_id FROM dbo.WantedResponses WHERE id=?) AND status='reserved'", o.wanted_response_id).fetchone()
                if not post:
                    raise HTTPException(409, '求购关联状态已变化')
                c.execute("UPDATE dbo.WantedResponses SET status='closed' WHERE wanted_post_id=? AND status='active'", post.id)
        return {'status': 'cancelled' if action == 'cancel' else 'completed'}
