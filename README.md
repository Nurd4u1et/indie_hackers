# Indie Hackers Products: web scraping pipeline

This project collects product listings from the JavaScript-rendered [Indie Hackers Products directory](https://www.indiehackers.com/products), normalizes the records, and loads them into SQLite. It uses Playwright browser automation rather than an API request. Airflow runs the three stages once per day.

## Team

- Assylbekob Yerbol
- Baigabyl Nurdaulet
- Kulmakhanbet Nurbakyt
- Nakypbek Nurassyl

## Data and schema

The SQLite table is `products` and uses the canonical product URL as its primary key. It stores the product name, card text/description, source page, and UTC scrape timestamp. The schema is in `schema.sql` and is also created by `src/loader.py`.

The scraper follows the directory's numbered pagination, deduplicates by product URL, and stops after collecting at least 200 unique products. The cleaner trims and normalizes whitespace, removes blank titles/URLs, deduplicates URLs, and keeps missing descriptions as SQL `NULL`. The scraper and cleaner both enforce the assignment's minimum of 200 records; they stop with an explicit error rather than adding made-up rows.

## Site access note

During project preparation, the public page displayed only a small subset of the directory and a prompt to create an account to access the entire directory. A signed-in Indie Hackers session may therefore be needed to reach 200 products. The scraper uses a local Google Chrome profile in `data/chrome_profile/`; it does not store a password in code. Do not submit or share that profile folder.

The assignment requires a successful end-to-end Airflow run and its logs. Those are runtime artifacts and must be generated on a machine with site access; this repository does not include fabricated product records or fabricated success logs.

## Setup

Use Python 3.11 in a virtual environment. Install Airflow with its matching official constraints file, then install this project's Playwright dependency. For the current Airflow 3.4.0 release:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
AIRFLOW_VERSION=3.4.0
PYTHON_VERSION="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
CONSTRAINT_URL="https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"
python -m pip install "apache-airflow==${AIRFLOW_VERSION}" --constraint "${CONSTRAINT_URL}"
python -m pip install -r requirements.txt
```

Airflow recommends installing with the release and Python-specific constraints file. Install the standard Google Chrome app separately if it is not already available. SQLite is included with Python; no separate database server is required.

## Sign in once, then run a scrape

From the project root:

```bash
python src/prepare_session.py
```

Quit all Google Chrome windows with Command-Q before running the session setup. A separate standard Chrome profile opens for this project. Sign in to Indie Hackers if asked and confirm that the Products directory is accessible. Close this Chrome window completely before pressing Enter in Terminal so Playwright can reopen the same project profile. This does not use your everyday Chrome profile. The profile is kept under `data/chrome_profile/` and excluded from version control.

Run the scraper and pipeline stages:

```bash
python src/scraper.py
python src/cleaner.py
python src/loader.py
```

Expected outputs after a successful run:

- `data/raw_products.json` - browser-collected records
- `data/cleaned_products.json` - normalized, deduplicated records
- `data/indie_hackers.db` - SQLite database with at least 200 rows

Inspect the table:

```bash
sqlite3 data/indie_hackers.db "SELECT COUNT(*) FROM products;"
sqlite3 data/indie_hackers.db "SELECT product_name, product_url FROM products LIMIT 10;"
```

## Run with Airflow

Airflow's local metadata database and logs should live in the project folder. In the same activated virtual environment, from the project root:

```bash
export AIRFLOW_HOME="$PWD/airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
airflow standalone
```

Open the local Airflow URL printed in the terminal, enable `indie_hackers_products_daily`, and trigger it once for the required successful run. The scheduled interval is `0 6 * * *` in Asia/Almaty (once every 24 hours). The DAG runs `scrape_products -> clean_products -> load_sqlite`, allows two retries with a five-minute delay, and logs each step. The scraper opens a visible Chrome window and reuses the saved profile. If Indie Hackers presents a security check, complete it in that window; the scraper waits up to five minutes for the product directory to become available before continuing.

If the DAG reports fewer than 200 records, open the site again with `python src/prepare_session.py`, complete any sign-in or access prompt, and rerun the DAG. Keep the actual successful DAG run and task logs available for the defense.

## Expected result and limitations

After a successful run, the SQLite table contains at least 200 unique, cleaned product records. The site controls how much data is visible to a signed-in visitor and may change its layout; if its page structure changes, the selectors in `src/scraper.py` may need adjustment. This scraper only collects records exposed in the rendered directory and does not bypass access controls.

## Pipeline overview

```text
Indie Hackers rendered page
            |
            v
   Playwright scraper -> raw_products.json
            |
            v
      cleaner.py -> cleaned_products.json
            |
            v
       loader.py -> indie_hackers.db (products)
```
