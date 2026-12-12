-- =====================================================
-- KKT-Analytics: первоначальная схема базы данных
-- =====================================================

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    full_name VARCHAR(255),
    email VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS organizations (
    org_id INTEGER PRIMARY KEY,
    org_name VARCHAR(255) NOT NULL,
    legal_form VARCHAR(10) NOT NULL
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INTEGER PRIMARY KEY,
    invoice_type SMALLINT NOT NULL,
    invoice_sum NUMERIC(10, 2) NOT NULL
        CHECK (invoice_sum >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS checks (
    check_id INTEGER PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL,
    check_sum NUMERIC(10, 2) NOT NULL
        CHECK (check_sum >= 0),
    user_id INTEGER NOT NULL REFERENCES users(user_id),
    org_id INTEGER NOT NULL REFERENCES organizations(org_id),
    invoice_id INTEGER NOT NULL REFERENCES invoices(invoice_id),
    payment_type VARCHAR(20) NOT NULL
);

CREATE TABLE IF NOT EXISTS items (
    item_id INTEGER PRIMARY KEY,
    item_name VARCHAR(255) NOT NULL,
    item_price NUMERIC(10, 2) NOT NULL
        CHECK (item_price > 0),
    item_type SMALLINT NOT NULL,
    item_quantity NUMERIC(8, 3) NOT NULL
        CHECK (item_quantity > 0),
    item_sum NUMERIC(10, 2) NOT NULL
        CHECK (item_sum > 0),
    check_id INTEGER NOT NULL
        REFERENCES checks(check_id) ON DELETE CASCADE
);

-- Реестр чеков, не прошедших проверку
CREATE TABLE IF NOT EXISTS invalid_receipts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    raw_data JSONB NOT NULL,
    errors JSONB NOT NULL
);

-- =====================================================
-- Индексы для ускорения запросов
-- =====================================================

CREATE INDEX IF NOT EXISTS idx_checks_created_at
    ON checks(created_at);

CREATE INDEX IF NOT EXISTS idx_checks_user_id
    ON checks(user_id);

CREATE INDEX IF NOT EXISTS idx_checks_org_id
    ON checks(org_id);

CREATE INDEX IF NOT EXISTS idx_items_check_id
    ON items(check_id);

CREATE INDEX IF NOT EXISTS idx_items_type
    ON items(item_type);

CREATE INDEX IF NOT EXISTS idx_invalid_received_at
    ON invalid_receipts(received_at);

-- =====================================================
-- Аналитические витрины
-- =====================================================

CREATE TABLE IF NOT EXISTS mart_daily_sales (
    report_date DATE PRIMARY KEY,
    revenue NUMERIC(14, 2) NOT NULL DEFAULT 0,
    checks_count BIGINT NOT NULL DEFAULT 0,
    average_check NUMERIC(14, 2) NOT NULL DEFAULT 0,
    unique_customers BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS mart_categories (
    report_date DATE NOT NULL,
    item_type SMALLINT NOT NULL,
    items_count NUMERIC(14, 3) NOT NULL DEFAULT 0,
    revenue NUMERIC(14, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (report_date, item_type)
);

CREATE TABLE IF NOT EXISTS mart_payments (
    report_date DATE NOT NULL,
    payment_type VARCHAR(20) NOT NULL,
    revenue NUMERIC(14, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (report_date, payment_type)
);

CREATE INDEX IF NOT EXISTS idx_mart_categories_date
    ON mart_categories(report_date);

CREATE INDEX IF NOT EXISTS idx_mart_payments_date
    ON mart_payments(report_date);