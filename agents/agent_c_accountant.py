"""
에이전트 C — 회계사
=============================================
에이전트 A·B의 데이터를 입력받아 맞춤형 최종 체감가를 계산하고
Rich 라이브러리로 예쁜 비교 테이블을 출력합니다.

계산 규칙:
  - OTTO: min(기본가 - 15€, 기본가 × 0.98) 중 더 저렴한 하나
  - 기타:  기본가 × 0.98 (Shoop 캐시백 2%)
  - Mydealz: 유저 실구매가 그대로 사용
"""

from __future__ import annotations

import logging
import sys
import os
os.environ.setdefault("PYTHONUTF8", "1")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich import box
from rich.panel import Panel

from models import ShopResult, DealResult, FinalResult

logger = logging.getLogger("AgentC")
console = Console(highlight=True, force_terminal=True)

# ──────────────────────────────────────────────────────────────
# 계산 규칙
# ──────────────────────────────────────────────────────────────
OTTO_COUPON_DISCOUNT = 15.0       # OTTO 쿠폰 15유로 할인
SHOOP_CASHBACK_RATE = 0.02        # Shoop 캐시백 2%


def calc_otto_final(base_price: float) -> tuple[float, str]:
    """
    OTTO 전용 계산 규칙
    Returns: (최종 체감가, 적용된 혜택 설명)
    """
    coupon_price = base_price - OTTO_COUPON_DISCOUNT
    cashback_price = base_price * (1 - SHOOP_CASHBACK_RATE)

    if coupon_price <= cashback_price:
        benefit = f"15€ 쿠폰 할인 (−€{OTTO_COUPON_DISCOUNT:.0f})"
        return coupon_price, benefit
    else:
        saving = base_price * SHOOP_CASHBACK_RATE
        benefit = f"Shoop 캐시백 2% (−€{saving:.2f})"
        return cashback_price, benefit


def calc_standard_final(base_price: float) -> tuple[float, str]:
    """
    일반 쇼핑몰 계산 규칙: 기본가 × 0.98 (Shoop 캐시백 2%)
    Returns: (최종 체감가, 적용된 혜택 설명)
    """
    saving = base_price * SHOOP_CASHBACK_RATE
    final = base_price * (1 - SHOOP_CASHBACK_RATE)
    benefit = f"Shoop 캐시백 2% (−€{saving:.2f})"
    return final, benefit


# ──────────────────────────────────────────────────────────────
# 에이전트 C 메인 함수
# ──────────────────────────────────────────────────────────────
def run_agent_c(
    shop_results: list[ShopResult],
    mydealz_results: list[DealResult],
) -> list[FinalResult]:
    """
    에이전트 A·B 결과를 기반으로 최종 체감가를 계산하고 정렬된 리스트 반환
    """
    logger.info("=" * 60)
    logger.info("[Agent C] (Accountant) START")
    logger.info("=" * 60)

    final_results: list[FinalResult] = []

    # ── 쇼핑몰 결과 처리 (Agent A) ────────────────────────────
    for r in shop_results:
        if r.price_eur is None:
            # 가격 미확인 항목도 포함 (N/A 표시)
            final_results.append(
                FinalResult(
                    source=r.shop,
                    model=r.model,
                    base_price=None,
                    benefit="N/A",
                    final_price=None,
                    note=r.note or "가격 정보 없음",
                    url=r.url,
                )
            )
            continue

        if r.shop.upper() == "OTTO":
            final_price, benefit = calc_otto_final(r.price_eur)
        else:
            final_price, benefit = calc_standard_final(r.price_eur)

        final_results.append(
            FinalResult(
                source=r.shop,
                model=r.model,
                base_price=r.price_eur,
                benefit=benefit,
                final_price=round(final_price, 2),
                note=r.note,
                url=r.url,
            )
        )
        logger.info(
            f"[{r.shop}] 기본가 €{r.price_eur:.2f} → 체감가 €{final_price:.2f} ({benefit})"
        )

    # ── Mydealz 딜 처리 (Agent B) ────────────────────────────
    for deal in mydealz_results:
        temp_str = f"🔥 {deal.temperature:.0f}°" if deal.temperature else ""
        coupon_str = f"쿠폰: {deal.coupon_code}" if deal.coupon_code else ""
        note_parts = [s for s in [temp_str, coupon_str] if s]

        final_results.append(
            FinalResult(
                source="Mydealz",
                model=deal.title[:50] + ("..." if len(deal.title) > 50 else ""),
                base_price=deal.price_eur,
                benefit=deal.coupon_code or "커뮤니티 핫딜",
                final_price=deal.price_eur,  # Mydealz는 이미 최종가
                note=" | ".join(note_parts),
                url=deal.url,
            )
        )
        if deal.price_eur:
            logger.info(
                f"[Mydealz] '{deal.title[:40]}' → €{deal.price_eur:.2f} | "
                f"온도: {deal.temperature}° | 쿠폰: {deal.coupon_code}"
            )

    # ── 최종가 기준 정렬 (None은 맨 뒤) ─────────────────────
    final_results.sort(key=lambda x: x.final_price if x.final_price else float("inf"))

    logger.info(f"✅ 에이전트 C 완료: {len(final_results)}개 항목 계산")
    return final_results


