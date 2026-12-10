import io
import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
request = {'text': '东校区有30元以内的数据库教材吗？'}
expected = {'keyword': '数据库', 'campus': '东校区', 'category': '教材书籍', 'max_price': 30}


@pytest.mark.parametrize(('text', 'keyword', 'campus', 'category', 'price'), [
    ('我在东校区，想买一本数据库教材，预算三十元。', '数据库', '东校区', '教材书籍', 30),
    ('西校区，预算50元，想找耳机', '耳机', '西校区', '数码电子', 50),
    ('我想在南校区买一辆自行车，预算两百', '自行车', '南校区', '运动出行', 200),
    ('预算三十块五，帮我找一副有线耳机', '有线耳机', '', '数码电子', 30.5),
    ('东校区有十八元五角以内的数据库教材吗？', '数据库', '东校区', '教材书籍', 18.5),
    ('请问有没有十五元八分以下的水杯？', '水杯', '', '生活好物', 15.08),
    ('想买 C++ Primer 教材，预算￥89.90。', 'C++ Primer', '', '教材书籍', 89.9),
    ('MX Master 3S 鼠标，不超过二百零五元五角八分', 'MX Master 3S 鼠标', '', '数码电子', 205.58),
    ('想找有线耳机', '有线耳机', '', '数码电子', None),
    ('想买一本三体', '三体', '', '', None),
    ('台灯，两百五以内，南校区', '台灯', '南校区', '生活好物', 250),
    ('预算３０.５０元一本数据库教材', '数据库', '', '教材书籍', 30.5),
    ('想找个三元锂电池', '三元锂电池', '', '', None),
])
def test_local_phrasing(monkeypatch, text, keyword, campus, category, price):
    monkeypatch.delenv('DEEPSEEK_API_KEY', raising=False)
    response = client.post('/api/assistant/parse', json={'text': text})
    assert response.json() == {'mode': 'local', 'filters': {
        'keyword': keyword, 'campus': campus, 'category': category, 'max_price': price,
    }}


def test_local_search(monkeypatch):
    monkeypatch.delenv('DEEPSEEK_API_KEY', raising=False)
    parsed = client.post('/api/assistant/parse', json=request)
    assert parsed.json() == {'mode': 'local', 'filters': expected}
    args = {'q': '数据库', 'category': '教材书籍', 'campus': '东校区', 'max_price': 30}
    rows = client.get('/api/products', params=args).json()
    assert rows
    assert all(p['category'] == '教材书籍' and p['campus'] == '东校区' and '数据库' in p['title']
               and float(p['price']) <= 30 and p['status'] == 'on_sale' for p in rows)


def test_model_response(monkeypatch):
    monkeypatch.setenv('DEEPSEEK_API_KEY', 'unit-test-only')
    payload = {'choices': [{'message': {'content': json.dumps(expected)}}]}
    with patch('market_assistant.urlopen', return_value=io.BytesIO(json.dumps(payload).encode())):
        assert client.post('/api/assistant/parse', json=request).json() == {'mode':'deepseek', 'filters':expected}


def test_timeout_or_invalid_filters(monkeypatch):
    monkeypatch.setenv('DEEPSEEK_API_KEY', 'unit-test-only')
    invalid = {'choices': [{'message': {'content': '{"campus":"火星"}'}}]}
    for stub in [dict(side_effect=TimeoutError()), dict(return_value=io.BytesIO(json.dumps(invalid).encode()))]:
        with patch('market_assistant.urlopen', **stub):
            assert client.post('/api/assistant/parse', json=request).json() == {'mode':'fallback', 'filters':expected}
