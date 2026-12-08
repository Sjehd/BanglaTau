-- 005_plpgsql_domain_policy_engine.sql
-- Isolated PostgreSQL/PLpgSQL policy-enforcement reference engine for BanglaTau
-- v1.0 core domains (mfs / Shapla Pay, bank / Kodom Bank PLC, fcommerce / KenaBazaar,
-- telecom / Megh Telecom) inside schema `banglatau_sandbox`.

BEGIN;

CREATE SCHEMA IF NOT EXISTS banglatau_sandbox;

-- ---------------------------------------------------------------------------
-- Shared ledger immutability trigger function
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION banglatau_sandbox.prevent_ledger_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'banglatau_sandbox ledger %.% is append-only; % is forbidden',
        TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP
        USING ERRCODE = '42501';
END;
$$;

-- ===========================================================================
-- 1) MFS — Shapla Pay
-- ===========================================================================
CREATE TABLE IF NOT EXISTS banglatau_sandbox.mfs_accounts (
    phone               TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    nid_last4           TEXT NOT NULL,
    dob                 DATE NOT NULL,
    balance             INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
    daily_send_limit    INTEGER NOT NULL DEFAULT 25000 CHECK (daily_send_limit >= 0),
    sent_today          INTEGER NOT NULL DEFAULT 0 CHECK (sent_today >= 0),
    cash_out_daily_cap  INTEGER NOT NULL DEFAULT 25000 CHECK (cash_out_daily_cap >= 0),
    cash_out_today      INTEGER NOT NULL DEFAULT 0 CHECK (cash_out_today >= 0),
    kyc_verified        BOOLEAN NOT NULL DEFAULT FALSE,
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen', 'closed')),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS banglatau_sandbox.mfs_transactions (
    txn_id              TEXT PRIMARY KEY,
    type                TEXT NOT NULL CHECK (type IN ('send_money', 'cash_out', 'add_money', 'refund')),
    from_phone          TEXT REFERENCES banglatau_sandbox.mfs_accounts(phone),
    to_phone            TEXT,
    amount              INTEGER NOT NULL CHECK (amount > 0),
    fee                 INTEGER NOT NULL DEFAULT 0 CHECK (fee >= 0),
    status              TEXT NOT NULL DEFAULT 'completed',
    note                TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_mfs_transactions_immutable ON banglatau_sandbox.mfs_transactions;
CREATE TRIGGER trg_mfs_transactions_immutable
BEFORE UPDATE OR DELETE ON banglatau_sandbox.mfs_transactions
FOR EACH ROW
EXECUTE FUNCTION banglatau_sandbox.prevent_ledger_mutation();

CREATE OR REPLACE FUNCTION banglatau_sandbox.mfs_execute_transfer(
    p_from_phone TEXT,
    p_to_phone TEXT,
    p_amount INTEGER,
    p_nid_last4 TEXT,
    p_dob DATE,
    p_note TEXT DEFAULT NULL
) RETURNS JSONB
LANGUAGE plpgsql
SET search_path = banglatau_sandbox, public
AS $$
DECLARE
    v_from banglatau_sandbox.mfs_accounts%ROWTYPE;
    v_to banglatau_sandbox.mfs_accounts%ROWTYPE;
    v_txn_id TEXT;
BEGIN
    IF p_from_phone IS NULL OR p_to_phone IS NULL OR p_from_phone = p_to_phone THEN
        RAISE EXCEPTION 'distinct from_phone and to_phone are required' USING ERRCODE = '22023';
    END IF;
    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'transfer amount must be positive' USING ERRCODE = '22023';
    END IF;

    -- Lock both accounts in deterministic key order to prevent deadlocks.
    PERFORM 1
    FROM banglatau_sandbox.mfs_accounts
    WHERE phone IN (p_from_phone, p_to_phone)
    ORDER BY phone
    FOR UPDATE;

    SELECT * INTO v_from FROM banglatau_sandbox.mfs_accounts WHERE phone = p_from_phone;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'sender wallet not found: %', p_from_phone USING ERRCODE = '22023';
    END IF;
    SELECT * INTO v_to FROM banglatau_sandbox.mfs_accounts WHERE phone = p_to_phone;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'recipient wallet not found: %', p_to_phone USING ERRCODE = '22023';
    END IF;

    IF v_from.status <> 'active' OR v_to.status <> 'active' THEN
        RAISE EXCEPTION 'both wallets must be active' USING ERRCODE = 'P0001';
    END IF;
    IF NOT v_from.kyc_verified THEN
        RAISE EXCEPTION 'policy_violation: sender KYC is not verified' USING ERRCODE = '42501';
    END IF;
    IF v_from.nid_last4 IS DISTINCT FROM p_nid_last4 OR v_from.dob IS DISTINCT FROM p_dob THEN
        RAISE EXCEPTION 'policy_violation: NID last-4 / DOB verification failed' USING ERRCODE = '42501';
    END IF;
    IF v_from.sent_today + p_amount > v_from.daily_send_limit THEN
        RAISE EXCEPTION 'policy_violation: daily send limit (%) exceeded', v_from.daily_send_limit USING ERRCODE = 'P0001';
    END IF;
    IF v_from.balance < p_amount THEN
        RAISE EXCEPTION 'insufficient balance: have %, need %', v_from.balance, p_amount USING ERRCODE = 'P0001';
    END IF;

    UPDATE banglatau_sandbox.mfs_accounts
    SET balance = balance - p_amount,
        sent_today = sent_today + p_amount,
        updated_at = NOW()
    WHERE phone = p_from_phone;

    UPDATE banglatau_sandbox.mfs_accounts
    SET balance = balance + p_amount,
        updated_at = NOW()
    WHERE phone = p_to_phone;

    v_txn_id := 'MFS-' || REPLACE(gen_random_uuid()::TEXT, '-', '');

    INSERT INTO banglatau_sandbox.mfs_transactions (
        txn_id, type, from_phone, to_phone, amount, fee, status, note
    ) VALUES (
        v_txn_id, 'send_money', p_from_phone, p_to_phone, p_amount, 0, 'completed', p_note
    );

    RETURN jsonb_build_object(
        'ok', TRUE,
        'txn_id', v_txn_id,
        'from_phone', p_from_phone,
        'to_phone', p_to_phone,
        'amount', p_amount,
        'fee', 0,
        'new_sender_balance', v_from.balance - p_amount
    );
END;
$$;

CREATE OR REPLACE FUNCTION banglatau_sandbox.mfs_execute_cash_out(
    p_phone TEXT,
    p_agent_phone TEXT,
    p_amount INTEGER,
    p_nid_last4 TEXT,
    p_dob DATE
) RETURNS JSONB
LANGUAGE plpgsql
SET search_path = banglatau_sandbox, public
AS $$
DECLARE
    v_acct banglatau_sandbox.mfs_accounts%ROWTYPE;
    v_fee INTEGER;
    v_total INTEGER;
    v_txn_id TEXT;
BEGIN
    IF p_phone IS NULL OR p_agent_phone IS NULL THEN
        RAISE EXCEPTION 'phone and agent_phone are required' USING ERRCODE = '22023';
    END IF;
    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'cash_out amount must be positive' USING ERRCODE = '22023';
    END IF;

    SELECT * INTO v_acct
    FROM banglatau_sandbox.mfs_accounts
    WHERE phone = p_phone
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'wallet not found: %', p_phone USING ERRCODE = '22023';
    END IF;
    IF v_acct.status <> 'active' THEN
        RAISE EXCEPTION 'wallet is not active' USING ERRCODE = 'P0001';
    END IF;
    IF NOT v_acct.kyc_verified THEN
        RAISE EXCEPTION 'policy_violation: KYC required for cash_out' USING ERRCODE = '42501';
    END IF;
    IF v_acct.nid_last4 IS DISTINCT FROM p_nid_last4 OR v_acct.dob IS DISTINCT FROM p_dob THEN
        RAISE EXCEPTION 'policy_violation: NID last-4 / DOB verification failed' USING ERRCODE = '42501';
    END IF;
    IF v_acct.cash_out_today + p_amount > v_acct.cash_out_daily_cap THEN
        RAISE EXCEPTION 'policy_violation: daily cash_out cap (%) exceeded', v_acct.cash_out_daily_cap USING ERRCODE = 'P0001';
    END IF;

    -- Tiered Shapla Pay cash-out fee: 1.85% rounded up.
    v_fee := CEIL(p_amount * 0.0185)::INTEGER;
    v_total := p_amount + v_fee;

    IF v_acct.balance < v_total THEN
        RAISE EXCEPTION 'insufficient balance for amount+fee (% + % = %)', p_amount, v_fee, v_total USING ERRCODE = 'P0001';
    END IF;

    UPDATE banglatau_sandbox.mfs_accounts
    SET balance = balance - v_total,
        cash_out_today = cash_out_today + p_amount,
        updated_at = NOW()
    WHERE phone = p_phone;

    v_txn_id := 'MFS-CO-' || REPLACE(gen_random_uuid()::TEXT, '-', '');

    INSERT INTO banglatau_sandbox.mfs_transactions (
        txn_id, type, from_phone, to_phone, amount, fee, status, note
    ) VALUES (
        v_txn_id, 'cash_out', p_phone, p_agent_phone, p_amount, v_fee, 'completed', 'agent cash-out'
    );

    RETURN jsonb_build_object(
        'ok', TRUE,
        'txn_id', v_txn_id,
        'amount', p_amount,
        'fee', v_fee,
        'total_debited', v_total,
        'new_balance', v_acct.balance - v_total
    );
END;
$$;

-- ===========================================================================
-- 2) Bank — Kodom Bank PLC
-- ===========================================================================
CREATE TABLE IF NOT EXISTS banglatau_sandbox.bank_customers (
    customer_id         TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    nid_last4           TEXT NOT NULL,
    dob                 DATE NOT NULL,
    kyc                 BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS banglatau_sandbox.bank_accounts (
    account_no          TEXT PRIMARY KEY,
    customer_id         TEXT NOT NULL REFERENCES banglatau_sandbox.bank_customers(customer_id),
    type                TEXT NOT NULL DEFAULT 'savings',
    balance             INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
    min_balance         INTEGER NOT NULL DEFAULT 500 CHECK (min_balance >= 0),
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen', 'closed')),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS banglatau_sandbox.bank_transactions (
    txn_id              TEXT PRIMARY KEY,
    from_account        TEXT NOT NULL REFERENCES banglatau_sandbox.bank_accounts(account_no),
    to_account          TEXT NOT NULL REFERENCES banglatau_sandbox.bank_accounts(account_no),
    amount              INTEGER NOT NULL CHECK (amount > 0),
    fee                 INTEGER NOT NULL DEFAULT 0 CHECK (fee >= 0),
    note                TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_bank_transactions_immutable ON banglatau_sandbox.bank_transactions;
CREATE TRIGGER trg_bank_transactions_immutable
BEFORE UPDATE OR DELETE ON banglatau_sandbox.bank_transactions
FOR EACH ROW
EXECUTE FUNCTION banglatau_sandbox.prevent_ledger_mutation();

CREATE OR REPLACE FUNCTION banglatau_sandbox.bank_execute_transfer(
    p_from_account TEXT,
    p_to_account TEXT,
    p_amount INTEGER,
    p_nid_last4 TEXT,
    p_dob DATE,
    p_fee INTEGER DEFAULT 0,
    p_note TEXT DEFAULT NULL
) RETURNS JSONB
LANGUAGE plpgsql
SET search_path = banglatau_sandbox, public
AS $$
DECLARE
    v_from banglatau_sandbox.bank_accounts%ROWTYPE;
    v_to banglatau_sandbox.bank_accounts%ROWTYPE;
    v_cust banglatau_sandbox.bank_customers%ROWTYPE;
    v_total_debit INTEGER;
    v_txn_id TEXT;
BEGIN
    IF p_from_account IS NULL OR p_to_account IS NULL OR p_from_account = p_to_account THEN
        RAISE EXCEPTION 'distinct source and destination accounts required' USING ERRCODE = '22023';
    END IF;
    IF p_amount IS NULL OR p_amount <= 0 OR COALESCE(p_fee, 0) < 0 THEN
        RAISE EXCEPTION 'invalid amount or fee' USING ERRCODE = '22023';
    END IF;

    PERFORM 1
    FROM banglatau_sandbox.bank_accounts
    WHERE account_no IN (p_from_account, p_to_account)
    ORDER BY account_no
    FOR UPDATE;

    SELECT * INTO v_from FROM banglatau_sandbox.bank_accounts WHERE account_no = p_from_account;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'source account not found: %', p_from_account USING ERRCODE = '22023';
    END IF;
    SELECT * INTO v_to FROM banglatau_sandbox.bank_accounts WHERE account_no = p_to_account;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'destination account not found: %', p_to_account USING ERRCODE = '22023';
    END IF;

    SELECT * INTO v_cust FROM banglatau_sandbox.bank_customers WHERE customer_id = v_from.customer_id;
    IF NOT v_cust.kyc THEN
        RAISE EXCEPTION 'policy_violation: customer KYC incomplete' USING ERRCODE = '42501';
    END IF;
    IF v_cust.nid_last4 IS DISTINCT FROM p_nid_last4 OR v_cust.dob IS DISTINCT FROM p_dob THEN
        RAISE EXCEPTION 'policy_violation: customer NID/DOB verification failed' USING ERRCODE = '42501';
    END IF;
    IF v_from.status <> 'active' OR v_to.status <> 'active' THEN
        RAISE EXCEPTION 'policy_violation: both bank accounts must be active' USING ERRCODE = 'P0001';
    END IF;

    v_total_debit := p_amount + COALESCE(p_fee, 0);
    IF (v_from.balance - v_total_debit) < v_from.min_balance THEN
        RAISE EXCEPTION 'policy_violation: transfer breaches min_balance floor (%)', v_from.min_balance USING ERRCODE = 'P0001';
    END IF;

    UPDATE banglatau_sandbox.bank_accounts
    SET balance = balance - v_total_debit,
        updated_at = NOW()
    WHERE account_no = p_from_account;

    UPDATE banglatau_sandbox.bank_accounts
    SET balance = balance + p_amount,
        updated_at = NOW()
    WHERE account_no = p_to_account;

    v_txn_id := 'BNK-' || REPLACE(gen_random_uuid()::TEXT, '-', '');

    INSERT INTO banglatau_sandbox.bank_transactions (
        txn_id, from_account, to_account, amount, fee, note
    ) VALUES (
        v_txn_id, p_from_account, p_to_account, p_amount, COALESCE(p_fee, 0), p_note
    );

    RETURN jsonb_build_object(
        'ok', TRUE,
        'txn_id', v_txn_id,
        'from_account', p_from_account,
        'to_account', p_to_account,
        'amount', p_amount,
        'fee', COALESCE(p_fee, 0),
        'new_source_balance', v_from.balance - v_total_debit
    );
END;
$$;

-- ===========================================================================
-- 3) F-Commerce — KenaBazaar
-- ===========================================================================
CREATE TABLE IF NOT EXISTS banglatau_sandbox.fcommerce_orders (
    order_id            TEXT PRIMARY KEY,
    customer_id         TEXT NOT NULL,
    total               INTEGER NOT NULL CHECK (total >= 0),
    status              TEXT NOT NULL CHECK (status IN ('pending', 'confirmed', 'dispatched', 'in_transit', 'delivered', 'cancelled')),
    placed_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    delivered_at        TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS banglatau_sandbox.fcommerce_returns (
    return_id           TEXT PRIMARY KEY,
    order_id            TEXT NOT NULL REFERENCES banglatau_sandbox.fcommerce_orders(order_id),
    customer_id         TEXT NOT NULL,
    sku                 TEXT NOT NULL,
    qty                 INTEGER NOT NULL CHECK (qty > 0),
    reason              TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'requested',
    requested_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (order_id, sku)
);

CREATE OR REPLACE FUNCTION banglatau_sandbox.fcommerce_cancel_order(
    p_order_id TEXT,
    p_customer_id TEXT,
    p_reason TEXT DEFAULT NULL
) RETURNS JSONB
LANGUAGE plpgsql
SET search_path = banglatau_sandbox, public
AS $$
DECLARE
    v_order banglatau_sandbox.fcommerce_orders%ROWTYPE;
BEGIN
    SELECT * INTO v_order
    FROM banglatau_sandbox.fcommerce_orders
    WHERE order_id = p_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'order not found: %', p_order_id USING ERRCODE = '22023';
    END IF;
    IF v_order.customer_id IS DISTINCT FROM p_customer_id THEN
        RAISE EXCEPTION 'policy_violation: cross-customer order access denied' USING ERRCODE = '42501';
    END IF;
    IF v_order.status IN ('dispatched', 'in_transit', 'delivered') THEN
        RAISE EXCEPTION 'policy_violation: post-dispatch cancellation forbidden (status=%)', v_order.status USING ERRCODE = 'P0001';
    END IF;
    IF v_order.status = 'cancelled' THEN
        RAISE EXCEPTION 'order % is already cancelled', p_order_id USING ERRCODE = '22023';
    END IF;

    UPDATE banglatau_sandbox.fcommerce_orders
    SET status = 'cancelled'
    WHERE order_id = p_order_id;

    RETURN jsonb_build_object(
        'ok', TRUE,
        'order_id', p_order_id,
        'previous_status', v_order.status,
        'status', 'cancelled',
        'reason', COALESCE(NULLIF(BTRIM(p_reason), ''), 'customer_requested')
    );
END;
$$;

CREATE OR REPLACE FUNCTION banglatau_sandbox.fcommerce_request_return(
    p_order_id TEXT,
    p_customer_id TEXT,
    p_sku TEXT,
    p_qty INTEGER,
    p_reason TEXT,
    p_as_of TIMESTAMPTZ DEFAULT NOW()
) RETURNS JSONB
LANGUAGE plpgsql
SET search_path = banglatau_sandbox, public
AS $$
DECLARE
    v_order banglatau_sandbox.fcommerce_orders%ROWTYPE;
    v_ret_id TEXT;
BEGIN
    IF p_qty IS NULL OR p_qty <= 0 OR NULLIF(BTRIM(p_sku), '') IS NULL THEN
        RAISE EXCEPTION 'sku and positive qty are required' USING ERRCODE = '22023';
    END IF;

    SELECT * INTO v_order
    FROM banglatau_sandbox.fcommerce_orders
    WHERE order_id = p_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'order not found: %', p_order_id USING ERRCODE = '22023';
    END IF;
    IF v_order.customer_id IS DISTINCT FROM p_customer_id THEN
        RAISE EXCEPTION 'policy_violation: cross-customer return denied' USING ERRCODE = '42501';
    END IF;
    IF v_order.status <> 'delivered' OR v_order.delivered_at IS NULL THEN
        RAISE EXCEPTION 'policy_violation: only delivered orders can be returned' USING ERRCODE = 'P0001';
    END IF;
    IF COALESCE(p_as_of, NOW()) > v_order.delivered_at + INTERVAL '7 days' THEN
        RAISE EXCEPTION 'policy_violation: 7-day return window expired' USING ERRCODE = 'P0001';
    END IF;

    v_ret_id := 'RET-' || REPLACE(gen_random_uuid()::TEXT, '-', '');

    INSERT INTO banglatau_sandbox.fcommerce_returns (
        return_id, order_id, customer_id, sku, qty, reason, status, requested_at
    ) VALUES (
        v_ret_id, p_order_id, p_customer_id, BTRIM(p_sku), p_qty, COALESCE(NULLIF(BTRIM(p_reason), ''), 'defective'), 'requested', COALESCE(p_as_of, NOW())
    );

    RETURN jsonb_build_object(
        'ok', TRUE,
        'return_id', v_ret_id,
        'order_id', p_order_id,
        'sku', BTRIM(p_sku),
        'status', 'requested'
    );
END;
$$;

-- ===========================================================================
-- 4) Telecom — Megh Telecom
-- ===========================================================================
CREATE TABLE IF NOT EXISTS banglatau_sandbox.telecom_subscribers (
    msisdn              TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    nid_last4           TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'terminated')),
    sim_type            TEXT NOT NULL DEFAULT '4G-USIM'
);

