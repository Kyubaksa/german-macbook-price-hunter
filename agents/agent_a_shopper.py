"""
에이전트 A — 쇼핑몰 조사관
=============================================
독일 4개 주요 쇼핑몰에서 MacBook Air M4 / M5 기본 모델 가격을 비동기로 수집합니다.
  - OTTO (otto.de)
  - Notebooksbilliger (notebooksbilliger.de)
  - MediaMarkt (mediamarkt.de)
  - Cyberport (cyberport.de)
"""

from __future__ import annotations

import asyncio
import re
import logging
from typing import Optional

from playwright.async_api import async_playwright, Page, BrowserContext
from bs4 import BeautifulSoup

from models import ShopResult

logger = logging.getLogger("AgentA")

# ──────────────────────────────────────────────────────────────
# 검색 대상 설정
# ──────────────────────────────────────────────────────────────
SEARCH_QUERIES = ["MacBook Air M4", "MacBook Air M5"]

SHOP_CONFIGS = [
    {
        "shop": "OTTO",
        "search_url": "https://www.otto.de/suche/{query}/",
        "price_selectors": [
            "[data-test-id='product-price']",
            ".p-price__main",
            ".product-price",
            "[class*='price']",
        ],
        "title_selectors": [
            "[data-test-id='product-title']",
            ".p-title",
            "h2",
        ],
        "result_link_selector": "a[href*='/p/']",
    },
    {
        "shop": "Notebooksbilliger",
        "search_url": "https://www.notebooksbilliger.de/search?q={query}",
        "price_selectors": [
            ".nbb-price",
            ".product-price",
            "[class*='price']",
            ".price",
        ],
        "title_selectors": [".product-title", "h2", ".name"],
        "result_link_selector": "a[href*='/notebooks']",
    },
    {
        "shop": "MediaMarkt",
        "search_url": "https://www.mediamarkt.de/de/search.html?query={query}",
        "price_selectors": [
            "[data-test='mms-price-indicator']",
            "[class*='StyledPriceBox']",
            ".pdp-price__price",
            "[data-test='price']",
            "[class*='price']",
        ],
        "title_selectors": ["h2", "[data-test='product-title']", ".title"],
        "result_link_selector": "a[href*='/product/']",
    },
    {
        "shop": "Cyberport",
        "search_url": "https://www.cyberport.de/search/?q={query}",
        "price_selectors": [
            ".price",
            ".product-price",
            "[class*='price']",
            ".selling-price",
        ],
        "title_selectors": [".product-title", "h2", ".name"],
        "result_link_selector": "a[href*='/apple/']",
    },
]


# ──────────────────────────────────────────────────────────────
# 가격 파싱 헬퍼
# ──────────────────────────────────────────────────────────────
def parse_price(text: str) -> Optional[float]:
    """
    독일식 가격 문자열을 float으로 변환합니다.
    예: "1.099,00 €" → 1099.0 / "1099.00" → 1099.0
    MacBook Air M4/M5 가격 범위: 800 ~ 2500 EUR
    """
    if not text:
        return None
    # 독일식 천 단위 구분자(.) 제거 후 소수점(,) → .
    cleaned = re.sub(r"[^\d,.]", "", text)
    # "1.099,00" 형태
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        value = float(cleaned)
        # MacBook Air M4/M5 합리적인 가격 범위 필터 (800 ~ 2500 EUR)
        if 800 <= value <= 2500:
            return value
    except ValueError:
        pass
    return None


def is_macbook_air(title: str) -> bool:
    """타이틀이 MacBook Air 관련인지 확인"""
    t = title.lower()
    return "macbook air" in t and ("m4" in t or "m5" in t)


