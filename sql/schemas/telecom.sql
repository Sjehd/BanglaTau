-- BanglaTau v1.0 — telecom (Megh Telecom) schema DDL
-- Generated from domains/telecom/db.json v1.0

CREATE TABLE meta (
    brand TEXT NOT NULL,
    brand_note TEXT,
    currency TEXT,
    domain TEXT,
    today TEXT,
    version TEXT
);

CREATE TABLE subscribers (
    msisdn TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    nid_last4 TEXT,
    dob TEXT,
    plan_code TEXT,
    status TEXT DEFAULT 'active',
    balance INTEGER DEFAULT 0,
    data_mb INTEGER DEFAULT 0,
    minutes INTEGER DEFAULT 0,
    sms INTEGER DEFAULT 0,
    roaming_enabled INTEGER DEFAULT 0,
    sim_type TEXT,
    activated TEXT NOT NULL
);

CREATE TABLE plans (
    plan_code TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    name_bn TEXT,
    price INTEGER DEFAULT 0,
    data_mb INTEGER DEFAULT 0,
    minutes INTEGER DEFAULT 0,
    sms INTEGER DEFAULT 0,
    type TEXT DEFAULT 'prepaid'
);

CREATE TABLE packs (
    pack_code TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    price INTEGER DEFAULT 0,
    data_mb INTEGER DEFAULT 0,
    minutes INTEGER DEFAULT 0,
    sms INTEGER DEFAULT 0,
    validity_days INTEGER DEFAULT 0,
    roaming_only INTEGER DEFAULT 0
);

CREATE TABLE bills (
    bill_id TEXT NOT NULL PRIMARY KEY,
    msisdn TEXT NOT NULL,
    month TEXT NOT NULL,
    amount INTEGER DEFAULT 0,
    due_date TEXT NOT NULL,
    status TEXT DEFAULT 'unpaid',
    paid_at TEXT,
    method TEXT
);

CREATE TABLE recharges (
    recharge_id TEXT NOT NULL PRIMARY KEY,
    msisdn TEXT NOT NULL,
    amount INTEGER DEFAULT 0,
    method TEXT DEFAULT 'cash',
    at TEXT NOT NULL
);

CREATE TABLE tickets (
    ticket_id TEXT NOT NULL PRIMARY KEY,
    msisdn TEXT NOT NULL,
    subject TEXT NOT NULL,
    status TEXT DEFAULT 'open',
    opened_at TEXT NOT NULL,
    note TEXT
);

CREATE TABLE replacements (
    replacement_id TEXT NOT NULL PRIMARY KEY,
    msisdn TEXT NOT NULL,
    reason TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL,
    note TEXT
);

CREATE TABLE counters (
    subscriber INTEGER DEFAULT 0,
    pack INTEGER DEFAULT 0,
    bill INTEGER DEFAULT 0
);