from fastapi.testclient import TestClient

from app import app, db


client = TestClient(app)
buyer = {'X-Demo-User': 'demo-gaoyu'}
seller = {'X-Demo-User': 'demo-2'}
wanted_data = {
    'title': '求购数据库课程设计参考书',
    'category': '教材书籍',
    'campus': '东校区',
    'budget': '30.00',
    'description': '希望书页完整，可在东校区面交。',
}
product_data = {
    'title': '应征用课程参考书',
    'category': '教材书籍',
    'condition': '正常使用',
    'price': '18.50',
    'campus': '东校区',
    'description': '可用于求购应征流程验收。',
}


def test_wanted_post_response_and_existing_order_complete_as_one_flow():
    wanted_id = product_id = response_id = None
    try:
        created = client.post('/api/wanted-posts', json=wanted_data, headers=buyer)
        assert created.status_code == 201, created.text
        wanted_id = created.json()['id']
        assert created.json()['status'] == 'open'

        product = client.post('/api/products', json=product_data, headers=seller)
        assert product.status_code == 201, product.text
        product_id = product.json()['id']

        response = client.post(
            f'/api/wanted-posts/{wanted_id}/responses',
            json={'product_id': product_id}, headers=seller,
        )
        assert response.status_code == 201, response.text
        response_id = response.json()['id']
        assert client.get(f'/api/wanted-posts/{wanted_id}/responses', headers=buyer).json()[0]['product_id'] == product_id
        assert client.post(f'/api/wanted-posts/{wanted_id}/close', headers=seller).status_code == 403

        booking = client.post(
            f'/api/products/{product_id}/reserve?wanted_response_id={response_id}',
            headers=buyer,
        )
        assert booking.status_code == 201, booking.text
        order_id = booking.json()['order_id']
        assert client.get(f'/api/products/{product_id}', headers=seller).json()['status'] == 'reserved'
        assert client.get(f'/api/wanted-posts/{wanted_id}', headers=buyer).json()['status'] == 'reserved'
        assert client.post(f'/api/wanted-posts/{wanted_id}/close', headers=buyer).status_code == 409

        assert client.post(f'/api/orders/{order_id}/cancel', headers=buyer).status_code == 200
        assert client.get(f'/api/wanted-posts/{wanted_id}', headers=buyer).json()['status'] == 'open'
        assert client.get(f'/api/wanted-posts/{wanted_id}/responses', headers=buyer).json()[0]['status'] == 'active'

        booking = client.post(
            f'/api/products/{product_id}/reserve?wanted_response_id={response_id}',
            headers=buyer,
        )
        assert booking.status_code == 201, booking.text
        order_id = booking.json()['order_id']
        assert client.post(f'/api/orders/{order_id}/complete', headers=seller).status_code == 200
        assert client.get(f'/api/wanted-posts/{wanted_id}', headers=buyer).json()['status'] == 'fulfilled'
        review = client.post(f'/api/orders/{order_id}/review', headers=buyer,
                             json={'rating': 5, 'comment': '从求购找到合适的教材'})
        assert review.status_code == 201, review.text

        with db() as conn:
            row = conn.cursor().execute(
                """SELECT wp.id, wp.status AS wanted_status,
                          wr.id, wr.status AS response_status,
                          p.id, p.status AS product_status,
                          o.id, o.wanted_response_id, o.status AS order_status, o.price, r.rating
                   FROM dbo.WantedPosts AS wp
                   JOIN dbo.WantedResponses AS wr ON wr.wanted_post_id=wp.id
                   JOIN dbo.Products AS p ON p.id=wr.product_id
                   JOIN dbo.Orders AS o ON o.wanted_response_id=wr.id
                   JOIN dbo.Reviews AS r ON r.order_id=o.id
                   WHERE wp.id=? AND o.id=?""",
                wanted_id, order_id,
            ).fetchone()
        assert row is not None
        assert row.rating == 5
        assert (row.wanted_status, row.response_status, row.product_status, row.order_status, str(row.price)) == (
            'fulfilled', 'accepted', 'sold', 'completed', '18.50'
        )
    finally:
        if wanted_id or product_id:
            with db() as conn:
                cursor = conn.cursor()
                if wanted_id:
                    cursor.execute(
                        'DELETE r FROM dbo.Reviews r JOIN dbo.Orders o ON o.id=r.order_id JOIN dbo.WantedResponses wr ON wr.id=o.wanted_response_id WHERE wr.wanted_post_id=?',
                        wanted_id,
                    )
                    cursor.execute(
                        'DELETE o FROM dbo.Orders o JOIN dbo.WantedResponses r ON r.id=o.wanted_response_id WHERE r.wanted_post_id=?',
                        wanted_id,
                    )
                    cursor.execute('DELETE FROM dbo.WantedResponses WHERE wanted_post_id=?', wanted_id)
                    cursor.execute('DELETE FROM dbo.WantedPosts WHERE id=?', wanted_id)
                if product_id:
                    cursor.execute('DELETE FROM dbo.Orders WHERE product_id=?', product_id)
                    cursor.execute('DELETE FROM dbo.Products WHERE id=?', product_id)
