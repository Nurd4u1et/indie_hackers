"""Normalize scraped product records and enforce the assignment threshold."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw_products.json"
CLEAN_PATH = ROOT / "data" / "cleaned_products.json"
MIN_RECORDS = 200
LOG = logging.getLogger("indie_hackers.cleaner")


def normalize(value: object) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def clean_records(rows: list[dict]) -> list[dict]:
    cleaned: dict[str, dict] = {}
    for row in rows:
        title = normalize(row.get("product_name"))
        url = normalize(row.get("product_url"))
        if not title or not url:
            continue
        description = normalize(row.get("description"))
        cleaned[url] = {
            "product_name": title,
            "description": description,
            "product_url": url.rstrip("/"),
            "source_url": normalize(row.get("source_url")),
            "scraped_at": normalize(row.get("scraped_at")),
        }
    return list(cleaned.values())


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not RAW_PATH.exists():
        raise FileNotFoundError(f"Raw data not found: {RAW_PATH}. Run scraper.py first.")
    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    data = clean_records(raw)
    LOG.info("Cleaning: input=%d, output=%d, removed=%d", len(raw), len(data), len(raw) - len(data))
    if len(data) < MIN_RECORDS:
        raise ValueError(f"Only {len(data)} records remain after cleaning; {MIN_RECORDS} are required.")
    CLEAN_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    LOG.info("Wrote cleaned dataset to %s", CLEAN_PATH)


if __name__ == "__main__":
    main()
