from contextlib import contextmanager
from pathlib import Path
import sqlite3
import time
from typing import Literal

from decimal import Decimal
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from forms import ProductInput, StatusInput, WantedPostInput, WantedResponseInput, ReviewInput

ROOT = Path(__file__).resolve().parent
FILE = ROOT.parent / 'data' / 'CampusMarket.sqlite3'
from market_assistant import router as assistant_router

app = FastAPI(title='校园集市 SQLite 教室版', docs_url=None, redoc_url=None)
app.include_router(assistant_router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1'])


@contextmanager
def db(write=False):
    mode = 'rw' if write else 'ro'
    c = sqlite3.connect(FILE.as_uri() + '?mode=' + mode, uri=True, timeout=8)
    c.row_factory = sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if write:
            c.execute('BEGIN IMMEDIATE')
        yield c
        c.commit()
    finally:
        c.close()


def identity(header):
    user = header or 'demo-gaoyu'
    if user not in ('demo-gaoyu', 'demo-2'):
        raise HTTPException(400, '无效的演示身份')
    return user


def as_product(row):
    p = dict(row)
    p['price'] = f"{p.pop('price_cents') / 100:.2f}"
    return p


@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')


@app.get('/product-art.js', include_in_schema=False)
def product_art():
    return FileResponse(ROOT/'product-art.js', media_type='text/javascript')


@app.get('/sql')
def console():
    return FileResponse(ROOT/'sql.html')


@app.get('/er')
def diagram():
    return FileResponse(ROOT.parent/'图表'/'校园集市_E-R图_答辩投影.png', media_type='image/png')


@app.get('/er/zh')
def diagram_chinese():
    return FileResponse(ROOT.parent/'图表'/'校园集市_E-R图_中文版.png', media_type='image/png')


@app.get('/api/health')
def health():
    with db() as c:
        c.execute('SELECT id FROM Users LIMIT 1').fetchall()
    return {'status':'ok', 'database':FILE.name, 'engine':'SQLite'}


@app.get('/api/users')
def users():
    with db() as c:
        return [dict(r) for r in c.execute('SELECT id, display_name AS name FROM Users WHERE is_demo=1 ORDER BY id')]


@app.get('/api/products')
def products(mine: bool=False, include_sold: bool=False, campus: str='', q: str='', x_demo_user: str|None=Header(None), category: str = '', max_price: Decimal | None = Query(default=None, ge=0, le=999999)):
    user = identity(x_demo_user)
    if mine:
        conditions, args = ['owner_id=?'], [user]
    else:
        conditions, args = ["status<>'off_shelf'" if include_sold else "status='on_sale'"], []
    if campus:
        conditions.append('campus=?')
        args.append(campus)
    if category:
        conditions.append('category = ?')
        args.append(category)
    if max_price is not None:
        conditions.append('price_cents <= ?')
        args.append(int(max_price * 100))
    if q.strip():
        conditions.append('instr(title,?)>0')
        args.append(q.strip())
    with db() as c:
        return [as_product(r) for r in c.execute('SELECT * FROM Products WHERE '+' AND '.join(conditions)+' ORDER BY created_at DESC,id DESC', args)]


@app.get('/api/products/{pid}')
def product(pid: int, x_demo_user: str|None=Header(None)):
    with db() as c:
        row=c.execute("SELECT * FROM Products WHERE id=? AND (status<>'off_shelf' OR owner_id=?)",(pid,identity(x_demo_user))).fetchone()
        if row is None: raise HTTPException(404,'找不到商品')
        return as_product(row)


def product_values(p):
    return (p.title,p.category,p.condition,int(p.price*100),p.campus,p.description,p.image_data)


@app.post('/api/products', status_code=201)
def create(p: ProductInput,x_demo_user: str|None=Header(None)):
    with db(True) as c:
        pid=c.execute('INSERT INTO Products(title,category,condition,price_cents,campus,description,image_data,owner_id) VALUES(?,?,?,?,?,?,?,?)',(*product_values(p),identity(x_demo_user))).lastrowid
        return as_product(c.execute('SELECT * FROM Products WHERE id=?',(pid,)).fetchone())


@app.put('/api/products/{pid}')
def edit(pid:int,p:ProductInput,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        changed=c.execute("UPDATE Products SET title=?,category=?,condition=?,price_cents=?,campus=?,description=?,image_data=? WHERE id=? AND owner_id=? AND status IN ('on_sale','off_shelf')",(*product_values(p),pid,identity(x_demo_user))).rowcount
        if not changed: raise HTTPException(404,'无法编辑该商品')
        return as_product(c.execute('SELECT * FROM Products WHERE id=?',(pid,)).fetchone())


@app.patch('/api/products/{pid}/status')
def listing_state(pid:int,p:StatusInput,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        changed=c.execute("UPDATE Products SET status=? WHERE id=? AND owner_id=? AND status IN ('on_sale','off_shelf')",(p.status,pid,identity(x_demo_user))).rowcount
        if not changed: raise HTTPException(404,'无法操作该商品')
        return as_product(c.execute('SELECT * FROM Products WHERE id=?',(pid,)).fetchone())


@app.get('/api/favorites')
def favorites(x_demo_user:str|None=Header(None)):
    with db() as c:
        return [r[0] for r in c.execute('SELECT product_id FROM Favorites WHERE user_id=?',(identity(x_demo_user),))]


@app.get('/api/favorite-products')
def saved_products(x_demo_user:str|None=Header(None)):
    with db() as c:
        rows=c.execute('SELECT p.* FROM Products p JOIN Favorites f ON p.id=f.product_id WHERE f.user_id=? ORDER BY f.created_at DESC,p.id DESC',(identity(x_demo_user),))
        return [as_product(r) for r in rows]


@app.put('/api/favorites/{pid}',status_code=204)
def save(pid:int,x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    with db(True) as c:
        if not c.execute("SELECT id FROM Products WHERE id=? AND (status<>'off_shelf' OR owner_id=?)",(pid,user)).fetchone():
            raise HTTPException(404,'找不到商品')
        c.execute('INSERT INTO Favorites(user_id,product_id) VALUES(?,?) ON CONFLICT(user_id,product_id) DO NOTHING',(user,pid))


@app.delete('/api/favorites/{pid}',status_code=204)
def unsave(pid:int,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        c.execute('DELETE FROM Favorites WHERE user_id=? AND product_id=?',(identity(x_demo_user),pid))


Interest = Literal['教材书籍','数码电子','生活好物','运动出行','服饰配件']

@app.get('/api/interests')
def interests(x_demo_user: str|None=Header(None)):
    with db() as c:
        return [r[0] for r in c.execute('SELECT category FROM UserInterests WHERE user_id=? ORDER BY category',(identity(x_demo_user),))]

@app.put('/api/interests/{category}',status_code=204)
def follow(category:Interest,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        c.execute('INSERT INTO UserInterests VALUES(?,?) ON CONFLICT DO NOTHING',(identity(x_demo_user),category))

@app.delete('/api/interests/{category}',status_code=204)
def unfollow(category:Interest,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        c.execute('DELETE FROM UserInterests WHERE user_id=? AND category=?',(identity(x_demo_user),category))

POST_FIELDS = 'w.*,w.budget_cents/100.0 AS budget'
@app.get('/api/wanted-posts')
def wanted_posts(mine:bool=False,following:bool=False,x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    condition,args=('w.buyer_id=?',[user]) if mine else ("w.status='open'",[])
    if following:
        condition+=' AND w.category IN (SELECT category FROM UserInterests WHERE user_id=?)'
        args.append(user)
    with db() as c:
        return [dict(r) for r in c.execute(f'SELECT {POST_FIELDS},(SELECT COUNT(*) FROM WantedResponses WHERE wanted_post_id=w.id) AS response_count FROM WantedPosts w WHERE {condition} ORDER BY w.id DESC',args)]

@app.post('/api/wanted-posts',status_code=201)
def new_post(p:WantedPostInput,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        wid=c.execute('INSERT INTO WantedPosts(buyer_id,title,category,campus,budget_cents,description) VALUES(?,?,?,?,?,?)',(identity(x_demo_user),p.title,p.category,p.campus,int(p.budget*100),p.description)).lastrowid
        return dict(c.execute(f'SELECT {POST_FIELDS} FROM WantedPosts w WHERE id=?',(wid,)).fetchone())

def get_post(c,wid):
    row=c.execute(f'SELECT {POST_FIELDS} FROM WantedPosts w WHERE id=?',(wid,)).fetchone()
    if not row: raise HTTPException(404,'找不到求购')
    return row

@app.get('/api/wanted-posts/{wid}')
def post_detail(wid:int,x_demo_user:str|None=Header(None)):
    with db() as c:
        row=get_post(c,wid)
        if row['status']!='open' and row['buyer_id']!=identity(x_demo_user): raise HTTPException(403,'仅本人可查看')
        return dict(row)

@app.post('/api/wanted-posts/{wid}/close')
def close_post(wid:int,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        row=get_post(c,wid)
        if row['buyer_id']!=identity(x_demo_user): raise HTTPException(403,'仅发布者可关闭')
        if row['status']!='open': raise HTTPException(409,'只能关闭开放的求购')
        c.execute("UPDATE WantedPosts SET status='closed' WHERE id=?",(wid,))
        c.execute("UPDATE WantedResponses SET status='closed' WHERE wanted_post_id=? AND status='active'",(wid,))
        return {'status':'closed'}

@app.get('/api/products/{pid}/wanted-matches')
def matches(pid:int,x_demo_user:str|None=Header(None)):
    with db() as c:
        owner=c.execute('SELECT owner_id FROM Products WHERE id=?',(pid,)).fetchone()
        if not owner: raise HTTPException(404,'商品不存在')
        if owner[0]!=identity(x_demo_user): raise HTTPException(403,'仅卖家可查匹配')
        return [dict(r) for r in c.execute(f"""SELECT {POST_FIELDS},u.display_name AS buyer_name FROM WantedPosts w
          JOIN Users u ON u.id=w.buyer_id JOIN Products p ON p.category=w.category AND p.campus=w.campus
          WHERE p.id=? AND p.status='on_sale' AND w.status='open' AND w.buyer_id<>p.owner_id AND w.budget_cents>=p.price_cents
          AND NOT EXISTS(SELECT 1 FROM WantedResponses r WHERE r.product_id=p.id AND r.wanted_post_id=w.id) ORDER BY w.id DESC""",(pid,))]

@app.post('/api/wanted-posts/{wid}/responses',status_code=201)
def respond(wid:int,data:WantedResponseInput,x_demo_user:str|None=Header(None)):
    seller=identity(x_demo_user)
    with db(True) as c:
        w=get_post(c,wid)
        p=c.execute('SELECT * FROM Products WHERE id=?',(data.product_id,)).fetchone()
        if not p: raise HTTPException(404,'没有该商品')
        if p['owner_id']!=seller or w['buyer_id']==seller: raise HTTPException(403,'只能用自己的商品应征他人的求购')
        if p['status']!='on_sale' or w['status']!='open': raise HTTPException(409,'当前状态无法应征')
        if c.execute('SELECT 1 FROM WantedResponses WHERE wanted_post_id=? AND product_id=?',(wid,p['id'])).fetchone(): raise HTTPException(409,'这件商品已应征')
        rid=c.execute('INSERT INTO WantedResponses(wanted_post_id,product_id,seller_id) VALUES(?,?,?)',(wid,p['id'],seller)).lastrowid
        return dict(c.execute('SELECT * FROM WantedResponses WHERE id=?',(rid,)).fetchone())

@app.get('/api/wanted-posts/{wid}/responses')
def responses(wid:int,x_demo_user:str|None=Header(None)):
    with db() as c:
        if get_post(c,wid)['buyer_id']!=identity(x_demo_user): raise HTTPException(403,'只有买家可以查看')
        return [dict(r) for r in c.execute('SELECT r.*,p.title,p.category,p.price_cents/100.0 AS price,p.campus,p.status AS product_status FROM WantedResponses r JOIN Products p ON p.id=r.product_id WHERE r.wanted_post_id=? ORDER BY r.id',(wid,))]

@app.post('/api/orders/{oid}/review',status_code=201)
def review(oid:int,data:ReviewInput,x_demo_user:str|None=Header(None)):
    with db(True) as c:
        o=c.execute('SELECT buyer_id,status FROM Orders WHERE id=?',(oid,)).fetchone()
        if not o: raise HTTPException(404,'没有该订单')
        if o['buyer_id']!=identity(x_demo_user): raise HTTPException(403,'仅买家可评价')
        if o['status']!='completed': raise HTTPException(409,'交易尚未完成')
        if c.execute('SELECT 1 FROM Reviews WHERE order_id=?',(oid,)).fetchone(): raise HTTPException(409,'已经评价过')
        rid=c.execute('INSERT INTO Reviews(order_id,rating,comment) VALUES(?,?,?)',(oid,data.rating,data.comment.strip())).lastrowid
        return dict(c.execute('SELECT * FROM Reviews WHERE id=?',(rid,)).fetchone())

@app.get('/api/users/{uid}/reviews')
def seller_reviews(uid:str):
    with db() as c:
        rows=[dict(r) for r in c.execute('SELECT r.*,p.title,u.display_name AS buyer_name FROM Reviews r JOIN Orders o ON o.id=r.order_id JOIN Users u ON u.id=o.buyer_id JOIN Products p ON p.id=o.product_id WHERE o.seller_id=? ORDER BY r.id DESC',(uid,))]
        return {'count':len(rows),'average':sum(r['rating'] for r in rows)/len(rows) if rows else None,'reviews':rows}

@app.post('/api/products/{pid}/reserve',status_code=201)
def reserve(pid:int,wanted_response_id:int|None=None,x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    with db(True) as c:
        changed=c.execute("UPDATE Products SET status='reserved' WHERE id=? AND status='on_sale' AND owner_id<>? AND owner_id IN ('demo-2','demo-gaoyu')",(pid,user)).rowcount
        if not changed: raise HTTPException(409,'该商品不可预约')
        if wanted_response_id is not None:
            response=c.execute('SELECT * FROM WantedResponses WHERE id=?',(wanted_response_id,)).fetchone()
            if not response or response['product_id']!=pid or response['status']!='active':
                raise HTTPException(409,'应征状态已变化')
            w=get_post(c,response['wanted_post_id'])
            if w['buyer_id']!=user: raise HTTPException(403,'只有求购人可预约应征商品')
            if w['status']!='open': raise HTTPException(409,'求购已不可预约')
            c.execute("UPDATE WantedPosts SET status='reserved' WHERE id=?",(w['id'],))
            c.execute("UPDATE WantedResponses SET status='accepted' WHERE id=?",(wanted_response_id,))
        oid=c.execute("INSERT INTO Orders(product_id,buyer_id,seller_id,price_cents,status,wanted_response_id) SELECT id,?,owner_id,price_cents,'reserved',? FROM Products WHERE id=?",(user,wanted_response_id,pid)).lastrowid
        return {'order_id':oid}


@app.get('/api/orders')
def orders(x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    with db() as c:
        rows=c.execute('SELECT o.*,p.title,r.rating AS review_rating,r.comment AS review_comment FROM Orders o JOIN Products p ON p.id=o.product_id LEFT JOIN Reviews r ON r.order_id=o.id WHERE o.buyer_id=? OR o.seller_id=? ORDER BY o.id DESC',(user,user))
        return [as_product(r) for r in rows]


@app.post('/api/orders/{oid}/{action}')
def change_order(oid:int,action:Literal['cancel','complete'],x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    cancelled=action=='cancel'
    with db(True) as c:
        row=c.execute('SELECT * FROM Orders WHERE id=?',(oid,)).fetchone()
        if not row: raise HTTPException(404,'找不到订单')
        if row['seller_id']!=user and not (cancelled and row['buyer_id']==user):
            raise HTTPException(403,'无权操作此订单')
        if row['status']!='reserved': raise HTTPException(409,'订单已结束')
        changed=c.execute("UPDATE Products SET status=? WHERE id=? AND status='reserved'",('on_sale' if cancelled else 'sold',row['product_id'])).rowcount
        if not changed: raise HTTPException(409,'商品状态已变化')
        status='cancelled' if cancelled else 'completed'
        c.execute("UPDATE Orders SET status=?,updated_at=strftime('%Y-%m-%dT%H:%M:%f','now','localtime') WHERE id=?",(status,oid))
        rid=row['wanted_response_id']
        if rid is not None:
            wid=c.execute('SELECT wanted_post_id FROM WantedResponses WHERE id=?',(rid,)).fetchone()[0]
            c.execute('UPDATE WantedPosts SET status=? WHERE id=?',('open' if cancelled else 'fulfilled',wid))
            if cancelled:
                c.execute("UPDATE WantedResponses SET status='active' WHERE id=?",(rid,))
            else:
                c.execute("UPDATE WantedResponses SET status='closed' WHERE wanted_post_id=? AND status='active'",(wid,))
        return {'status':status}


@app.get('/api/overview')
def overview():
    with db() as c:
        counts=dict(c.execute('SELECT status,count(*) FROM Products GROUP BY status'))
        n,cents=c.execute("SELECT count(*),coalesce(sum(price_cents),0) FROM Orders WHERE status='completed'").fetchone()
        def grouped(field):
            return [dict(r) for r in c.execute(f'SELECT {field} AS name,count(*) AS count FROM Products GROUP BY {field} ORDER BY count DESC,name')]
        return {'on_sale':counts.get('on_sale',0),'reserved':counts.get('reserved',0),'completed_orders':n,'completed_amount':cents/100,'categories':grouped('category'),'campuses':grouped('campus')}


class Query(BaseModel):
    sql: str=Field(min_length=1,max_length=16000)


def read_access(action, arg1, arg2, database, source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in ('Users','Products','Orders','Favorites','WantedPosts','WantedResponses','Reviews','UserInterests','sqlite_master'):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2 in ('count','sum','min','max','avg','round','coalesce','ifnull','length','substr','strftime','date','datetime','lower','upper','abs','typeof','like','instr','printf'):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


@app.post('/api/query')
def query(body:Query):
    try:
        with db() as c:
            c.set_authorizer(read_access)
            deadline=time.monotonic()+3
            c.set_progress_handler(lambda: int(time.monotonic()>deadline),2000)
            c.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,16_000_000)
            cur=c.execute(body.sql)
            if not cur.description: raise HTTPException(400,'请输入一条 SELECT 查询。')
            rows=cur.fetchmany(201)
            return {'columns':[col[0] for col in cur.description],
                    'rows':[[v[:500]+'…' if isinstance(v,str) and len(v)>500 else v for v in r] for r in rows[:200]],
                    'truncated':len(rows)>200}
    except sqlite3.Error as error:
        raise HTTPException(400,'查询未执行：'+str(error)) from error
