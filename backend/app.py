"""SneakerHub educational FastAPI backend.

Demo only. No payment processing, external push provider or GPS integration.
"""
from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import pbkdf2_hmac, sha256
import hmac
import os
import json
from pathlib import Path
import secrets
import sqlite3
import time
import re
import httpx
import psycopg
from psycopg.rows import dict_row
from contextlib import nullcontext
from typing import Iterator, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DB_PATH = Path(os.environ.get('SNEAKERHUB_DB', str(Path(__file__).with_name('sneakerhub.sqlite3'))))
OTP_SECRET = os.environ.get('SNEAKERHUB_OTP_SECRET') or secrets.token_hex(32)
DEMO_PASS = os.environ.get('SNEAKERHUB_DEMO_PASSWORD')
# Local demo accounts use a known password. Cloud accounts require a private password.
if os.environ.get('RENDER') != 'true':
    DEMO_PASS = DEMO_PASS or 'DemoPass123!'
elif DEMO_PASS == 'DemoPass123!':
    raise RuntimeError('Choose a private demo password for Render.')

PRODUCTS = [
    (1, 'Air Jordan 1 High', 'Jordan', 'Lifestyle', 8999000, 0,
     'Classic high-top basketball style with comfortable cushioning.',
     'https://images.unsplash.com/photo-1556906781-9a412961c28c?auto=format&fit=crop&w=900&q=80'),
    (2, 'Nike Air Max', 'Nike', 'Running', 7499000, 15,
     'Everyday sneakers with lightweight support and visible Air cushioning.',
     'https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=80'),
    (3, 'Adidas Ultraboost', 'Adidas', 'Running', 9499000, 0,
     'Responsive running shoes with a flexible upper.',
     'https://images.unsplash.com/photo-1608231387042-66d1773070a5?auto=format&fit=crop&w=900&q=80'),
    (4, 'New Balance 550', 'New Balance', 'Lifestyle', 6999000, 0,
     'Retro court-inspired sneakers for everyday outfits.',
     'https://images.unsplash.com/photo-1539185441755-769473a23570?auto=format&fit=crop&w=900&q=80'),
    (5, 'Nike Dunk Low', 'Nike', 'Streetwear', 6499000, 10,
     'Low-profile classic sneakers with a durable upper.',
     'https://images.unsplash.com/photo-1600269452121-4f2416e55c28?auto=format&fit=crop&w=900&q=80'),
    (6, 'Adidas Forum Low', 'Adidas', 'Lifestyle', 5899000, 0,
     'Low-top basketball inspired vintage shoes.',
     'https://images.unsplash.com/photo-1518002171953-a080ee817e1f?auto=format&fit=crop&w=900&q=80'),
    (7, 'Nike Air Force 1', 'Nike', 'Lifestyle', 6799000, 5,
     'Premium everyday low-top sneaker with a classic profile.',
     'https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=900&q=80'),
    (8, 'Adidas Campus 00s', 'Adidas', 'Streetwear', 6299000, 0,
     'Chunky retro streetwear silhouette with soft lining.',
     'https://images.unsplash.com/photo-1600185365483-26d7a4cc7519?auto=format&fit=crop&w=900&q=80'),
    (9, 'New Balance 530', 'New Balance', 'Running', 7299000, 0,
     'Breathable retro-running sneaker for daily wear.',
     'https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?auto=format&fit=crop&w=900&q=80'),
    (10, 'Puma Palermo', 'Puma', 'Lifestyle', 5599000, 20,
     'Minimal low-profile suede-inspired court style.',
     'https://images.unsplash.com/photo-1520256862855-398228c41684?auto=format&fit=crop&w=900&q=80'),
    (11, 'ASICS GEL-Kayano', 'ASICS', 'Running', 10999000, 0,
     'Performance running sneaker with high-cushion support.',
     'https://images.unsplash.com/photo-1605348532760-6753d2c43329?auto=format&fit=crop&w=900&q=80'),
    (12, 'Converse Chuck 70', 'Converse', 'Lifestyle', 4299000, 0,
     'Timeless canvas high-top with vintage detailing.',
     'https://images.unsplash.com/photo-1494496195158-c3becb4f2475?auto=format&fit=crop&w=900&q=80'),
]



# FICTIONAL demonstration branches. Coordinates and hours are illustrative,
# NOT claims that real SneakerHub shops operate at these addresses.
STORES = [
    (1, 'SneakerHub PULSE', 'Almaly', 'Central Almaty / Arbat area', 43.2590, 76.9400, '10:00-21:00'),
    (2, 'SneakerHub AVENUE', 'Almaly', 'Abay Avenue / Auezov area', 43.2440, 76.9250, '10:00-21:00'),
    (3, 'SneakerHub DISTRICT', 'Bostandyk', 'Rozybakiev Street / MEGA vicinity', 43.2030, 76.8930, '10:00-22:00'),
    (4, 'SneakerHub SKYLINE', 'Bostandyk', 'Al-Farabi Avenue / Esentai vicinity', 43.2180, 76.9280, '10:00-22:00'),
    (5, 'SneakerHub WESTSIDE', 'Auezov', 'Auezov district / Saina area', 43.2330, 76.8640, '10:00-21:00'),
    (6, 'SneakerHub EASTLINE', 'Medeu', 'Medeu district / Dostyk area', 43.2320, 76.9630, '10:00-21:00'),
    (7, 'SneakerHub JUNCTION', 'Zhetysu', 'Zhetysu district / Raiymbek area', 43.2860, 76.9160, '10:00-20:00'),
    (8, 'SneakerHub TERMINAL', 'Turksib', 'Turksib district / Airport area', 43.3410, 77.0110, '10:00-20:00'),
    (9, 'SneakerHub NOVA', 'Alatau', 'Alatau district / Nurkent area', 43.2750, 76.8130, '10:00-20:00'),
    (10, 'SneakerHub HORIZON', 'Nauryzbay', 'Nauryzbay district / Kalkaman area', 43.2180, 76.8260, '10:00-20:00'),
]


# All names, locations, images and opening hours below represent FICTIONAL
# educational branches. Photo links are illustrations, not actual interiors.
INTERIOR_PHOTOS = [
    'https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=1200&q=80',
    'https://images.unsplash.com/photo-1441984904996-e0b6ba687e04?auto=format&fit=crop&w=1200&q=80',
    'https://images.unsplash.com/photo-1472851294608-062f824d29cc?auto=format&fit=crop&w=1200&q=80',
    'https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=1200&q=80',
    'https://images.unsplash.com/photo-1497366811353-6870744d04b2?auto=format&fit=crop&w=1200&q=80',
]
STORE_DESCRIPTIONS = {
    1: 'Our city-center demo concept store: everyday classics, friendly fitting space and curated streetwear picks.',
    2: 'An easygoing neighborhood sneaker spot with lifestyle silhouettes and a focus on comfort.',
    3: 'A vibrant sneaker showroom featuring running shoes, modern streetwear and seasonal drops.',
    4: 'A premium gallery-style flagship concept for statement sneakers and style inspiration.',
    5: 'A relaxed west-side branch concept for practical everyday sneakers and popular sizes.',
    6: 'An urban east-side boutique concept with fresh releases and minimalist displays.',
    7: 'A community-focused sneaker hub with versatile footwear and casual looks.',
    8: 'A convenient travel-inspired branch concept with lightweight and comfortable shoes.',
    9: 'A spacious new-generation sneaker concept store with sports and streetwear ranges.',
    10: 'A calm neighborhood boutique with an emphasis on fit, comfort and everyday essentials.',
}

