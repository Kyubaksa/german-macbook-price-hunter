# 🍎 독일 MacBook Air 최저가 격파 — 멀티-에이전트 시스템

> **목표**: 독일 내 MacBook Air M4/M5 최저 실구매가를 세 개의 전문 AI 에이전트가 협력하여 자동으로 탐색, 계산, 보고합니다.

---

## 아키텍처 개요

```
Orchestrator (main.py)
├── 에이전트 A — 쇼핑몰 조사관 (agents/agent_a_shopper.py)
│   ├── OTTO (otto.de)
│   ├── Notebooksbilliger (notebooksbilliger.de)
│   ├── MediaMarkt (mediamarkt.de)
│   └── Cyberport (cyberport.de)
├── 에이전트 B — Mydealz 스나이퍼 (agents/agent_b_mydealz.py)
│   └── mydealz.de (최종가 + 쿠폰코드 + 온도)
└── 에이전트 C — 회계사 (agents/agent_c_accountant.py)
    ├── OTTO 규칙: min(기본가 - 15€, 기본가 × 0.98)
    ├── 기타 규칙: 기본가 × 0.98 (Shoop 2% 캐시백)
    └── 최종 Rich 테이블 보고서 출력
```

---

## 설치 방법

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. Playwright 브라우저 설치
playwright install chromium
```

---

## 실행 방법

| 명령어 | 설명 |
|--------|------|
| `python main.py` | 전체 파이프라인 실행 (실제 스크래핑) |
| `python main.py --demo` | 데모 데이터로 빠른 테스트 (스크래핑 없음) |
| `python main.py --agent a` | 에이전트 A (쇼핑몰 조사관)만 실행 |
| `python main.py --agent b` | 에이전트 B (Mydealz 스나이퍼)만 실행 |
| `python main.py --agent c` | 에이전트 C (회계사) 데모 실행 |
| `python main.py --save` | 수집 원본 데이터를 JSON으로 저장 |
| `python main.py --verbose` | 상세 로그 출력 |

---

## 계산 규칙

| 쇼핑몰 | 계산 방식 |
|--------|----------|
| OTTO | `min(기본가 − 15€, 기본가 × 0.98)` — 더 저렴한 옵션 1개만 선택 |
| Notebooksbilliger / MediaMarkt / Cyberport | `기본가 × 0.98` (Shoop 캐시백 2%) |
| Mydealz | 유저가 올린 최종 실구매가 그대로 사용 |

---

## 파일 구조

```
맥북/
├── main.py                    # 오케스트레이터
├── models.py                  # 공통 데이터 구조
├── requirements.txt
├── README.md
└── agents/
    ├── __init__.py
    ├── agent_a_shopper.py     # 쇼핑몰 크롤러 (Playwright)
    ├── agent_b_mydealz.py     # Mydealz 스나이퍼
    └── agent_c_accountant.py  # 가격 계산 + Rich 보고서
```

---

## 주의사항

- 독일 쇼핑몰들은 봇 탐지를 사용하므로 스크래핑이 실패할 수 있습니다. 이 경우 자동으로 데모 데이터를 표시합니다.
- Playwright Chromium이 설치되어 있어야 합니다 (`playwright install chromium`).
- 개인적 가격 모니터링 목적으로만 사용하세요.
