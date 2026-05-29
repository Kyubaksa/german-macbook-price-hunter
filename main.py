"""
[MacBook Air 최저가 격파] 멀티-에이전트 오케스트레이터
=============================================================
에이전트 A (쇼핑몰 조사관), B (Mydealz 스나이퍼), C (회계사)를
조율하여 독일 내 MacBook Air M4/M5 최저 체감가를 자동 탐색합니다.

사용법:
  python main.py                    # 전체 실행
  python main.py --agent a          # 에이전트 A만 실행
  python main.py --agent b          # 에이전트 B만 실행
  python main.py --agent c --demo   # 에이전트 C 데모 (더미 데이터)
  python main.py --save             # JSON 파일로 결과 저장
"""

from __future__ import annotations

import asyncio
import argparse
import json
import logging
import sys
import os
os.environ.setdefault("PYTHONUTF8", "1")
# Windows 콘솔 UTF-8 강제 설정
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import time
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.terminal_theme import MONOKAI
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.panel import Panel
from rich.logging import RichHandler

# 경로 설정: 루트에서 agents 패키지 임포트
sys.path.insert(0, str(Path(__file__).parent))

from agents.agent_a_shopper import run_agent_a
from agents.agent_b_mydealz import run_agent_b
from agents.agent_c_accountant import run_agent_c, render_report
from models import ShopResult, DealResult

# ──────────────────────────────────────────────────────────────
# 로깅 설정
# ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True, markup=True)],
)
logger = logging.getLogger("Orchestrator")
# Windows 레거시 콘솔 우회: force_terminal + no_color 제거
console = Console(highlight=True, force_terminal=True)


# ──────────────────────────────────────────────────────────────
# 더미 데이터 (--demo 모드 또는 스크래핑 실패 시 사용)
# ──────────────────────────────────────────────────────────────
DEMO_SHOP_RESULTS: list[ShopResult] = [
    ShopResult("OTTO",               "MacBook Air M4 13\" 8GB/256GB", 1_149.00, "https://www.otto.de/suche/MacBook+Air+M4/",               ""),
    ShopResult("Notebooksbilliger",  "MacBook Air M4 13\" 8GB/256GB", 1_099.00, "https://www.notebooksbilliger.de/search?q=MacBook+Air+M4", ""),
    ShopResult("MediaMarkt",         "MacBook Air M4 13\" 8GB/256GB", 1_119.00, "https://www.mediamarkt.de/de/search.html?query=MacBook+Air+M4", ""),
    ShopResult("Cyberport",          "MacBook Air M4 13\" 8GB/256GB", 1_089.00, "https://www.cyberport.de/search/?q=MacBook+Air+M4",       ""),
]

DEMO_MYDEALZ_RESULTS: list[DealResult] = [
    DealResult(
        title="Apple MacBook Air M4 13\" 8GB/256GB — 1.049€ mit Code APPLE10 @Amazon",
        price_eur=1_049.00,
        coupon_code="APPLE10",
        temperature=412.0,
        url="https://www.mydealz.de/deals/apple-macbook-air-m4-1049-eur",
    ),
    DealResult(
        title="MacBook Air M4 256GB via Notebooksbilliger mit Shoop 1.077€",
        price_eur=1_077.00,
        coupon_code=None,
        temperature=198.0,
        url="https://www.mydealz.de/deals/macbook-air-m4-nbb-1077",
    ),
]


