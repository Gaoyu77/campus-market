from fastapi.testclient import TestClient

from app import app, db


def test_personal_category_filter_and_manual_response():
    client = TestClient(app)
    buyer = {'X-Demo-User': 'demo-gaoyu'}
    seller = {'X-Demo-User': 'demo-2'}
    category = '运动出行'
    url = '/api/interests/' + category
    filtered = '/api/wanted-posts?following=true'
    existing = category in client.get('/api/interests', headers=seller).json()
    buyer_interests = client.get('/api/interests', headers=buyer).json()
    post_ids = []
    try:
        for cat in [category, '生活好物']:
            result = client.post('/api/wanted-posts', headers=buyer, json={
                'title': '分类关注验收', 'category': cat, 'campus': '东校区',
                'budget': 40, 'description': '校内面交'
            })
            assert result.status_code == 201
            post_ids.append(result.json()['id'])
        for _ in range(2):
            assert client.put(url, headers=seller).status_code == 204
        assert client.get('/api/interests', headers=seller).json().count(category) == 1
        assert client.get('/api/interests', headers=buyer).json() == buyer_interests
        assert client.put('/api/interests/无效分类', headers=seller).status_code == 422
        matches = client.get(filtered, headers=seller).json()
        assert next(p for p in matches if p['id'] == post_ids[0])['response_count'] == 0
        if '生活好物' not in client.get('/api/interests', headers=seller).json():
            assert post_ids[1] not in [p['id'] for p in matches]
        assert client.delete(url, headers=seller).status_code == 204
        assert post_ids[0] not in [p['id'] for p in client.get(filtered, headers=seller).json()]
        assert post_ids[0] in [p['id'] for p in client.get('/api/wanted-posts', headers=seller).json()]
        client.put(url, headers=seller)
        assert client.post(f'/api/wanted-posts/{post_ids[0]}/close', headers=buyer).status_code == 200
        assert post_ids[0] not in [p['id'] for p in client.get(filtered, headers=seller).json()]
    finally:
        (client.put if existing else client.delete)(url, headers=seller)
        with db() as conn:
            for pid in post_ids:
                conn.cursor().execute('DELETE FROM dbo.WantedPosts WHERE id=?', pid)
