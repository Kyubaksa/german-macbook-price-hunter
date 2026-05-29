"""
에이전트 B — Mydealz 스나이퍼
=============================================
독일 커뮤니티 mydealz.de에서 MacBook Air M4 / M5 핫딜을 탐지합니다.
  - 최신 핫딜 목록 수집
  - 최종 실구매가, 쿠폰 코드, 딜 온도(°) 추출
"""

from __future__ import annotations

import asyncio
import re
import logging
from typing import Optional

from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup, Tag

from models import DealResult

logger = logging.getLogger("AgentB")

# ──────────────────────────────────────────────────────────────
# Mydealz 검색 설정
# ──────────────────────────────────────────────────────────────
MYDEALZ_SEARCH_URLS = [
    "https://www.mydealz.de/search?q=MacBook+Air+M4",
    "https://www.mydealz.de/search?q=MacBook+Air+M5",
]

MAX_DEALS = 10  # 각 검색어별 최대 딜 수집 개수


# ──────────────────────────────────────────────────────────────
# 헬퍼 함수
# ──────────────────────────────────────────────────────────────
def parse_price(text: str) -> Optional[float]:
    """가격 문자열 파싱"""
    if not text:
        return None
    cleaned = re.sub(r"[^\d,.]", "", text.strip())
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        val = float(cleaned)
        if 400 <= val <= 4000:
            return val
    except ValueError:
        pass
    return None


def parse_temperature(text: str) -> Optional[float]:
    """온도 문자열 파싱 (예: '432°' → 432.0)"""
    if not text:
        return None
    m = re.search(r"([\d,.-]+)°?", text.replace(",", "."))
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    return None


def extract_coupon_codes(text: str) -> Optional[str]:
    """텍스트에서 쿠폰 코드 패턴 추출"""
    patterns = [
        r"(?:Code|Coupon|Gutschein|Rabattcode)[:\s]*([A-Z0-9]{4,20})",
        r"(?:mit\s+Code)[:\s]*([A-Z0-9]{4,20})",
        r"\b([A-Z]{2,6}\d{2,8})\b",
        r"\"([A-Z0-9\-]{5,20})\"",
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            code = m.group(1).strip()
            # 일반 단어 제외
            if code.lower() not in {"macbook", "apple", "mydealz", "amazon", "otto"}:
                return code
    return None


# ──────────────────────────────────────────────────────────────
# 딜 카드 파서
# ──────────────────────────────────────────────────────────────
def parse_deal_card(card: Tag) -> Optional[DealResult]:
    """단일 딜 카드 HTML을 파싱하여 DealResult 반환"""
    try:
        # 제목
        title_el = card.select_one("a.thread-title, .thread-title, h2 a, .cept-tt")
        title = title_el.get_text(strip=True) if title_el else ""

        # MacBook Air M4/M5 관련성 확인
        title_lower = title.lower()
        if "macbook air" not in title_lower:
            return None
        if "m4" not in title_lower and "m5" not in title_lower:
            return None

        # URL
        url = ""
        if title_el and title_el.name == "a":
            url = title_el.get("href", "")
        if not url.startswith("http"):
            url = "https://www.mydealz.de" + url

        # 가격
        price: Optional[float] = None
        price_el = card.select_one(
            ".thread-price, .threadListCard-price, [class*='price'], .price"
        )
        if price_el:
            price = parse_price(price_el.get_text(strip=True))

        if price is None:
            # 텍스트 전체에서 가격 패턴 탐색
            full_text = card.get_text()
            matches = re.findall(r"(\d{1,2}[.,]?\d{3}[,.]?\d{2})\s*€", full_text)
            for m in matches:
                p = parse_price(m)
                if p:
                    price = p
                    break

        # 온도
        temp: Optional[float] = None
        temp_el = card.select_one(
            ".vote-temp, [class*='temp'], .cept-vote-temp, [class*='degree']"
        )
        if temp_el:
            temp = parse_temperature(temp_el.get_text(strip=True))

        # 쿠폰 코드
        full_text = card.get_text()
        coupon = extract_coupon_codes(full_text)

        return DealResult(
            title=title,
            price_eur=price,
            coupon_code=coupon,
            temperature=temp,
            url=url,
        )

    except Exception as e:
        logger.debug(f"카드 파싱 오류: {e}")
        return None


# ──────────────────────────────────────────────────────────────
# 에이전트 B 메인 함수
# ──────────────────────────────────────────────────────────────
async def scrape_mydealz(page: Page, url: str) -> list[DealResult]:
    """단일 Mydealz 검색 결과 페이지 스크래핑"""
    results: list[DealResult] = []
    logger.info(f"[Mydealz] 접속: {url}")

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(2)

        # 쿠키 배너 닫기 시도
        try:
            await page.click("button[id*='accept'], button[class*='consent']", timeout=3000)
        except Exception:
            pass

        html = await page.content()
        soup = BeautifulSoup(html, "lxml")

        # 딜 카드 선택자 (여러 버전 대응)
        card_selectors = [
            "article.thread",
            ".thread-item",
            "[class*='threadListCard']",
            ".listItem",
            "article",
        ]

        cards = []
        for sel in card_selectors:
            cards = soup.select(sel)
            if len(cards) > 2:
                break

        logger.info(f"[Mydealz] {len(cards)}개 카드 발견")

        count = 0
        for card in cards:
            if count >= MAX_DEALS:
                break
            deal = parse_deal_card(card)
            if deal:
                results.append(deal)
                count += 1
                logger.info(
                    f"[Mydealz] ✅ '{deal.title[:50]}...' | "
                    f"가격: {deal.price_eur} EUR | "
                    f"온도: {deal.temperature}° | "
                    f"쿠폰: {deal.coupon_code}"
                )

    except Exception as e:
        logger.error(f"[Mydealz] ❌ 스크래핑 오류: {e}")

    return results


async def run_agent_b() -> list[DealResult]:
    """Mydealz에서 MacBook Air M4/M5 핫딜 수집"""
    logger.info("=" * 60)
    logger.info("🎯 에이전트 B (Mydealz 스나이퍼) 시작")
    logger.info("=" * 60)

    all_deals: list[DealResult] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="de-DE",
            timezone_id="Europe/Berlin",
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        page = await context.new_page()

        for url in MYDEALZ_SEARCH_URLS:
            deals = await scrape_mydealz(page, url)
            all_deals.extend(deals)

        await browser.close()

    # 중복 제거 (URL 또는 제목이 같은 경우)
    seen_keys: set[str] = set()
    unique_deals = []
    for deal in all_deals:
        # URL과 제목 앞 40자를 키로 사용
        key = deal.url if deal.url else deal.title[:40]
        if key not in seen_keys:
            seen_keys.add(key)
            # 제목 키도 추가 (같은 딜이 M4/M5 검색 양쪽에서 나오는 경우 방지)
            seen_keys.add(deal.title[:40])
            unique_deals.append(deal)

    # 온도순 정렬 (높을수록 핫한 딜)
    unique_deals.sort(key=lambda d: d.temperature or 0, reverse=True)

    logger.info(f"✅ 에이전트 B 완료: {len(unique_deals)}개 핫딜 수집")
    return unique_deals


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    deals = asyncio.run(run_agent_b())
    for d in deals:
        print(
            f"[{d.temperature}°] {d.title[:60]} | "
            f"{d.price_eur} EUR | 쿠폰: {d.coupon_code}"
        )
