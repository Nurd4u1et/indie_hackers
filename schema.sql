CREATE TABLE IF NOT EXISTS products (
    product_url TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    description TEXT,
    source_url TEXT NOT NULL,
    scraped_at TEXT NOT NULL
);
