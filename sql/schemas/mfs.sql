-- BanglaTau v1.0 — mfs (Shapla Pay) schema DDL
-- Generated from domains/mfs/db.json v1.0

CREATE TABLE meta (
    brand TEXT NOT NULL,
    brand_note TEXT,
    currency TEXT,
    domain TEXT,
    phone_pattern TEXT,
    today TEXT,
    version TEXT
);

CREATE TABLE fee_schedule (
    add_money_fee INTEGER DEFAULT 0,
    add_money_per_txn_cap INTEGER DEFAULT 50000,
    cash_out_daily_cap INTEGER DEFAULT 25000,
    send_money_fee INTEGER DEFAULT 0,
    cash_out_tiers_not JSON
);

CREATE TABLE accounts (
    phone TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    nid_last4 TEXT,
    dob TEXT,
    balance INTEGER DEFAULT 0,
    daily_send_limit INTEGER DEFAULT 25000,
    sent_today INTEGER DEFAULT 0,
    cash_out_today INTEGER DEFAULT 0,
    kyc_verified INTEGER DEFAULT 0,
    status TEXT DEFAULT 'active',
    joined TEXT NOT NULL
);

CREATE TABLE transactions (
    txn_id TEXT NOT NULL PRIMARY KEY,
    type TEXT NOT NULL,
    from_phone TEXT,
    to_phone TEXT,
    amount INTEGER DEFAULT 0,
    fee INTEGER DEFAULT 0,
    status TEXT DEFAULT 'completed',
    at TEXT NOT NULL,
    note TEXT
);

CREATE TABLE disputes (
    ticket TEXT NOT NULL PRIMARY KEY,
    phone TEXT NOT NULL,
    txn_id TEXT,
    reason TEXT,
    amount INTEGER DEFAULT 0,
    status TEXT DEFAULT 'open',
    opened_at TEXT NOT NULL,
    resolution_eta TEXT
);

CREATE TABLE pin_resets (
    reset_id TEXT NOT NULL PRIMARY KEY,
    phone TEXT NOT NULL,
    status TEXT DEFAULT 'otp_sent',
    opened_at TEXT NOT NULL,
    note TEXT
);

CREATE TABLE counters (
    dispute INTEGER DEFAULT 5000,
    reset INTEGER DEFAULT 700,
    txn INTEGER DEFAULT 0
);