# Illustrative tariffs in KZT. These are NOT carrier quotes or live GPS ETAs.
DELIVERY_AREAS_KZT = {
    'Almaly': 1500,
    'Auezov': 1800,
    'Bostandyk': 1600,
    'Medeu': 1900,
    'Zhetysu': 2100,
    'Turksib': 2500,
    'Alatau': 2600,
    'Nauryzbay': 2800,
}


def delivery_quote(conn: sqlite3.Connection, district: str,
                   store_id: int | None = None) -> dict:
    destination = next((x for x in DELIVERY_AREAS_KZT
                        if x.casefold() == district.strip().casefold()), None)
    if destination is None:
        raise HTTPException(422, 'Choose one of the eight Almaty districts')
    source = None
    if store_id is not None:
        row = conn.execute('SELECT district FROM stores WHERE id=?', (store_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Store not found')
        source = row['district']
    same_area = source == destination
    # 400 KZT discount for delivery within the same district.
    fee_kzt = DELIVERY_AREAS_KZT[destination] - (400 if same_area else 0)
    eta_min = 1 if same_area else 2
    eta_max = 2 if same_area else 3
    return {
        'district': destination, 'store_id': store_id,
        'fee_cents': fee_kzt * 100,
        'eta_min_days': eta_min, 'eta_max_days': eta_max,
        'is_demo': True,
        'note': 'Demo estimate only; not a real courier quote or live route.',
    }


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def timestamp() -> str:
    return utcnow().isoformat()


DATABASE_URL = os.getenv('DATABASE_URL', '').strip()


class Postgres(psycopg.Connection):
    """Use the same parameterized queries with both database drivers."""

    def execute(self, query, params=None, **options):
        if query == 'BEGIN IMMEDIATE':
            # Serialize inventory changes across API workers for this small store.
            query = 'SELECT pg_advisory_xact_lock(725013)'
        return super().execute(query.replace('?', '%s'), params, **options)

    def executescript(self, script):
        for statement in script.split(';'):
            if statement.strip():
                self.execute(statement.replace('INTEGER PRIMARY KEY AUTOINCREMENT',
                                               'SERIAL PRIMARY KEY'))


@contextmanager
def db() -> Iterator[sqlite3.Connection | Postgres]:
    if DATABASE_URL:
        connection = Postgres.connect(DATABASE_URL, row_factory=dict_row,
                                      connect_timeout=10, prepare_threshold=None)
    else:
        connection = sqlite3.connect(DB_PATH, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys = ON')
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    derived = pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 260000)
    return f'{salt}${derived.hex()}'


def verify_password(password: str, saved: str) -> bool:
    try:
        salt, stored = saved.split('$', 1)
        result = password_hash(password, salt).split('$', 1)[1]
        return hmac.compare_digest(result, stored)
    except (ValueError, TypeError):
        return False


def init_db() -> None:
    if not DATABASE_URL:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as conn:
        if DATABASE_URL and not conn.execute(
            "SELECT has_schema_privilege(current_schema(), 'CREATE') AS can_create"
        ).fetchone()['can_create']:
            # The cloud runtime uses an existing schema with limited permissions.
            conn.execute('SELECT id FROM products LIMIT 1')
            conn.execute('SELECT id FROM users LIMIT 1')
            return
        conn.executescript('''
CREATE TABLE IF NOT EXISTS email_codes (
    email TEXT NOT NULL, purpose TEXT NOT NULL,
    digest TEXT NOT NULL, sent_at BIGINT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (email, purpose)
);
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer',
            points INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS tokens (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, brand TEXT NOT NULL,
            category TEXT NOT NULL, price_cents INTEGER NOT NULL,
            discount INTEGER NOT NULL DEFAULT 0, description TEXT NOT NULL,
            image_url TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS stores (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL, district TEXT NOT NULL,
            address_hint TEXT NOT NULL,
            latitude REAL NOT NULL, longitude REAL NOT NULL,
            hours TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            photos_json TEXT NOT NULL DEFAULT '[]'
        );
        CREATE TABLE IF NOT EXISTS store_stock (
            store_id INTEGER NOT NULL REFERENCES stores(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            size INTEGER NOT NULL, quantity INTEGER NOT NULL DEFAULT 0
                CHECK(quantity >= 0),
            PRIMARY KEY(store_id, product_id, size)
        );
        CREATE TABLE IF NOT EXISTS store_transfers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            source_store_id INTEGER NOT NULL REFERENCES stores(id),
            destination_store_id INTEGER NOT NULL REFERENCES stores(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            size INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1 CHECK(quantity > 0),
            status TEXT NOT NULL DEFAULT 'requested',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK(source_store_id <> destination_store_id)
        );
        CREATE TABLE IF NOT EXISTS restock_alerts (
            user_id INTEGER NOT NULL REFERENCES users(id),
            store_id INTEGER NOT NULL REFERENCES stores(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            size INTEGER NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            PRIMARY KEY(user_id,store_id,product_id,size)
        );
        CREATE TABLE IF NOT EXISTS stock (
            product_id INTEGER NOT NULL REFERENCES products(id),
            size INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity >= 0),
            PRIMARY KEY(product_id, size)
        );
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER NOT NULL REFERENCES users(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            PRIMARY KEY(user_id, product_id)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            courier_id INTEGER REFERENCES users(id),
            address TEXT NOT NULL, status TEXT NOT NULL,
            total_cents INTEGER NOT NULL, redeemed_points INTEGER NOT NULL DEFAULT 0,
            store_id INTEGER REFERENCES stores(id),
            fulfillment TEXT NOT NULL DEFAULT 'delivery',
            delivery_district TEXT,
            delivery_fee_cents INTEGER NOT NULL DEFAULT 0,
            eta_min_days INTEGER NOT NULL DEFAULT 0,
            eta_max_days INTEGER NOT NULL DEFAULT 0,
            otp_expires TEXT, attempts INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            size INTEGER NOT NULL, quantity INTEGER NOT NULL,
            price_cents INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS supplies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL REFERENCES users(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            size INTEGER NOT NULL, quantity INTEGER NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            title TEXT NOT NULL, message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comment TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE(user_id, product_id)
        );
        ''')
        if not DATABASE_URL:
            order_fields = {c['name'] for c in conn.execute('PRAGMA table_info(orders)')}
            if 'store_id' not in order_fields:
                conn.execute('ALTER TABLE orders ADD COLUMN store_id INTEGER REFERENCES stores(id)')
            if 'fulfillment' not in order_fields:
                conn.execute("ALTER TABLE orders ADD COLUMN fulfillment TEXT NOT NULL DEFAULT 'delivery'")
            if 'delivery_district' not in order_fields:
                conn.execute('ALTER TABLE orders ADD COLUMN delivery_district TEXT')
            if 'delivery_fee_cents' not in order_fields:
                conn.execute('ALTER TABLE orders ADD COLUMN delivery_fee_cents INTEGER NOT NULL DEFAULT 0')
            if 'eta_min_days' not in order_fields:
                conn.execute('ALTER TABLE orders ADD COLUMN eta_min_days INTEGER NOT NULL DEFAULT 0')
            if 'eta_max_days' not in order_fields:
                conn.execute('ALTER TABLE orders ADD COLUMN eta_max_days INTEGER NOT NULL DEFAULT 0')
            store_fields = {c['name'] for c in conn.execute('PRAGMA table_info(stores)')}
            if 'description' not in store_fields:
                conn.execute("ALTER TABLE stores ADD COLUMN description TEXT NOT NULL DEFAULT ''")
            if 'photos_json' not in store_fields:
                conn.execute("ALTER TABLE stores ADD COLUMN photos_json TEXT NOT NULL DEFAULT '[]'")
        with conn.pipeline() if DATABASE_URL else nullcontext():
            for store in STORES:
                conn.execute('INSERT INTO stores '
                             '(id,name,district,address_hint,latitude,longitude,hours) '
                             'VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING', store)
                images = [INTERIOR_PHOTOS[(store[0] + i) % len(INTERIOR_PHOTOS)]
                          for i in range(3)]
                conn.execute('UPDATE stores SET name=?,description=?,photos_json=? WHERE id=?',
                             (store[1], STORE_DESCRIPTIONS[store[0]],
                              json.dumps(images), store[0]))
            if DEMO_PASS:
                for email, role in [
                    ('customer@demo.test', 'customer'),
                    ('courier@demo.test', 'courier'),
                    ('admin@demo.test', 'admin'),
                ]:
                    conn.execute('INSERT INTO users (email,password_hash,role) VALUES (?,?,?) ON CONFLICT DO NOTHING',
                                 (email, password_hash(DEMO_PASS), role))
            for product in PRODUCTS:
                conn.execute('INSERT INTO products '
                             '(id,name,brand,category,price_cents,discount,description,image_url) '
                             'VALUES (?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING', product)
                # Upgrade old demo USD-priced seed data to the KZT price list
                # without overwriting admin-set discounts or user stock counts.
                conn.execute('UPDATE products SET price_cents=? '
                             'WHERE id=? AND price_cents < 100000',
                             (product[4], product[0]))
                for size in range(39, 46):
                    conn.execute('INSERT INTO stock (product_id,size,quantity) VALUES (?,?,?) ON CONFLICT DO NOTHING',
                                 (product[0], size, 7))
                    for store in STORES:
                        branch_id, product_id = store[0], product[0]
                        quantity = (0 if (branch_id + product_id) % 11 == 0
                                    or (branch_id * 3 + product_id + size) % 7 == 0
                                    else (branch_id + product_id + size) % 6 + 1)
                        conn.execute(
                            'INSERT INTO store_stock '
                            '(store_id,product_id,size,quantity) VALUES (?,?,?,?) ON CONFLICT DO NOTHING',
                            (branch_id, product_id, size, quantity))


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    test_email = os.getenv('SNEAKERHUB_TEST_EMAIL', '').strip().lower()
    if test_email:
        with db() as conn:
            probe = conn.execute(
                "DELETE FROM email_codes WHERE email=? AND purpose='delivery_probe' RETURNING sent_at",
                (test_email,)).fetchone()
        if probe and 0 <= time.time() - probe['sent_at'] < 900:
            try:
                request_code(CodeRequest(email=test_email, purpose='register'))
                print('Mail probe accepted', flush=True)
            except Exception:
                print('Mail probe failed', flush=True)
    yield


app = FastAPI(title='SneakerHub REST API', version='2.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class OrderLine(BaseModel):
    product_id: int
    size: int = Field(ge=30, le=55)
    quantity: int = Field(ge=1, le=20)


class Checkout(BaseModel):
    items: list[OrderLine] = Field(min_length=1, max_length=30)
    address: str = Field(min_length=8, max_length=250)
    promo_code: str = ''
    use_points: bool = False
    store_id: int | None = None
    fulfillment: Literal['delivery', 'pickup'] = 'delivery'
    delivery_district: str | None = None


class TransferRequest(BaseModel):
    source_store_id: int
    destination_store_id: int
    product_id: int
    size: int = Field(ge=30, le=55)
    quantity: int = Field(default=1, ge=1, le=5)


class TransferDecision(BaseModel):
    status: Literal['approved', 'completed', 'rejected', 'cancelled']


class StockAlertRequest(BaseModel):
    product_id: int
    size: int = Field(ge=30, le=55)


class BranchSupply(BaseModel):
    store_id: int
    product_id: int
    size: int = Field(ge=30, le=55)
    quantity: int = Field(ge=1, le=10000)


class OrderUpdate(BaseModel):
    status: Literal['preparing', 'out_for_delivery', 'ready_for_pickup']
    courier_id: int | None = None


class CodeVerify(BaseModel):
    code: str = Field(pattern=r'^\d{6}$')


class Supply(BaseModel):
    product_id: int
    size: int = Field(ge=30, le=55)
    quantity: int = Field(ge=1, le=10000)


class Discount(BaseModel):
    percent: int = Field(ge=0, le=90)


class Review(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=3, max_length=500)


def require_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401, 'Login required')
    digest = sha256(authorization.removeprefix('Bearer ').encode()).hexdigest()
    with db() as conn:
        row = conn.execute('SELECT u.id,u.email,u.role,u.points FROM users u '
                           'JOIN tokens t ON t.user_id=u.id WHERE t.token_hash=?', (digest,)).fetchone()
        if row is None:
            raise HTTPException(401, 'Invalid session')
        return dict(row)


def require_role(*roles: str):
    def dependency(user: dict = Depends(require_user)) -> dict:
        if user['role'] not in roles:
            raise HTTPException(403, 'Not allowed for this role')
        return user
    return dependency


def notify(conn: sqlite3.Connection, user_id: int, title: str, message: str) -> None:
    conn.execute('INSERT INTO notifications(user_id,title,message,created_at) VALUES(?,?,?,?)',
                 (user_id, title, message, timestamp()))


def priced(row: sqlite3.Row) -> int:
    return (row['price_cents'] * (100 - row['discount'])) // 100


def product_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    result = dict(row)
    result['sale_price_cents'] = priced(row)
    result['sizes'] = {str(r['size']): r['quantity'] for r in conn.execute(
        'SELECT size,quantity FROM stock WHERE product_id=? ORDER BY size', (row['id'],))}
    rating = conn.execute('SELECT AVG(CAST(rating AS DOUBLE PRECISION)) AS value,COUNT(*) AS count FROM reviews '
                          'WHERE product_id=?', (row['id'],)).fetchone()
    result['rating'] = round(rating['value'], 1) if rating['value'] is not None else None
    result['review_count'] = rating['count']
    return result


def order_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    result = dict(row)
    if row['store_id'] is not None:
        store = conn.execute('SELECT name FROM stores WHERE id=?', (row['store_id'],)).fetchone()
        result['store_name'] = store['name'] if store else None
    result['items'] = [dict(x) for x in conn.execute('SELECT i.*,p.name,p.image_url FROM order_items i '
                  'JOIN products p ON p.id=i.product_id WHERE i.order_id=? ORDER BY i.id', (row['id'],))]
    return result


def visible_order(conn: sqlite3.Connection, order_id: int, user: dict) -> sqlite3.Row:
    row = conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Order not found')
    if user['role'] != 'admin' and (row['user_id'] if user['role'] == 'customer' else row['courier_id']) != user['id']:
        raise HTTPException(403, 'Not your order')
    return row


def store_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    result = dict(row)
    result['photos'] = json.loads(result.pop('photos_json') or '[]')
    result['is_demo'] = True
    result['available_models'] = conn.execute(
        'SELECT COUNT(DISTINCT product_id) AS models FROM store_stock '
        'WHERE store_id=? AND quantity>0', (row['id'],)).fetchone()['models']
    return result


def branch_product(conn: sqlite3.Connection, store_id: int,
                   row: sqlite3.Row) -> dict:
    result = product_dict(conn, row)
    result['sizes'] = {str(size['size']): size['quantity'] for size in conn.execute(
        'SELECT size,quantity FROM store_stock '
        'WHERE store_id=? AND product_id=? ORDER BY size',
        (store_id, row['id']))}
    result['store_id'] = store_id
    result['total_units'] = sum(result['sizes'].values())
    result['available_sizes'] = [int(k) for k,v in result['sizes'].items() if v>0]
    return result


@app.get('/stores')
def store_locations(district: str = ''):
    """Ten fictional SneakerHub locations, for educational demonstration."""
    with db() as conn:
        if district.strip():
            rows = conn.execute('SELECT * FROM stores WHERE lower(district)=lower(?) ORDER BY id',
                                (district.strip(),)).fetchall()
        else:
            rows = conn.execute('SELECT * FROM stores ORDER BY id').fetchall()
        return [store_dict(conn, row) for row in rows]


@app.get('/stores/{store_id}')
def store_detail(store_id: int):
    with db() as conn:
        row = conn.execute('SELECT * FROM stores WHERE id=?', (store_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Store not found')
        return store_dict(conn, row)


@app.get('/stores/{store_id}/products')
def store_products(store_id: int):
    with db() as conn:
        if conn.execute('SELECT 1 FROM stores WHERE id=?', (store_id,)).fetchone() is None:
            raise HTTPException(404, 'Store not found')
        rows = conn.execute('SELECT * FROM products ORDER BY id').fetchall()
        return [branch_product(conn, store_id, row) for row in rows]


@app.get('/stores/{store_id}/products/{product_id}')
def store_product(store_id: int, product_id: int):
    with db() as conn:
        if conn.execute('SELECT 1 FROM stores WHERE id=?', (store_id,)).fetchone() is None:
            raise HTTPException(404, 'Store not found')
        row = conn.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Product not found')
        return branch_product(conn, store_id, row)



@app.post('/stores/{store_id}/restock-alerts')
def subscribe_stock(store_id: int, request: StockAlertRequest,
                    user: dict = Depends(require_role('customer'))):
    with db() as conn:
        if conn.execute('SELECT 1 FROM stores WHERE id=?', (store_id,)).fetchone() is None:
            raise HTTPException(404, 'Store not found')
        product = conn.execute('SELECT id FROM products WHERE id=?', (request.product_id,)).fetchone()
        if product is None:
            raise HTTPException(404, 'Product not found')
        row = conn.execute('SELECT quantity FROM store_stock '
                           'WHERE store_id=? AND product_id=? AND size=?',
                           (store_id, request.product_id, request.size)).fetchone()
        if row is None:
            raise HTTPException(404, 'Product size not found')
        if row['quantity'] > 0:
            raise HTTPException(409, 'Size is already available at this branch')
        conn.execute('INSERT INTO restock_alerts '
                     '(user_id,store_id,product_id,size,active,created_at) '
                     'VALUES(?,?,?,?,1,?) ON CONFLICT(user_id,store_id,product_id,size) '
                     'DO UPDATE SET active=1, created_at=excluded.created_at',
                     (user['id'], store_id, request.product_id, request.size, timestamp()))
        return {'subscribed': True, 'store_id': store_id, 'product_id': request.product_id, 'size': request.size}


@app.get('/restock-alerts')
def subscriptions(user: dict = Depends(require_role('customer'))):
    with db() as conn:
        return [dict(row) for row in conn.execute(
            'SELECT a.*,s.name AS store_name,p.name AS product_name '
            'FROM restock_alerts a JOIN stores s ON s.id=a.store_id '
            'JOIN products p ON p.id=a.product_id '
            'WHERE a.user_id=? AND a.active=1 ORDER BY a.created_at DESC',
            (user['id'],))]


@app.delete('/restock-alerts/{store_id}/{product_id}/{size}')
def unsubscribe_stock(store_id: int, product_id: int, size: int,
                      user: dict = Depends(require_role('customer'))):
    with db() as conn:
        result = conn.execute('UPDATE restock_alerts SET active=0 '
                              'WHERE user_id=? AND store_id=? AND product_id=? AND size=?',
                              (user['id'], store_id, product_id, size))
        if not result.rowcount:
            raise HTTPException(404, 'Subscription not found')
        return {'ok': True}


@app.get('/delivery/estimate')
def estimate_delivery(district: str, store_id: int | None = None):
    with db() as conn:
        return delivery_quote(conn, district, store_id)



def transfer_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    result = dict(row)
    source = conn.execute('SELECT name FROM stores WHERE id=?',
                          (row['source_store_id'],)).fetchone()
    target = conn.execute('SELECT name FROM stores WHERE id=?',
                          (row['destination_store_id'],)).fetchone()
    product = conn.execute('SELECT name FROM products WHERE id=?',
                           (row['product_id'],)).fetchone()
    result['source_name'] = source['name'] if source else ''
    result['destination_name'] = target['name'] if target else ''
    result['product_name'] = product['name'] if product else ''
    result['is_demo'] = True
    return result


@app.post('/transfers', status_code=201)
def request_transfer(request: TransferRequest,
                     user: dict = Depends(require_role('customer'))):
    if request.source_store_id == request.destination_store_id:
        raise HTTPException(422, 'Choose a different destination store')
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        for store_id in (request.source_store_id, request.destination_store_id):
            if conn.execute('SELECT 1 FROM stores WHERE id=?', (store_id,)).fetchone() is None:
                raise HTTPException(404, 'Store not found')
        if conn.execute('SELECT 1 FROM products WHERE id=?', (request.product_id,)).fetchone() is None:
            raise HTTPException(404, 'Product not found')
        source = conn.execute('SELECT quantity FROM store_stock WHERE '
                              'store_id=? AND product_id=? AND size=?',
                              (request.source_store_id, request.product_id, request.size)).fetchone()
        target = conn.execute('SELECT quantity FROM store_stock WHERE '
                              'store_id=? AND product_id=? AND size=?',
                              (request.destination_store_id, request.product_id, request.size)).fetchone()
        if source is None or source['quantity'] < request.quantity:
            raise HTTPException(409, 'Not enough units at the source branch')
        if target is None or target['quantity'] > 0:
            raise HTTPException(409, 'Destination already has this size')
        existing = conn.execute(
            "SELECT 1 FROM store_transfers WHERE user_id=? AND destination_store_id=? "
            "AND product_id=? AND size=? AND status IN ('requested','approved')",
            (user['id'],request.destination_store_id,request.product_id,request.size)).fetchone()
        if existing is not None:
            raise HTTPException(409, 'You already have a pending request for this size')
        cur = conn.execute(
            'INSERT INTO store_transfers(user_id,source_store_id,destination_store_id,'
            'product_id,size,quantity,status,created_at,updated_at) '
            "VALUES(?,?,?,?,?,?,'requested',?,?) RETURNING id",
            (user['id'],request.source_store_id,request.destination_store_id,
             request.product_id,request.size,request.quantity,timestamp(),timestamp()))
        transfer_id = cur.fetchone()['id']
        notify(conn, user['id'], 'Transfer requested',
               f'Your size EU {request.size} transfer request #{transfer_id} was created.')
        row = conn.execute('SELECT * FROM store_transfers WHERE id=?',
                           (transfer_id,)).fetchone()
        return transfer_dict(conn, row)


@app.get('/transfers')
def list_transfers(user: dict = Depends(require_user)):
    with db() as conn:
        if user['role'] == 'admin':
            rows = conn.execute('SELECT * FROM store_transfers ORDER BY id DESC').fetchall()
        elif user['role'] == 'customer':
            rows = conn.execute('SELECT * FROM store_transfers WHERE user_id=? '
                                'ORDER BY id DESC', (user['id'],)).fetchall()
        else:
            raise HTTPException(403, 'Not available for couriers')
        return [transfer_dict(conn, row) for row in rows]


@app.patch('/admin/transfers/{transfer_id}')
def decide_transfer(transfer_id: int, decision: TransferDecision,
                    _: dict = Depends(require_role('admin'))):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT * FROM store_transfers WHERE id=?',
                           (transfer_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Transfer not found')
        current = row['status']
        status = decision.status
        if status == 'approved':
            if current != 'requested':
                raise HTTPException(409, 'Only new requests can be approved')
            result = conn.execute(
                'UPDATE store_stock SET quantity=quantity-? WHERE '
                'store_id=? AND product_id=? AND size=? AND quantity>=?',
                (row['quantity'],row['source_store_id'],row['product_id'],
                 row['size'],row['quantity']))
            if result.rowcount != 1:
                raise HTTPException(409, 'Source no longer has enough units')
            message = 'Transfer approved: item reserved at source'
        elif status == 'completed':
            if current != 'approved':
                raise HTTPException(409, 'Approve the transfer first')
            previous = conn.execute('SELECT quantity FROM store_stock WHERE '
                'store_id=? AND product_id=? AND size=?',
                (row['destination_store_id'],row['product_id'],row['size'])).fetchone()
            previous_count = previous['quantity'] if previous else 0
            conn.execute('INSERT INTO store_stock(store_id,product_id,size,quantity) '
                         'VALUES(?,?,?,?) ON CONFLICT(store_id,product_id,size) '
                         'DO UPDATE SET quantity=store_stock.quantity+excluded.quantity',
                         (row['destination_store_id'],row['product_id'],row['size'],row['quantity']))
            if previous_count == 0:
                waiting = conn.execute('SELECT user_id FROM restock_alerts WHERE '
                    'active=1 AND store_id=? AND product_id=? AND size=?',
                    (row['destination_store_id'],row['product_id'],row['size'])).fetchall()
                for waiting_user in waiting:
                    notify(conn,waiting_user['user_id'],'Size back in stock!',
                           f"EU {row['size']} is now available in your chosen branch.")
                conn.execute('UPDATE restock_alerts SET active=0 WHERE '
                    'store_id=? AND product_id=? AND size=?',
                    (row['destination_store_id'],row['product_id'],row['size']))
            message = 'Transfer arrived: item is now available for purchase'
        elif status in ('cancelled','rejected'):
            if current == 'requested':
                pass  # Nothing was reserved yet.
            elif current == 'approved' and status == 'cancelled':
                conn.execute('UPDATE store_stock SET quantity=quantity+? WHERE '
                             'store_id=? AND product_id=? AND size=?',
                             (row['quantity'],row['source_store_id'],
                              row['product_id'],row['size']))
            else:
                raise HTTPException(409, 'This transition is not allowed')
            message = 'Transfer request closed'
        else:
            raise HTTPException(422, 'Unsupported transfer decision')
        conn.execute('UPDATE store_transfers SET status=?,updated_at=? WHERE id=?',
                     (status,timestamp(),transfer_id))
        notify(conn, row['user_id'], 'Sneaker transfer update',
               f'Request #{transfer_id}: {message}.')
        updated = conn.execute('SELECT * FROM store_transfers WHERE id=?',
                               (transfer_id,)).fetchone()
        return transfer_dict(conn,updated)


@app.get('/health')
def health():
    with db() as conn:
        conn.execute('SELECT 1')
    return {'status': 'ok', 'database': 'postgresql' if DATABASE_URL else 'sqlite'}


class CodeRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    purpose: Literal['register', 'reset']


class VerifiedCredentials(Credentials):
    code: str = Field(default='', max_length=6)


def mail_enabled(email):
    test_email = os.getenv('SNEAKERHUB_TEST_EMAIL', '').strip().lower()
    return os.getenv('SNEAKERHUB_EMAIL_CODES') == 'true' or (bool(test_email) and email == test_email)


def mail_key():
    key = os.getenv('RESEND_API_KEY')
    if not key or not os.getenv('MAIL_FROM'):
        raise HTTPException(503, 'Email service is not configured')
    return key


def code_digest(email, purpose, code):
    return hmac.new(mail_key().encode(), f'{purpose}:{email}:{code}'.encode(), sha256).hexdigest()


def send_code(email, purpose, code):
    title = 'Confirm your email' if purpose == 'register' else 'Reset your password'
    html = f"""<div style="background:#141414;color:white;padding:32px;font-family:Arial">
    <strong style="color:#d4f45b">SNEAKERHUB.</strong><h2>{title}</h2>
    <p style="font-size:32px;letter-spacing:6px;color:#d4f45b">{code}</p>
    <p>Valid for 5 minutes. Never share this code.</p>
    <p>If you did not request this, ignore this email.</p></div>"""
    try:
        response = httpx.post('https://api.resend.com/emails',
            headers={'Authorization': 'Bearer ' + mail_key()},
            json={'from': os.environ['MAIL_FROM'], 'to': [email],
                  'subject': 'SneakerHub | ' + title, 'html': html,
                  'text': f'{title}: {code}. Valid for 5 minutes. Never share it.'},
            timeout=8)
        response.raise_for_status()
    except httpx.HTTPError as error:
        if isinstance(error, httpx.HTTPStatusError):
            print('Mail provider HTTP status', error.response.status_code, flush=True)
        raise HTTPException(503, 'Email delivery failed. Please try again later.')


@app.post('/auth/code')
def request_code(request: CodeRequest):
    email = request.email.strip().lower()
    purpose = request.purpose
    if not re.fullmatch(r'[^@\s,<>]+@[^@\s,<>]+\.[^@\s,<>]+', email):
        raise HTTPException(422, 'Invalid email address')
    if not mail_enabled(email):
        if purpose == 'register':
            return {'required': False}
        raise HTTPException(503, 'Password reset is not available yet')
    mail_key()
    now = int(time.time())
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('DELETE FROM email_codes WHERE sent_at<=?', (now-3600,))
        user = conn.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()
        if user and purpose == 'register':
            raise HTTPException(409, 'Email already registered')
        old = conn.execute('SELECT sent_at FROM email_codes WHERE email=? AND purpose=?',
                           (email, purpose)).fetchone()
        if old and now - old['sent_at'] < 60:
            raise HTTPException(429, 'Please wait one minute before requesting another code')
        if conn.execute('SELECT COUNT(*) AS n FROM email_codes WHERE sent_at>?',
                        (now-60,)).fetchone()['n'] >= 15:
            raise HTTPException(429, 'Too many requests. Try again later.')
        code = f'{secrets.randbelow(1000000):06d}'
        digest = code_digest(email, purpose, code)
        conn.execute('INSERT INTO email_codes(email,purpose,digest,sent_at) VALUES(?,?,?,?) '
                     'ON CONFLICT(email,purpose) DO UPDATE SET digest=excluded.digest, '
                     'sent_at=excluded.sent_at, attempts=0', (email,purpose,digest,now))
    if user or purpose == 'register':
        try:
            send_code(email, purpose, code)
        except HTTPException:
            with db() as conn:
                conn.execute('DELETE FROM email_codes WHERE email=? AND purpose=? AND digest=?',
                             (email,purpose,digest))
            raise
    return {'required': True}


def consume_code(conn, email, purpose, code):
    row = conn.execute('SELECT * FROM email_codes WHERE email=? AND purpose=?',
                       (email,purpose)).fetchone()
    if not row or row['attempts'] >= 5 or int(time.time()) - row['sent_at'] >= 300:
        raise HTTPException(400, 'Invalid or expired code. Request a new one.')
    if not code or not hmac.compare_digest(row['digest'], code_digest(email,purpose,code)):
        conn.execute('UPDATE email_codes SET attempts=attempts+1 WHERE email=? AND purpose=?',
                     (email,purpose))
        conn.commit()
        raise HTTPException(400, 'Invalid or expired code')
    conn.execute('DELETE FROM email_codes WHERE email=? AND purpose=?', (email,purpose))


@app.post('/auth/reset')
def reset_password(credentials: VerifiedCredentials):
    if not mail_enabled(credentials.email.strip().lower()):
        raise HTTPException(503, 'Password reset is not available yet')
    email = credentials.email.strip().lower()
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        consume_code(conn,email,'reset',credentials.code)
        conn.execute('UPDATE users SET password_hash=? WHERE email=?',
                     (password_hash(credentials.password),email))
        conn.execute('DELETE FROM tokens WHERE user_id IN (SELECT id FROM users WHERE email=?)',
                     (email,))
    return {'ok': True}


@app.post('/auth/register', status_code=201)
def register(credentials: VerifiedCredentials):
    email = credentials.email.strip().lower()
    if '@' not in email or '.' not in email.split('@')[-1]:
        raise HTTPException(422, 'Invalid email address')
    with db() as conn:
        if mail_enabled(email):
            conn.execute('BEGIN IMMEDIATE')
            consume_code(conn, email, 'register', credentials.code)
        try:
            conn.execute('INSERT INTO users(email,password_hash,role) VALUES(?,?,?)',
                         (email, password_hash(credentials.password), 'customer'))
        except (sqlite3.IntegrityError, psycopg.errors.UniqueViolation):
            raise HTTPException(409, 'Email already registered')
    return login(credentials)


@app.post('/auth/login')
def login(credentials: Credentials):
    with db() as conn:
        row = conn.execute('SELECT * FROM users WHERE email=?', (credentials.email.strip().lower(),)).fetchone()
        if row is None or not verify_password(credentials.password, row['password_hash']):
            raise HTTPException(401, 'Wrong email or password')
        token = secrets.token_urlsafe(32)
        conn.execute('INSERT INTO tokens(token_hash,user_id,created_at) VALUES(?,?,?)',
                     (sha256(token.encode()).hexdigest(), row['id'], timestamp()))
        return {'token': token, 'user': {'id': row['id'], 'email': row['email'],
                                        'role': row['role'], 'points': row['points']}}


@app.post('/auth/logout')
def logout(user: dict = Depends(require_user), authorization: str = Header()):
    with db() as conn:
        conn.execute('DELETE FROM tokens WHERE token_hash=?',
                     (sha256(authorization.removeprefix('Bearer ').encode()).hexdigest(),))
    return {'ok': True}


@app.get('/me')
def me(user: dict = Depends(require_user)):
    return user


@app.get('/products')
def products(q: str = '', brand: str = '', category: str = '',
             max_price_cents: int | None = Query(default=None, ge=0)):
    with db() as conn:
        rows = conn.execute('SELECT * FROM products ORDER BY id').fetchall()
        result = [product_dict(conn, row) for row in rows]
        if q:
            result = [p for p in result if q.lower() in (p['name']+' '+p['brand']).lower()]
        if brand:
            result = [p for p in result if p['brand'].lower() == brand.lower()]
        if category:
            result = [p for p in result if p['category'].lower() == category.lower()]
        if max_price_cents is not None:
            result = [p for p in result if p['sale_price_cents'] <= max_price_cents]
        return result


@app.get('/products/{product_id}/availability')
def check_branch_availability(product_id: int,
                              size: int = Query(ge=30, le=55)):
    with db() as conn:
        p = conn.execute('SELECT 1 FROM products WHERE id=?', (product_id,)).fetchone()
        if p is None:
            raise HTTPException(404, 'Product not found')
        return [
            {**dict(row), 'is_demo': True}
            for row in conn.execute(
                'SELECT s.id AS store_id,s.name AS store_name,'
                's.district,s.address_hint,v.quantity '
                'FROM store_stock v JOIN stores s ON s.id=v.store_id '
                'WHERE v.product_id=? AND v.size=? AND v.quantity>0 '
                'ORDER BY v.quantity DESC,s.name', (product_id,size))
        ]


@app.get('/products/{product_id}/reviews')
def reviews(product_id: int):
    with db() as conn:
        return [dict(r) for r in conn.execute('SELECT r.rating,r.comment,r.created_at,u.email '
                    'FROM reviews r JOIN users u ON u.id=r.user_id WHERE r.product_id=? '
                    'ORDER BY r.id DESC', (product_id,))]


@app.post('/products/{product_id}/reviews', status_code=201)
def add_review(product_id: int, review: Review, user: dict = Depends(require_role('customer'))):
    with db() as conn:
        purchased = conn.execute("SELECT 1 FROM order_items i JOIN orders o ON o.id=i.order_id "
                                 "WHERE o.user_id=? AND o.status='delivered' AND i.product_id=? LIMIT 1",
                                 (user['id'], product_id)).fetchone()
        if purchased is None:
            raise HTTPException(403, 'Review only after a delivered purchase')
        conn.execute('INSERT INTO reviews(user_id,product_id,rating,comment,created_at) VALUES(?,?,?,?,?) '
                     'ON CONFLICT(user_id,product_id) DO UPDATE SET rating=excluded.rating, '
                     'comment=excluded.comment,created_at=excluded.created_at',
                     (user['id'], product_id, review.rating, review.comment.strip(), timestamp()))
        return {'ok': True}


@app.get('/favorites')
def favorites(user: dict = Depends(require_role('customer'))):
    with db() as conn:
        return [r['product_id'] for r in conn.execute('SELECT product_id FROM favorites WHERE user_id=?',
                                                      (user['id'],))]


@app.post('/favorites/{product_id}')
def toggle_favorite(product_id: int, user: dict = Depends(require_role('customer'))):
    with db() as conn:
        if conn.execute('SELECT 1 FROM products WHERE id=?', (product_id,)).fetchone() is None:
            raise HTTPException(404, 'Unknown product')
        saved = conn.execute('SELECT 1 FROM favorites WHERE user_id=? AND product_id=?',
                             (user['id'], product_id)).fetchone()
        if saved:
            conn.execute('DELETE FROM favorites WHERE user_id=? AND product_id=?', (user['id'], product_id))
        else:
            conn.execute('INSERT INTO favorites(user_id,product_id) VALUES(?,?)', (user['id'], product_id))
        return {'favorite': not bool(saved)}


@app.post('/orders', status_code=201)
def checkout(request: Checkout, user: dict = Depends(require_role('customer'))):
    if not request.address.strip():
        raise HTTPException(422, 'Address is required')
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if request.store_id is not None:
            if conn.execute('SELECT 1 FROM stores WHERE id=?', (request.store_id,)).fetchone() is None:
                raise HTTPException(404, 'Store not found')
        if request.fulfillment == 'pickup' and request.store_id is None:
            raise HTTPException(422, 'Choose a branch for pickup')
        if request.fulfillment == 'delivery' and request.store_id is not None and not request.delivery_district:
            raise HTTPException(422, 'Choose the delivery district')
        quote = (delivery_quote(conn, request.delivery_district, request.store_id)
                 if request.fulfillment == 'delivery' and request.delivery_district else None)
        fee_cents = quote['fee_cents'] if quote is not None else 0
        subtotal = 0
        purchase: list[tuple[int, int, int, int]] = []
        quantities: dict[tuple[int, int], int] = {}
        for item in request.items:
            key = (item.product_id, item.size)
            quantities[key] = quantities.get(key, 0) + item.quantity
        if any(q > 20 for q in quantities.values()):
            raise HTTPException(422, 'Maximum 20 units of each size per order')
        for (product_id, size), quantity in quantities.items():
            row = conn.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone()
            if request.store_id is None:
                stock = conn.execute('SELECT quantity FROM stock WHERE product_id=? AND size=?',
                                     (product_id, size)).fetchone()
            else:
                stock = conn.execute('SELECT quantity FROM store_stock '
                                     'WHERE store_id=? AND product_id=? AND size=?',
                                     (request.store_id, product_id, size)).fetchone()
            if row is None or stock is None or stock['quantity'] < quantity:
                raise HTTPException(409, f'Not enough stock for product {product_id}, size {size}')
            unit_price = priced(row)
            subtotal += unit_price * quantity
            purchase.append((product_id, size, quantity, unit_price))
        coupon = request.promo_code.strip().upper()
        if coupon and coupon != 'WELCOME10':
            raise HTTPException(422, 'Unknown promo code')
        coupon_discount = subtotal // 10 if coupon == 'WELCOME10' else 0
        points = min(user['points'], (subtotal - coupon_discount) // 100) if request.use_points else 0
        # Price is recalculated server-side; the client cannot supply a fake fee.
        total = subtotal - coupon_discount - points * 100 + fee_cents
        conn.execute('UPDATE users SET points=points-? WHERE id=?', (points, user['id']))
        cursor = conn.execute(
            'INSERT INTO orders(user_id,address,status,total_cents,redeemed_points,'
            'created_at,store_id,fulfillment,delivery_district,delivery_fee_cents,'
            'eta_min_days,eta_max_days) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) RETURNING id',
            (user['id'],request.address.strip(),'placed',total,points,timestamp(),
             request.store_id,request.fulfillment,
             quote['district'] if quote else None, fee_cents,
             quote['eta_min_days'] if quote else 0,
             quote['eta_max_days'] if quote else 0))
        order_id = cursor.fetchone()['id']
        for pid, size, quantity, unit_price in purchase:
            if request.store_id is None:
                conn.execute('UPDATE stock SET quantity=quantity-? WHERE product_id=? AND size=?',
                             (quantity, pid, size))
            else:
                conn.execute('UPDATE store_stock SET quantity=quantity-? '
                             'WHERE store_id=? AND product_id=? AND size=?',
                             (quantity, request.store_id, pid, size))
            conn.execute('INSERT INTO order_items(order_id,product_id,size,quantity,price_cents) '
                         'VALUES(?,?,?,?,?)', (order_id, pid, size, quantity, unit_price))
        notify(conn, user['id'], 'Order placed', f'Order #{order_id} was created successfully.')
        return order_dict(conn, conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone())


@app.get('/orders')
def list_orders(user: dict = Depends(require_user)):
    with db() as conn:
        if user['role'] == 'admin':
            rows = conn.execute('SELECT * FROM orders ORDER BY id DESC').fetchall()
        elif user['role'] == 'courier':
            rows = conn.execute('SELECT * FROM orders WHERE courier_id=? ORDER BY id DESC',
                                (user['id'],)).fetchall()
        else:
            rows = conn.execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC',
                                (user['id'],)).fetchall()
        return [order_dict(conn, row) for row in rows]


@app.get('/orders/{order_id}')
def order_detail(order_id: int, user: dict = Depends(require_user)):
    with db() as conn:
        return order_dict(conn, visible_order(conn, order_id, user))


@app.get('/admin/couriers')
def couriers(_: dict = Depends(require_role('admin'))):
    with db() as conn:
        return [dict(r) for r in conn.execute("SELECT id,email FROM users WHERE role='courier'")]


@app.patch('/admin/orders/{order_id}')
def update_order(order_id: int, update: OrderUpdate, _: dict = Depends(require_role('admin'))):
    with db() as conn:
        row = conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Order not found')
        if update.status == 'preparing' and row['status'] != 'placed':
            raise HTTPException(409, 'Order must be placed first')
        if update.status == 'out_for_delivery' and (
            row['status'] != 'preparing' or row['fulfillment'] != 'delivery'
        ):
            raise HTTPException(409, 'Only prepared delivery orders can be dispatched')
        if update.status == 'ready_for_pickup' and (
            row['status'] != 'preparing' or row['fulfillment'] != 'pickup'
        ):
            raise HTTPException(409, 'Only prepared pickup orders can be marked ready')
        if update.status == 'out_for_delivery':
            courier = conn.execute("SELECT id FROM users WHERE id=? AND role='courier'", (update.courier_id,)).fetchone()
            if courier is None:
                raise HTTPException(422, 'Choose a valid courier')
        if update.status == 'ready_for_pickup':
            conn.execute("UPDATE orders SET status='ready_for_pickup', "
                         "otp_expires=?,attempts=0 WHERE id=?",
                         ((utcnow()+timedelta(days=3)).isoformat(), order_id))
            notify(conn, row['user_id'], 'Ready for pickup',
                   f'Order #{order_id} is ready. Open the pickup code at the store.')
        else:
            conn.execute('UPDATE orders SET status=?,courier_id=COALESCE(?,courier_id) WHERE id=?',
                         (update.status, update.courier_id, order_id))
            notify(conn, row['user_id'], 'Order status', f'Order #{order_id}: {update.status}')
        return order_dict(conn, conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone())


def generate_code(order_id: int, expires: str) -> str:
    payload = f'{order_id}:{expires}'.encode()
    digest = hmac.new(OTP_SECRET.encode(), payload, 'sha256').digest()
    return f'{int.from_bytes(digest[:8], "big") % 1000000:06d}'


@app.post('/courier/orders/{order_id}/arrive')
def courier_arrive(order_id: int, user: dict = Depends(require_role('courier'))):
    with db() as conn:
        order = visible_order(conn, order_id, user)
        can_retry = (order['status'] == 'arrived' and order['otp_expires'] and
                     utcnow() >= datetime.fromisoformat(order['otp_expires']))
        if order['status'] != 'out_for_delivery' and not can_retry:
            raise HTTPException(409, 'Order is not out for delivery')
        expires = (utcnow() + timedelta(minutes=20)).isoformat()
        conn.execute("UPDATE orders SET status='arrived',otp_expires=?,attempts=0 WHERE id=?",
                     (expires, order_id))
        notify(conn, order['user_id'], 'Courier arrived',
               f'Your courier is nearby. Open order #{order_id} to view the delivery code.')
        return {'ok': True, 'expires_at': expires}


@app.get('/orders/{order_id}/delivery-code')
def delivery_code(order_id: int, user: dict = Depends(require_role('customer'))):
    with db() as conn:
        row = visible_order(conn, order_id, user)
        if row['status'] not in ('arrived', 'ready_for_pickup') or not row['otp_expires']:
            raise HTTPException(409, 'Handoff code is not ready')
        if utcnow() >= datetime.fromisoformat(row['otp_expires']):
            raise HTTPException(410, 'Code expired. Ask courier to resend arrival notification.')
        return {'code': generate_code(order_id, row['otp_expires']),
                'expires_at': row['otp_expires']}


@app.post('/courier/orders/{order_id}/deliver')
def courier_deliver(order_id: int, request: CodeVerify,
                    user: dict = Depends(require_role('courier'))):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = visible_order(conn, order_id, user)
        if row['status'] != 'arrived':
            raise HTTPException(409, 'Courier has not marked arrival')
        if row['attempts'] >= 5:
            raise HTTPException(429, 'Too many attempts, contact admin')
        if not row['otp_expires'] or utcnow() >= datetime.fromisoformat(row['otp_expires']):
            raise HTTPException(410, 'Code expired')
        expected = generate_code(order_id, row['otp_expires'])
        if not hmac.compare_digest(request.code, expected):
            conn.execute('UPDATE orders SET attempts=attempts+1 WHERE id=?', (order_id,))
            # HTTPException inside a transactional context rolls back writes;
            # raise after commit so attempt count is retained.
            conn.commit()
            raise HTTPException(400, 'Incorrect delivery code')
        conn.execute("UPDATE orders SET status='delivered',otp_expires=NULL WHERE id=?", (order_id,))
        gained = row['total_cents'] // 1_000_000  # 1 point per 10,000 KZT spent
        conn.execute('UPDATE users SET points=points+? WHERE id=?', (gained, row['user_id']))
        notify(conn, row['user_id'], 'Order delivered',
               f'Order #{order_id} delivered. You earned {gained} loyalty points!')
        return {'ok': True, 'points_earned': gained}


@app.post('/admin/orders/{order_id}/pickup')
def confirm_pickup(order_id: int, request: CodeVerify,
                   user: dict = Depends(require_role('admin'))):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = visible_order(conn, order_id, user)
        if row['fulfillment'] != 'pickup' or row['status'] != 'ready_for_pickup':
            raise HTTPException(409, 'Order not ready for pickup')
        if row['attempts'] >= 5:
            raise HTTPException(429, 'Too many attempts')
        if not row['otp_expires'] or utcnow() >= datetime.fromisoformat(row['otp_expires']):
            raise HTTPException(410, 'Pickup code expired')
        expected = generate_code(order_id, row['otp_expires'])
        if not hmac.compare_digest(request.code, expected):
            conn.execute('UPDATE orders SET attempts=attempts+1 WHERE id=?', (order_id,))
            conn.commit()
            raise HTTPException(400, 'Incorrect pickup code')
        conn.execute("UPDATE orders SET status='delivered',otp_expires=NULL WHERE id=?",
                     (order_id,))
        gained = row['total_cents'] // 1_000_000
        conn.execute('UPDATE users SET points=points+? WHERE id=?',
                     (gained, row['user_id']))
        notify(conn, row['user_id'], 'Order collected',
               f'Pickup order #{order_id} collected at the store.')
        return {'ok': True, 'points_earned': gained}


@app.get('/notifications')
def notifications(user: dict = Depends(require_user)):
    with db() as conn:
        return [dict(r) for r in conn.execute('SELECT * FROM notifications WHERE user_id=? '
                                              'ORDER BY id DESC LIMIT 100', (user['id'],))]


@app.post('/notifications/{notification_id}/read')
def mark_read(notification_id: int, user: dict = Depends(require_user)):
    with db() as conn:
        result = conn.execute('UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?',
                              (notification_id, user['id']))
        if result.rowcount == 0:
            raise HTTPException(404, 'Notification not found')
        return {'ok': True}


@app.post('/admin/supplies', status_code=201)
def add_supply(supply: Supply, user: dict = Depends(require_role('admin'))):
    with db() as conn:
        if conn.execute('SELECT 1 FROM products WHERE id=?', (supply.product_id,)).fetchone() is None:
            raise HTTPException(404, 'Unknown product')
        conn.execute('INSERT INTO stock(product_id,size,quantity) VALUES(?,?,?) '
                     'ON CONFLICT(product_id,size) DO UPDATE SET quantity=stock.quantity+excluded.quantity',
                     (supply.product_id, supply.size, supply.quantity))
        conn.execute('INSERT INTO supplies(admin_id,product_id,size,quantity,created_at) '
                     'VALUES(?,?,?,?,?)',
                     (user['id'], supply.product_id, supply.size, supply.quantity, timestamp()))
        return {'ok': True}



@app.post('/admin/store-supplies', status_code=201)
def restock_store(supply: BranchSupply, user: dict = Depends(require_role('admin'))):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        branch = conn.execute('SELECT name FROM stores WHERE id=?',
                              (supply.store_id,)).fetchone()
        product = conn.execute('SELECT name FROM products WHERE id=?',
                               (supply.product_id,)).fetchone()
        if branch is None or product is None:
            raise HTTPException(404, 'Unknown store or product')
        old = conn.execute('SELECT quantity FROM store_stock '
                           'WHERE store_id=? AND product_id=? AND size=?',
                           (supply.store_id, supply.product_id, supply.size)).fetchone()
        previous = old['quantity'] if old is not None else 0
        conn.execute('INSERT INTO store_stock(store_id,product_id,size,quantity) '
                     'VALUES(?,?,?,?) ON CONFLICT(store_id,product_id,size) '
                     'DO UPDATE SET quantity=store_stock.quantity+excluded.quantity',
                     (supply.store_id,supply.product_id,supply.size,supply.quantity))
        sent = 0
        if previous == 0:
            waiting = conn.execute('SELECT user_id FROM restock_alerts '
                                   'WHERE active=1 AND store_id=? AND product_id=? AND size=?',
                                   (supply.store_id,supply.product_id,supply.size)).fetchall()
            for row in waiting:
                notify(conn, row['user_id'], 'Size back in stock!',
                       f"{product['name']} EU {supply.size} is now available at {branch['name']}.")
                sent += 1
            conn.execute('UPDATE restock_alerts SET active=0 '
                         'WHERE store_id=? AND product_id=? AND size=?',
                         (supply.store_id,supply.product_id,supply.size))
        return {'ok': True, 'previous': previous,
                'current': previous+supply.quantity, 'alerts_sent': sent}


@app.get('/admin/supplies')
def supply_history(_: dict = Depends(require_role('admin'))):
    with db() as conn:
        return [dict(r) for r in conn.execute('SELECT * FROM supplies ORDER BY id DESC')]


@app.patch('/admin/products/{product_id}/discount')
def set_discount(product_id: int, discount: Discount,
                 _: dict = Depends(require_role('admin'))):
    with db() as conn:
        row = conn.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Product not found')
        conn.execute('UPDATE products SET discount=? WHERE id=?', (discount.percent, product_id))
        if discount.percent > row['discount']:
            watchers = conn.execute('SELECT user_id FROM favorites WHERE product_id=?',
                                    (product_id,)).fetchall()
            for watcher in watchers:
                notify(conn, watcher['user_id'], 'Price drop!',
                       f'{row["name"]} now has {discount.percent}% off.')
        return product_dict(conn, conn.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone())


@app.get('/admin/stats')
def stats(_: dict = Depends(require_role('admin'))):
    with db() as conn:
        orders = conn.execute('SELECT COUNT(*) AS count FROM orders').fetchone()['count']
        revenue = conn.execute("SELECT COALESCE(SUM(total_cents),0) AS total FROM orders WHERE status='delivered'").fetchone()['total']
        low_stock = conn.execute('SELECT COUNT(*) AS count FROM stock WHERE quantity < 3').fetchone()['count']
        return {'orders': orders, 'revenue_cents': revenue, 'low_stock_variants': low_stock}