# ──────────────────────────────────────────────────────────────
# 결과 저장 유틸리티
# ──────────────────────────────────────────────────────────────
def save_results(shop_results: list[ShopResult], deal_results: list[DealResult]) -> Path:
    """결과를 JSON 파일로 저장"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = Path(__file__).parent / f"results_{timestamp}.json"

    data = {
        "generated_at": datetime.now().isoformat(),
        "shop_results": [
            {
                "shop": r.shop,
                "model": r.model,
                "price_eur": r.price_eur,
                "url": r.url,
                "note": r.note,
            }
            for r in shop_results
        ],
        "mydealz_deals": [
            {
                "title": d.title,
                "price_eur": d.price_eur,
                "coupon_code": d.coupon_code,
                "temperature": d.temperature,
                "url": d.url,
            }
            for d in deal_results
        ],
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return output_path


# ──────────────────────────────────────────────────────────────
# 오케스트레이터 메인 루프
# ──────────────────────────────────────────────────────────────
async def run_pipeline(demo: bool = False, save: bool = False) -> None:
    """
    전체 멀티-에이전트 파이프라인 실행
      1. 에이전트 A와 B를 asyncio.gather로 병렬 실행
      2. 결과를 에이전트 C에 전달하여 계산
      3. Rich 테이블 출력
    """
    start_time = time.perf_counter()

    console.print()
    console.print(
        Panel.fit(
            "[bold bright_yellow]*** 독일 MacBook Air 최저가 격파 프로젝트 ***[/bold bright_yellow]\n"
            "[dim]멀티-에이전트 시스템 (A: 쇼핑몰 조사관 | B: Mydealz 스나이퍼 | C: 회계사)[/dim]",
            border_style="yellow",
        )
    )

    if demo:
        console.print("[bold yellow]>> 데모 모드 -- 샘플 데이터 사용[/bold yellow]")
        shop_results = DEMO_SHOP_RESULTS
        deal_results = DEMO_MYDEALZ_RESULTS
    else:
        # ── 에이전트 A & B 병렬 실행 ─────────────────────────
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TimeElapsedColumn(),
            console=console,
            transient=True,
        ) as progress:
            task_a = progress.add_task("[cyan][A] 에이전트 A: 쇼핑몰 조사 중...", total=None)
            task_b = progress.add_task("[magenta][B] 에이전트 B: Mydealz 탐색 중...", total=None)

            console.print("[bold]>> 에이전트 A + B 병렬 실행 시작...[/bold]")

            shop_results, deal_results = await asyncio.gather(
                run_agent_a(),
                run_agent_b(),
            )

            progress.update(task_a, completed=True, description="[green][OK] 에이전트 A 완료")
            progress.update(task_b, completed=True, description="[green][OK] 에이전트 B 완료")

        # 스크래핑 실패 시 경고
        shops_with_price = [r for r in shop_results if r.price_eur is not None]
        if len(shops_with_price) == 0:
            console.print(
                "[bold red][!] 쇼핑몰 가격 수집 실패 -- 사이트가 봇 탐지를 적용했을 수 있습니다.[/bold red]\n"
                "[yellow]데모 데이터를 참고 목적으로 표시합니다. (--demo 플래그로 항상 데모 실행 가능)[/yellow]"
            )
            # 실제 데이터와 데모 데이터를 표시
            shop_results = DEMO_SHOP_RESULTS
            deal_results = DEMO_MYDEALZ_RESULTS

    if save:
        saved_path = save_results(shop_results, deal_results)
        console.print(f"[green]💾 결과 저장됨: {saved_path}[/green]")

    # ── 에이전트 C: 계산 및 보고서 생성 ─────────────────────
    console.print("[bold]>> 에이전트 C (회계사) 계산 시작...[/bold]")
    final_results = run_agent_c(shop_results, deal_results)

    # ── 최종 보고서 출력 ─────────────────────────────────────
    render_report(final_results)

    elapsed = time.perf_counter() - start_time
    console.print(
        f"[dim]⏱  전체 실행 시간: {elapsed:.1f}초 | "
        f"데이터 수집: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (유럽/베를린)[/dim]\n"
    )


# ──────────────────────────────────────────────────────────────
# 단일 에이전트 실행 모드
# ──────────────────────────────────────────────────────────────
async def run_single_agent(agent: str, demo: bool = False) -> None:
    """단일 에이전트만 실행 (디버그용)"""
    if agent == "a":
        results = DEMO_SHOP_RESULTS if demo else await run_agent_a()
        console.print(f"\n[bold]에이전트 A 결과 ({len(results)}개):[/bold]")
        for r in results:
            price_str = f"{r.price_eur:,.2f}" if r.price_eur else "N/A"
            console.print(
                f"  [cyan]{r.shop:20s}[/cyan] | "
                f"[yellow]EUR {price_str}[/yellow] | "
                f"{r.model}"
            )
    elif agent == "b":
        results = DEMO_MYDEALZ_RESULTS if demo else await run_agent_b()
        console.print(f"\n[bold]에이전트 B 결과 ({len(results)}개):[/bold]")
        for d in results:
            console.print(
                f"  [magenta]{d.temperature} Grad[/magenta] | "
                f"[yellow]EUR {d.price_eur}[/yellow] | "
                f"Gutschein: [green]{d.coupon_code or 'N/A'}[/green] | "
                f"{d.title[:60]}"
            )
    elif agent == "c":
        final = run_agent_c(DEMO_SHOP_RESULTS, DEMO_MYDEALZ_RESULTS)
        render_report(final)
    else:
        console.print(f"[red]알 수 없는 에이전트: {agent}[/red]")


# ──────────────────────────────────────────────────────────────
# CLI 진입점
# ──────────────────────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(
        description="🍎 독일 MacBook Air 최저가 격파 멀티-에이전트 시스템",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예시:
  python main.py                    전체 파이프라인 실행
  python main.py --demo             데모 데이터로 실행 (스크래핑 없음)
  python main.py --agent a          에이전트 A만 실행
  python main.py --agent b          에이전트 B만 실행
  python main.py --agent c          에이전트 C만 (데모 데이터)
  python main.py --save             JSON 결과 파일 저장
        """,
    )
    parser.add_argument(
        "--agent",
        choices=["a", "b", "c"],
        help="특정 에이전트만 실행 (a/b/c)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="실제 스크래핑 없이 데모 데이터로 실행",
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="수집된 원본 데이터를 JSON 파일로 저장",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="상세 로그 출력",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.agent:
        asyncio.run(run_single_agent(args.agent, demo=args.demo))
    else:
        asyncio.run(run_pipeline(demo=args.demo, save=args.save))


if __name__ == "__main__":
    main()