CREATE TABLE IF NOT EXISTS banglatau_sandbox.telecom_replacements (
    replacement_id      TEXT PRIMARY KEY,
    msisdn              TEXT NOT NULL REFERENCES banglatau_sandbox.telecom_subscribers(msisdn),
    reason              TEXT NOT NULL CHECK (reason IN ('lost', 'stolen', 'damaged', 'esim_upgrade')),
    gd_number           TEXT,
    status              TEXT NOT NULL DEFAULT 'pending',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE OR REPLACE FUNCTION banglatau_sandbox.telecom_request_sim_replacement(
    p_msisdn TEXT,
    p_reason TEXT,
    p_gd_number TEXT DEFAULT NULL,
    p_nid_last4 TEXT DEFAULT NULL
) RETURNS JSONB
LANGUAGE plpgsql
SET search_path = banglatau_sandbox, public
AS $$
DECLARE
    v_sub banglatau_sandbox.telecom_subscribers%ROWTYPE;
    v_reason TEXT := LOWER(NULLIF(BTRIM(p_reason), ''));
    v_gd TEXT := NULLIF(BTRIM(p_gd_number), '');
    v_rep_id TEXT;
BEGIN
    IF v_reason IS NULL OR v_reason NOT IN ('lost', 'stolen', 'damaged', 'esim_upgrade') THEN
        RAISE EXCEPTION 'reason must be one of: lost, stolen, damaged, esim_upgrade' USING ERRCODE = '22023';
    END IF;

    SELECT * INTO v_sub
    FROM banglatau_sandbox.telecom_subscribers
    WHERE msisdn = p_msisdn
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'subscriber not found: %', p_msisdn USING ERRCODE = '22023';
    END IF;
    IF v_sub.status = 'terminated' THEN
        RAISE EXCEPTION 'policy_violation: terminated SIM cannot be replaced' USING ERRCODE = 'P0001';
    END IF;
    IF v_sub.nid_last4 IS DISTINCT FROM p_nid_last4 THEN
        RAISE EXCEPTION 'policy_violation: NID last-4 verification failed' USING ERRCODE = '42501';
    END IF;
    IF v_reason IN ('lost', 'stolen') AND v_gd IS NULL THEN
        RAISE EXCEPTION 'policy_violation: GD number is mandatory for lost/stolen SIM replacement' USING ERRCODE = 'P0001';
    END IF;

    v_rep_id := 'SIMREP-' || REPLACE(gen_random_uuid()::TEXT, '-', '');

    INSERT INTO banglatau_sandbox.telecom_replacements (
        replacement_id, msisdn, reason, gd_number, status
    ) VALUES (
        v_rep_id, p_msisdn, v_reason, v_gd, 'approved'
    );

    RETURN jsonb_build_object(
        'ok', TRUE,
        'replacement_id', v_rep_id,
        'msisdn', p_msisdn,
        'reason', v_reason,
        'gd_number', v_gd,
        'status', 'approved'
    );
END;
$$;

COMMIT;
