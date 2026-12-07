-- BanglaTau v1.0 — bank (Kodom Bank PLC) schema DDL
-- Generated from domains/bank/db.json v1.0

CREATE TABLE meta (
    brand TEXT NOT NULL,
    brand_note TEXT,
    currency TEXT,
    domain TEXT,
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

CREATE TABLE customers (
    customer_id TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT,
    nid_last4 TEXT,
    dob TEXT,
    kyc INTEGER DEFAULT 0,
    segment TEXT
);

CREATE TABLE accounts (
    account_no TEXT NOT NULL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    type TEXT DEFAULT 'checking',
    balance INTEGER DEFAULT 0,
    min_balance INTEGER DEFAULT 0,
    branch TEXT,
    status TEXT DEFAULT 'active',
    opened TEXT NOT NULL,
    interest_rate REAL DEFAULT 0.0
);

CREATE TABLE cards (
    card_no TEXT NOT NULL PRIMARY KEY,
    account_no TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    status TEXT DEFAULT 'active',
    daily_limit INTEGER DEFAULT 0,
    used_today INTEGER DEFAULT 0,
    network TEXT,
    masked TEXT
);

CREATE TABLE transactions (
    txn_id TEXT NOT NULL PRIMARY KEY,
    account_no TEXT NOT NULL,
    type TEXT NOT NULL,
    amount INTEGER DEFAULT 0,
    fee INTEGER DEFAULT 0,
    at TEXT NOT NULL,
    status TEXT DEFAULT 'completed',
    counterparty TEXT,
    note TEXT
);

CREATE TABLE loans (
    loan_id TEXT NOT NULL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    account_no TEXT NOT NULL,
    type TEXT NOT NULL,
    principal INTEGER DEFAULT 0,
    outstanding INTEGER DEFAULT 0,
    emi INTEGER DEFAULT 0,
    next_due TEXT,
    status TEXT DEFAULT 'active',
    overdue_days INTEGER DEFAULT 0
);

CREATE TABLE fixed_deposits (
    fd_id TEXT NOT NULL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    account_no TEXT NOT NULL,
    principal INTEGER DEFAULT 0,
    rate REAL DEFAULT 0.0,
    start TEXT NOT NULL,
    maturity TEXT NOT NULL,
    status TEXT DEFAULT 'active'
);

CREATE TABLE cheque_requests (
    request_id TEXT NOT NULL PRIMARY KEY,
    account_no TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL,
    note TEXT
);

CREATE TABLE disputes (
    dispute_id TEXT NOT NULL PRIMARY KEY,
    account_no TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    reason TEXT,
    amount INTEGER DEFAULT 0,
    status TEXT DEFAULT 'open',
    opened_at TEXT NOT NULL,
    resolution_eta TEXT
);

CREATE TABLE counters (
    dispute INTEGER DEFAULT 0,
    loan INTEGER DEFAULT 0,
    fd INTEGER DEFAULT 0
);