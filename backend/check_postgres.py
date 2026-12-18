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

from unittest.mock import patch
import app as backend

os.environ.update(SNEAKERHUB_EMAIL_CODES='true', RESEND_API_KEY='mock-key', MAIL_FROM='demo@example.test')
buyer = dict(email='new@example.test', password='Password123')
request = dict(email=buyer['email'], purpose='register')
with TestClient(app) as client, patch.object(backend, 'send_code') as mail:
    assert client.post('/auth/register', json=buyer).status_code == 400
    assert client.post('/auth/code', json=request).json()['required']
    code = mail.call_args.args[2]
    assert len(code) == 6 and code.isdigit()
    assert client.post('/auth/code', json=request).status_code == 429
    wrong = '000000' if code != '000000' else '111111'
    assert client.post('/auth/register', json=dict(buyer,code=wrong)).status_code == 400
    registered = client.post('/auth/register', json=dict(buyer,code=code))
    assert registered.status_code == 201
    assert client.post('/auth/register', json=dict(buyer,code=code)).status_code == 400
    assert client.post('/auth/code', json=request).status_code == 409
    session = {'Authorization': 'Bearer ' + registered.json()['token']}
    request['purpose'] = 'reset'
    assert client.post('/auth/code', json=request).is_success
    reset = dict(buyer, code=mail.call_args.args[2], password='NewPassword123')
    assert client.post('/auth/reset', json=reset).is_success
    assert client.post('/auth/reset', json=reset).status_code == 400
    assert client.get('/me', headers=session).status_code == 401
    assert client.post('/auth/login', json=buyer).status_code == 401
    assert client.post('/auth/login', json=reset).is_success
    request.update(email='expiry@example.test',purpose='register')
    assert client.post('/auth/code', json=request).is_success
    with backend.db() as conn:
        conn.execute('UPDATE email_codes SET sent_at=sent_at-301')
    assert client.post('/auth/register', json=dict(buyer,email=request['email'],code=mail.call_args.args[2])).status_code == 400
    assert client.post('/auth/code', json=request).is_success
    code = mail.call_args.args[2]
    wrong = '000000' if code != '000000' else '111111'
    for i in range(5):
        assert client.post('/auth/register', json=dict(buyer,email=request['email'],code=wrong)).status_code == 400
    assert client.post('/auth/register', json=dict(buyer,email=request['email'],code=code)).status_code == 400
    print('Email verification, expiration, lockout and password reset passed')
