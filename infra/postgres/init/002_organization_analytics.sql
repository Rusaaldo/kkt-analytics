-- Очищаем старые агрегаты: они не разделены по организациям.
TRUNCATE TABLE
    mart_daily_sales,
    mart_categories,
    mart_payments;

-- Добавляем связь витрин с организациями.
ALTER TABLE mart_daily_sales
    ADD COLUMN org_id INTEGER NOT NULL
    REFERENCES organizations(org_id);

ALTER TABLE mart_categories
    ADD COLUMN org_id INTEGER NOT NULL
    REFERENCES organizations(org_id);

ALTER TABLE mart_payments
    ADD COLUMN org_id INTEGER NOT NULL
    REFERENCES organizations(org_id);

-- Меняем ключи: теперь агрегаты разделяются по организации.
ALTER TABLE mart_daily_sales
    DROP CONSTRAINT mart_daily_sales_pkey;

ALTER TABLE mart_daily_sales
    ADD PRIMARY KEY (report_date, org_id);

ALTER TABLE mart_categories
    DROP CONSTRAINT mart_categories_pkey;

ALTER TABLE mart_categories
    ADD PRIMARY KEY (report_date, org_id, item_type);

ALTER TABLE mart_payments
    DROP CONSTRAINT mart_payments_pkey;

ALTER TABLE mart_payments
    ADD PRIMARY KEY (report_date, org_id, payment_type);