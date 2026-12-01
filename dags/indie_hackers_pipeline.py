"""Daily scrape -> clean -> SQLite pipeline."""

from __future__ import annotations

import logging
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGGER = logging.getLogger("airflow.task")


def run_step(script: str, *arguments: str) -> None:
    path = PROJECT_ROOT / "src" / script
    LOGGER.info("Starting pipeline step: %s", path.name)
    result = subprocess.run(
        [sys.executable, str(path), *arguments],
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.stdout:
        LOGGER.info("%s", result.stdout.rstrip())
    if result.stderr:
        LOGGER.info("%s", result.stderr.rstrip())
    if result.returncode:
        raise RuntimeError(f"{script} failed with exit code {result.returncode}")
    LOGGER.info("Completed pipeline step: %s", path.name)


default_args = {
    "owner": "student-team",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="indie_hackers_products_daily",
    description="Scrape rendered Indie Hackers product listings into SQLite",
    default_args=default_args,
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Almaty"),
    schedule="0 6 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["web-scraping", "playwright", "sqlite"],
) as dag:
    scrape = PythonOperator(
        task_id="scrape_products",
        python_callable=run_step,
        op_args=["scraper.py", "--headed"],
    )
    clean = PythonOperator(task_id="clean_products", python_callable=run_step, op_args=["cleaner.py"])
    load = PythonOperator(task_id="load_sqlite", python_callable=run_step, op_args=["loader.py"])
    scrape >> clean >> load