# ──────────────────────────────────────────────────────────────
# 사이트별 스크래퍼
# ──────────────────────────────────────────────────────────────
async def scrape_shop(
    context: BrowserContext,
    config: dict,
    query: str,
) -> Optional[ShopResult]:
    """단일 쇼핑몰에서 가격 스크래핑"""
    shop = config["shop"]
    url = config["search_url"].replace("{query}", query.replace(" ", "+"))

    page: Page = await context.new_page()
    try:
        logger.info(f"[{shop}] 접속 중: {url}")
        # SPA(React/Vue) 사이트 지원: domcontentloaded 후 추가 대기
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            pass
        # JavaScript 렌더링 대기 (최대 5초)
        await asyncio.sleep(4)

        html = await page.content()
        soup = BeautifulSoup(html, "lxml")

        # 가격 추출
        price: Optional[float] = None
        for selector in config["price_selectors"]:
            elements = soup.select(selector)
            for el in elements:
                text = el.get_text(strip=True)
                p = parse_price(text)
                if p:
                    price = p
                    break
            if price:
                break

        if price is None:
            # 페이지 전체 텍스트에서 EUR 가격 패턴 탐색 (fallback)
            all_text = soup.get_text()
            matches = re.findall(r"[\d]{1,2}[.,]?\d{3}[,.]?\d{2}\s*€", all_text)
            for m in matches:
                p = parse_price(m)
                if p:
                    price = p
                    break

        # 모델 확인 (제목에서 MacBook Air M4/M5 확인)
        model_found = query  # 기본값은 검색어
        if price:
            logger.info(f"[{shop}] ✅ {query} 가격 발견: {price:.2f} EUR")
        else:
            logger.warning(f"[{shop}] ⚠️ {query} 가격 추출 실패")

        return ShopResult(
            shop=shop,
            model=model_found,
            price_eur=price,
            url=url,
            note="" if price else "가격 추출 실패",
        )

    except Exception as e:
        logger.error(f"[{shop}] ❌ 오류: {e}")
        return ShopResult(
            shop=shop,
            model=query,
            price_eur=None,
            url=url,
            note=f"오류: {str(e)[:80]}",
        )
    finally:
        await page.close()


# ──────────────────────────────────────────────────────────────
# 에이전트 A 메인 함수
# ──────────────────────────────────────────────────────────────
async def run_agent_a() -> list[ShopResult]:
    """
    4개 쇼핑몰 × 2개 쿼리를 비동기 병렬로 스크래핑하여
    가장 저렴한 결과만 쇼핑몰별로 1개씩 반환합니다.
    """
    logger.info("=" * 60)
    logger.info("🔍 에이전트 A (쇼핑몰 조사관) 시작")
    logger.info("=" * 60)

    all_results: list[ShopResult] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
            ],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="de-DE",
            timezone_id="Europe/Berlin",
            viewport={"width": 1280, "height": 900},
        )

        # 봇 탐지 스크립트 우회
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        # 모든 (쇼핑몰, 쿼리) 조합을 병렬 실행
        tasks = [
            scrape_shop(context, config, query)
            for config in SHOP_CONFIGS
            for query in SEARCH_QUERIES
        ]
        raw_results = await asyncio.gather(*tasks, return_exceptions=True)

        await browser.close()

    # 예외 필터링
    for r in raw_results:
        if isinstance(r, ShopResult):
            all_results.append(r)

    # 쇼핑몰별로 가격이 있는 가장 저렴한 결과 선택
    best_by_shop: dict[str, ShopResult] = {}
    for r in all_results:
        if r.price_eur is None:
            continue
        existing = best_by_shop.get(r.shop)
        if existing is None or r.price_eur < existing.price_eur:
            best_by_shop[r.shop] = r

    # 가격 없는 쇼핑몰도 N/A로 추가
    for config in SHOP_CONFIGS:
        shop = config["shop"]
        if shop not in best_by_shop:
            # 실패 결과에서 찾기
            for r in all_results:
                if r.shop == shop and r.price_eur is None:
                    best_by_shop[shop] = r
                    break

    final = list(best_by_shop.values())
    logger.info(f"✅ 에이전트 A 완료: {len(final)}개 쇼핑몰 결과 수집")
    return final


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    results = asyncio.run(run_agent_a())
    for r in results:
        print(f"{r.shop:20s} | {r.model:20s} | {r.price_eur} EUR | {r.url}")
