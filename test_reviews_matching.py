from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyodbc
import pytest
from fastapi.testclient import TestClient

from app import app, db


client = TestClient(app)
buyer = {'X-Demo-User': 'demo-gaoyu'}
seller = {'X-Demo-User': 'demo-2'}
product_data = dict(title='评价与匹配测试教材', category='教材书籍', condition='正常使用',
                    price='25.00', campus='东校区', description='测试用教材')
wanted_data = dict(title='匹配测试求购', category='教材书籍', campus='东校区',
                   budget='25.00', description='希望书页完整')


@pytest.fixture
def records():
    products, posts = [], []

    def create(kind, headers, **changes):
        data = product_data if kind == 'products' else wanted_data
        result = client.post('/api/' + kind, json={**data, **changes}, headers=headers)
        assert result.status_code == 201, result.text
        identifier = result.json()['id']
        (products if kind == 'products' else posts).append(identifier)
        return identifier

    yield create
    with db() as conn:
        c = conn.cursor()
        for identifier in products:
            if c.execute("SELECT OBJECT_ID('dbo.Reviews','U')").fetchval():
                c.execute('DELETE r FROM dbo.Reviews r JOIN dbo.Orders o ON o.id=r.order_id WHERE o.product_id=?', identifier)
            c.execute('DELETE FROM dbo.Orders WHERE product_id=?', identifier)
            c.execute('DELETE FROM dbo.WantedResponses WHERE product_id=?', identifier)
            c.execute('DELETE FROM dbo.Products WHERE id=?', identifier)
        for identifier in posts:
            c.execute('DELETE FROM dbo.WantedPosts WHERE id=?', identifier)


def book(product_id):
    result = client.post(f'/api/products/{product_id}/reserve', headers=buyer)
    assert result.status_code == 201, result.text
    return result.json()['order_id']


def test_only_buyer_can_review_completed_order_once(records):
    pid = records('products', seller)
    oid = book(pid)
    url = f'/api/orders/{oid}/review'
    payload = {'rating': 5, 'comment': '教材干净，交接顺利'}
    assert client.post(url, json=payload, headers=buyer).status_code == 409
    client.post(f'/api/orders/{oid}/cancel', headers=buyer)
    assert client.post(url, json=payload, headers=buyer).status_code == 409
    oid = book(pid)
    url = f'/api/orders/{oid}/review'
    assert client.post(f'/api/orders/{oid}/complete', headers=seller).status_code == 200
    assert client.post(url, json=payload, headers=seller).status_code == 403
    assert client.post('/api/orders/-1/review', json=payload, headers=buyer).status_code == 404
    for rating in (0, 6, 2.5):
        assert client.post(url, json={**payload, 'rating': rating}, headers=buyer).status_code == 422
    assert client.post(url, json={**payload, 'comment': '字' * 501}, headers=buyer).status_code == 422
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(url, json=payload, headers=buyer), range(2)))
    assert sorted(r.status_code for r in results) == [201, 409]
    rows = client.get('/api/orders', headers=buyer).json()
    order = next(o for o in rows if o['id'] == oid)
    assert (order['review_rating'], order['review_comment']) == (5, payload['comment'])
    with db() as conn:
        row = conn.cursor().execute('SELECT COUNT(*) FROM dbo.Reviews WHERE order_id=?', oid).fetchval()
        assert row == 1


def test_seller_reviews_derive_names_and_average_from_orders(records):
    before = client.get('/api/users/demo-2/reviews')
    assert before.status_code == 200
    old = before.json()
    for rating in (3, 5):
        oid = book(records('products', seller))
        client.post(f'/api/orders/{oid}/complete', headers=seller)
        result = client.post(f'/api/orders/{oid}/review', headers=buyer,
                             json={'rating': rating, 'comment': '真实成交评价'})
        assert result.status_code == 201, result.text
    data = client.get('/api/users/demo-2/reviews').json()
    assert data['count'] == old['count'] + 2
    old_sum = sum(r['rating'] for r in old['reviews'])
    assert float(data['average']) == pytest.approx((old_sum + 8) / data['count'], abs=0.005)
    assert data['reviews'][0]['buyer_name'] == '小高同学'
    assert data['reviews'][0]['title'] == product_data['title']
    assert client.get('/api/users/no-such-user/reviews').status_code == 404


def test_matching_filters_budget_campus_category_owner_and_existing_response(records):
    pid = records('products', seller)
    match_id = records('wanted-posts', buyer)
    records('wanted-posts', buyer, budget='24.99')
    records('wanted-posts', buyer, campus='西校区')
    records('wanted-posts', buyer, category='数码电子')
    records('wanted-posts', seller)
    closed = records('wanted-posts', buyer)
    client.post(f'/api/wanted-posts/{closed}/close', headers=buyer)
    url = f'/api/products/{pid}/wanted-matches'
    result = client.get(url, headers=seller)
    assert result.status_code == 200, result.text
    assert {r['id'] for r in result.json() if r['title'] == wanted_data['title']} == {match_id}
    assert client.get(url, headers=buyer).status_code == 403
    client.put(f'/api/products/{pid}', headers=seller, json={**product_data, 'price': '26.00'})
    assert match_id not in {r['id'] for r in client.get(url, headers=seller).json()}
    client.put(f'/api/products/{pid}', headers=seller, json=product_data)
    assert match_id in {r['id'] for r in client.get(url, headers=seller).json()}
    response = client.post(f'/api/wanted-posts/{match_id}/responses', headers=seller, json={'product_id': pid})
    assert response.status_code == 201
    assert match_id not in {r['id'] for r in client.get(url, headers=seller).json()}
    mine = client.get('/api/wanted-posts?mine=true', headers=buyer).json()
    assert next(r for r in mine if r['id'] == match_id)['response_count'] == 1
    assert next(r for r in mine if r['id'] == closed)['status'] == 'closed'
    client.patch(f'/api/products/{pid}/status', headers=seller, json={'status': 'off_shelf'})
    assert client.get(url, headers=seller).json() == []


def test_reviews_database_checks_rating_order_and_uniqueness(records):
    pid = records('products', seller)
    oid = book(pid)
    client.post(f'/api/orders/{oid}/complete', headers=seller)
    with db() as conn:
        assert conn.cursor().execute("SELECT OBJECT_ID('dbo.Reviews','U')").fetchval() is not None
    for order_id, rating in ((oid, 0), (oid, 6), (-1, 5)):
        with pytest.raises(pyodbc.IntegrityError):
            with db() as conn:
                conn.cursor().execute('INSERT dbo.Reviews(order_id,rating) VALUES (?,?)', order_id, rating)
    client.post(f'/api/orders/{oid}/review', headers=buyer, json={'rating': 4})
    with pytest.raises(pyodbc.IntegrityError):
        with db() as conn:
            conn.cursor().execute('INSERT dbo.Reviews(order_id,rating) VALUES (?,5)', oid)


def test_review_migration_preserves_existing_reviews(records):
    oid = book(records('products', seller))
    client.post(f'/api/orders/{oid}/complete', headers=seller)
    client.post(f'/api/orders/{oid}/review', headers=buyer, json={'rating': 4, 'comment': '保留评价'})
    script = Path(__file__).with_name('migration_reviews.sql').read_text(encoding='utf-8')
    for _ in range(2):
        with db() as conn:
            conn.cursor().execute(script)
    with db() as conn:
        row = conn.cursor().execute('SELECT rating,comment FROM dbo.Reviews WHERE order_id=?', oid).fetchone()
        assert (row.rating, row.comment) == (4, '保留评价')
