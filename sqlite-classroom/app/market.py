from contextlib import contextmanager
from pathlib import Path
import sqlite3
import time
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from forms import ProductInput, StatusInput

ROOT = Path(__file__).resolve().parent
FILE = ROOT.parent / 'data' / 'CampusMarket.sqlite3'
app = FastAPI(title='校园集市 SQLite 教室版', docs_url=None, redoc_url=None)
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
def products(mine: bool=False, include_sold: bool=False, campus: str='', q: str='', x_demo_user: str|None=Header(None)):
    user = identity(x_demo_user)
    if mine:
        conditions, args = ['owner_id=?'], [user]
    else:
        conditions, args = ["status<>'off_shelf'" if include_sold else "status='on_sale'"], []
    if campus:
        conditions.append('campus=?')
        args.append(campus)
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


@app.post('/api/products/{pid}/reserve',status_code=201)
def reserve(pid:int,x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    with db(True) as c:
        changed=c.execute("UPDATE Products SET status='reserved' WHERE id=? AND status='on_sale' AND owner_id<>? AND owner_id IN ('demo-2','demo-gaoyu')",(pid,user)).rowcount
        if not changed: raise HTTPException(409,'该商品不可预约')
        oid=c.execute("INSERT INTO Orders(product_id,buyer_id,seller_id,price_cents,status) SELECT id,?,owner_id,price_cents,'reserved' FROM Products WHERE id=?",(user,pid)).lastrowid
        return {'order_id':oid}


@app.get('/api/orders')
def orders(x_demo_user:str|None=Header(None)):
    user=identity(x_demo_user)
    with db() as c:
        rows=c.execute('SELECT o.*,p.title FROM Orders o JOIN Products p ON p.id=o.product_id WHERE o.buyer_id=? OR o.seller_id=? ORDER BY o.id DESC',(user,user))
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
    if action == sqlite3.SQLITE_READ and arg1 in ('Users','Products','Orders','Favorites','sqlite_master'):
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