# ──────────────────────────────────────────────────────────────
# Rich 테이블 출력
# ──────────────────────────────────────────────────────────────
def render_report(final_results: list[FinalResult]) -> None:
    """Rich 테이블로 최종 보고서 출력"""

    console.print()
    console.print(
        Panel.fit(
            "[bold yellow]*** MacBook Air M4/M5 -- Beste Preise in Deutschland ***[/bold yellow]\n"
            "[dim]에이전트 A (쇼핑몰 조사관) + B (Mydealz 스나이퍼) + C (회계사) 종합[/dim]",
            border_style="bright_blue",
        )
    )

    table = Table(
        box=box.DOUBLE_EDGE,
        show_header=True,
        header_style="bold bright_cyan",
        border_style="bright_blue",
        title="[bold]Endpreisvergleich -- Finale Bewertung[/bold]",
        title_style="bold yellow",
        padding=(0, 1),
    )

    table.add_column("Rang", style="bold yellow", justify="center", width=5)
    table.add_column("출처 / 쇼핑몰", style="bold white", min_width=16)
    table.add_column("모델", style="cyan", min_width=18)
    table.add_column("현재 기본가", justify="right", min_width=12)
    table.add_column("적용 혜택 / 쿠폰", style="green", min_width=28)
    table.add_column("[BEST] 최종 체감가", justify="right", style="bold yellow", min_width=14)
    table.add_column("특이사항", style="dim", min_width=16)

    rank = 1
    for r in final_results:
        # 최저가 1위는 특별 표시
        rank_str = f"[1] {rank}" if rank == 1 else str(rank)

        base_str = f"€ {r.base_price:,.2f}" if r.base_price else "N/A"
        final_str = f"€ {r.final_price:,.2f}" if r.final_price else "N/A"

        # 최저가 행 하이라이트
        if rank == 1 and r.final_price:
            final_text = Text(f"EUR {r.final_price:,.2f}  << BEST!", style="bold bright_green")
            row_style = "on dark_green"
        elif r.final_price is None:
            final_text = Text("N/A", style="dim red")
            row_style = ""
        else:
            final_text = Text(f"EUR {r.final_price:,.2f}", style="bold yellow")
            row_style = ""

        table.add_row(
            rank_str,
            r.source,
            r.model,
            base_str,
            r.benefit,
            final_text,
            r.note,
            style=row_style,
        )
        rank += 1

    console.print(table)

    # 요약 박스
    if final_results and final_results[0].final_price:
        best = final_results[0]
        console.print()
        console.print(
            Panel(
                f"[bold bright_green]>>> BEST DEAL: EUR {best.final_price:,.2f}[/bold bright_green]\n"
                f"[white]Quelle: {best.source}[/white]\n"
                f"[dim]{best.url}[/dim]",
                title="[bold]Saisonnier Pick -- Bestes Angebot fuer den Chef[/bold]",
                border_style="bright_green",
                padding=(1, 2),
            )
        )

    console.print()


if __name__ == "__main__":
    # 테스트용 더미 데이터
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    dummy_shops = [
        ShopResult("OTTO", "MacBook Air M4", 1149.0, "https://otto.de", ""),
        ShopResult("Notebooksbilliger", "MacBook Air M4", 1099.0, "https://nbb.de", ""),
        ShopResult("MediaMarkt", "MacBook Air M4", 1119.0, "https://mm.de", ""),
        ShopResult("Cyberport", "MacBook Air M4", 1089.0, "https://cyberport.de", ""),
    ]
    dummy_deals = [
        DealResult("MacBook Air M4 8/256 – 1049€ mit Code APPLE10", 1049.0, "APPLE10", 387.0, "https://mydealz.de/deals/123"),
    ]
    results = run_agent_c(dummy_shops, dummy_deals)
    render_report(results)
