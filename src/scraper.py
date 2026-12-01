"""Scrape Indie Hackers' rendered Products directory with Playwright."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://www.indiehackers.com/products"
PROFILE_DIR = ROOT / "data" / "chrome_profile"
RAW_PATH = ROOT / "data" / "raw_products.json"
MIN_RECORDS = 200
LOG = logging.getLogger("indie_hackers.scraper")


async def collect_products(headed: bool = False, minimum: int = MIN_RECORDS) -> list[dict]:
    """Open a real Chromium session and collect visible product cards.

    The persistent profile allows a user to sign in once in headed mode. The
    scheduled Airflow run reuses that local session without storing credentials.
    """
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            channel="chrome",
            chromium_sandbox=True,
            headless=not headed,
            viewport={"width": 1440, "height": 1000},
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=90_000)
        await page.wait_for_timeout(2500)

        if headed:
            print(
                "Browser opened. Complete any security check in Chrome; "
                "scraping will continue when the Products directory is available."
            )
            # Keep the manually verified page and its clearance cookies in this
            # context. Do not reload: that can make the security challenge reappear.
            await page.wait_for_function(
                """() => {
                    const text = `${document.title} ${document.body?.innerText || ''}`;
                    const challenge = /just a moment|one moment|checking your browser|verify you are human|выполнение проверки|проверка безопасности/i.test(text);
                    const products = [...document.querySelectorAll('a[href*="/product/"]')]
                        .filter(a => !/[?&]post=/.test(a.href));
                    return !challenge && products.length > 0;
                }""",
                timeout=300_000,
            )

        products: dict[str, dict] = {}

        async def collect_current_page() -> None:
            # Indie Hackers may render product links as absolute URLs or as
            # root-relative paths, so match the product path anywhere in href.
            cards = await page.locator('a[href*="/product/"]').evaluate_all(
                """anchors => anchors.map(a => {
                    let card = a;
                    for (let i = 0; i < 5 && card.parentElement; i++) {
                      if ((card.innerText || '').length < 80) card = card.parentElement;
                    }
                    return {
                      href: a.getAttribute('href'),
                      anchor_text: (a.innerText || a.textContent || '').trim(),
                      card_text: (card.innerText || card.textContent || '').trim()
                    };
                }).filter(card => !/[?&]post=/.test(card.href || ''))"""
            )
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for card in cards:
                href = card.get("href") or ""
                url = urljoin(SOURCE_URL, href)
                text = re.sub(r"\s+", " ", card.get("card_text", "")).strip()
                anchor = re.sub(r"\s+", " ", card.get("anchor_text", "")).strip()
                title = anchor or text
                if not title or not href:
                    continue
                products[url] = {
                    "product_name": title,
                    "description": text,
                    "product_url": url,
                    "source_url": SOURCE_URL,
                    "scraped_at": now,
                }

        # The Products Database uses numbered pages, not infinite scroll.
        page_number = 1
        for _ in range(100):
            await collect_current_page()
            LOG.info("Scraped page %d; %d unique products so far", page_number, len(products))
            if len(products) >= minimum:
                break

            next_number = page_number + 1
            next_link = page.get_by_text(str(next_number), exact=True).last
            if await next_link.count():
                await next_link.click()
            else:
                next_arrow = page.locator(
                    'a[aria-label*="next" i], button[aria-label*="next" i]'
                ).last
                if not await next_arrow.count():
                    LOG.warning("No pagination control found after page %d", page_number)
                    break
                await next_arrow.click()
            await page.wait_for_timeout(1200)
            page_number += 1

        visible_gate = await page.get_by_text(
            re.compile("access the entire directory", re.I)
        ).count()
        debug_url = page.url
        debug_title = await page.title()
        debug_text = re.sub(r"\s+", " ", await page.locator("body").inner_text())[:600]
        debug_links = await page.locator("a").evaluate_all(
            "anchors => anchors.map(a => a.href).filter(Boolean).slice(0, 12)"
        )
        await context.close()

    LOG.info("Collected %d unique product cards", len(products))
    if len(products) < minimum:
        LOG.error("Page diagnostics: url=%s title=%r", debug_url, debug_title)
        LOG.error("Visible page text (first 600 chars): %s", debug_text)
        LOG.error("First links on page: %s", debug_links)
        reason = (
            " Indie Hackers is showing its sign-in/account gate; sign in using the "
            "headed setup first."
            if visible_gate
            else " The page stopped loading more product cards."
        )
        raise RuntimeError(
            f"Only {len(products)} unique products were collected; at least {minimum} "
            f"are required after cleaning.{reason} No synthetic records were added."
        )
    return list(products.values())


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headed", action="store_true", help="Open a visible browser for sign-in")
    parser.add_argument("--minimum", type=int, default=MIN_RECORDS)
    args = parser.parse_args()
    rows = await collect_products(headed=args.headed, minimum=args.minimum)
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAW_PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    LOG.info("Wrote %d raw records to %s", len(rows), RAW_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(main())
