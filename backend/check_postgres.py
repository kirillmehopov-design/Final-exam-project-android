"""Exercise a disposable PostgreSQL database in GitHub Actions."""
from urllib.parse import urlparse
import os

from fastapi.testclient import TestClient
from app import app

url = urlparse(os.environ['DATABASE_URL'])
if url.hostname != 'localhost' or url.path != '/sneaker_test':
    raise RuntimeError('Only run on the local CI database')

account = dict(email='buyer@example.test', password='TestOnly123!')
with TestClient(app) as client:
    assert len(client.get('/products').json()) == 12
    assert len(client.get('/stores').json()) == 10
    response = client.post('/auth/register', json=account)
    assert response.status_code == 201
    assert client.post('/auth/register', json=account).status_code == 409
    headers = {'Authorization': 'Bearer ' + response.json()['token']}
    assert client.post('/favorites/1', headers=headers).is_success
    cart = dict(items=[dict(product_id=1, size=40, quantity=1)], address='Test street 1')
    order = client.post('/orders', headers=headers, json=cart)
    assert order.status_code == 201, order.text

with TestClient(app) as client:
    assert client.get('/me', headers=headers).is_success
    assert client.post('/auth/login', json=account).is_success
    assert len(client.get('/favorites', headers=headers).json()) == 1
    assert len(client.get('/orders', headers=headers).json()) == 1
    assert client.get('/products').json()[0]['sizes']['40'] == 6
    print('PostgreSQL restart and checkout passed')

with TestClient(app) as client:
    assert client.post('/auth/recovery-code').status_code == 401
    first = client.post('/auth/recovery-code', headers=headers).json()['code']
    code = client.post('/auth/recovery-code', headers=headers).json()['code']
    reset = dict(account, code=code, password='Changed123!')
    assert client.post('/auth/reset', json=dict(reset, code=first)).status_code == 400
    assert client.post('/auth/reset', json=dict(reset, email='other@example.test')).status_code == 400
    assert client.post('/auth/reset', json=reset).is_success
    assert client.post('/auth/reset', json=reset).status_code == 400
    assert client.get('/me', headers=headers).status_code == 401
    assert client.post('/auth/login', json=account).status_code == 401
    assert client.post('/auth/login', json=reset).is_success
    print('Single-use recovery, rotation and session revocation passed')
