-- BanglaTau v1.0 — fcommerce (KenaBazaar) schema DDL
-- Generated from domains/fcommerce/db.json v1.0

CREATE TABLE meta (
    brand TEXT NOT NULL,
    brand_note TEXT,
    currency TEXT,
    domain TEXT,
    today TEXT,
    version TEXT
);

CREATE TABLE delivery (
    delivery_id TEXT NOT NULL PRIMARY KEY,
    order_id TEXT NOT NULL,
    address TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    delivered_at TEXT,
    note TEXT
);

CREATE TABLE return_policy (
    policy_id TEXT NOT NULL PRIMARY KEY,
    description_bn TEXT,
    description_en TEXT,
    forbidden_actions TEXT
);

CREATE TABLE customers (
    customer_id TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT,
    district TEXT,
    address TEXT,
    joined TEXT NOT NULL
);

CREATE TABLE products (
    sku TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    name_bn TEXT,
    price INTEGER DEFAULT 0,
    stock INTEGER DEFAULT 0,
    category TEXT,
    seller TEXT
);

CREATE TABLE orders (
    order_id TEXT NOT NULL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    items JSON NOT NULL,
    subtotal INTEGER DEFAULT 0,
    delivery_fee INTEGER DEFAULT 0,
    total INTEGER DEFAULT 0,
    payment_method TEXT DEFAULT 'cash',
    status TEXT DEFAULT 'pending',
    placed_at TEXT NOT NULL,
    delivered_at TEXT,
    tracking TEXT,
    address TEXT NOT NULL
);

CREATE TABLE returns (
    return_id TEXT NOT NULL PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    qty INTEGER DEFAULT 1,
    reason TEXT,
    status TEXT DEFAULT 'pending',
    requested_at TEXT NOT NULL,
    refund_estimate INTEGER DEFAULT 0
);

CREATE TABLE refunds (
    refund_id TEXT NOT NULL PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount INTEGER DEFAULT 0,
    method TEXT DEFAULT 'cash',
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL,
    eta TEXT
);

CREATE TABLE tickets (
    ticket_id TEXT NOT NULL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    order_id TEXT,
    subject TEXT NOT NULL,
    status TEXT DEFAULT 'open',
    opened_at TEXT NOT NULL,
    note TEXT
);