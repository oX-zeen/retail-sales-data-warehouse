CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    year_month TEXT NOT NULL,
    year INTEGER NOT NULL
);

CREATE TABLE dim_product (
    product_id TEXT PRIMARY KEY NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL
);

CREATE TABLE dim_store (
    store_id TEXT PRIMARY KEY NOT NULL,
    store_name TEXT NOT NULL,
    city TEXT NOT NULL
);

-- Grain: one product line in a retail order.
CREATE TABLE fact_sales (
    line_id TEXT PRIMARY KEY NOT NULL,
    order_id TEXT NOT NULL,
    date_key INTEGER NOT NULL REFERENCES dim_date (date_key),
    product_id TEXT NOT NULL REFERENCES dim_product (product_id),
    store_id TEXT NOT NULL REFERENCES dim_store (store_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents > 0),
    discount_cents INTEGER NOT NULL CHECK (discount_cents >= 0),
    net_sales_cents INTEGER NOT NULL CHECK (
        net_sales_cents >= 0 AND net_sales_cents = quantity * unit_price_cents - discount_cents
    )
);

CREATE INDEX sales_by_date ON fact_sales (date_key);
CREATE INDEX sales_by_product ON fact_sales (product_id);
CREATE INDEX sales_by_store ON fact_sales (store_id);
