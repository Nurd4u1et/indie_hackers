"""Create the SQLite schema and load the cleaned dataset."""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_PATH = ROOT / "data" / "cleaned_products.json"
DB_PATH = ROOT / "data" / "indie_hackers.db"
MIN_RECORDS = 200
LOG = logging.getLogger("indie_hackers.loader")

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    product_url TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    description TEXT,
    source_url TEXT NOT NULL,
    scraped_at TEXT NOT NULL
);
"""


def load() -> int:
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(f"Cleaned data not found: {CLEAN_PATH}. Run cleaner.py first.")
    rows = json.loads(CLEAN_PATH.read_text(encoding="utf-8"))
    if len(rows) < MIN_RECORDS:
        raise ValueError(f"Refusing to load {len(rows)} rows; at least {MIN_RECORDS} are required.")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(SCHEMA)
        connection.execute("DELETE FROM products")
        connection.executemany(
            """INSERT INTO products
               (product_url, product_name, description, source_url, scraped_at)
               VALUES (:product_url, :product_name, :description, :source_url, :scraped_at)""",
            rows,
        )
        count = connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    LOG.info("Loaded %d records into %s", count, DB_PATH)
    return count


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load()


if __name__ == "__main__":
    main()
