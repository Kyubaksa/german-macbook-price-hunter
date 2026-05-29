"""
공통 데이터 구조 (dataclasses)
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ShopResult:
    """에이전트 A가 반환하는 쇼핑몰 가격 결과"""
    shop: str                       # 쇼핑몰 이름 (예: OTTO)
    model: str                      # 모델명 (예: MacBook Air M4)
    price_eur: Optional[float]      # 기본가 (EUR)
    url: str                        # 상품 URL
    note: str = ""                  # 특이사항


@dataclass
class DealResult:
    """에이전트 B가 반환하는 Mydealz 핫딜 결과"""
    title: str                      # 딜 제목
    price_eur: Optional[float]      # 최종 실구매가 (EUR)
    coupon_code: Optional[str]      # 쿠폰 코드
    temperature: Optional[float]    # 딜 온도 (°)
    url: str                        # 딜 URL
    shop: str = "Mydealz"


@dataclass
class FinalResult:
    """에이전트 C가 반환하는 최종 계산 결과"""
    source: str                     # 출처/쇼핑몰
    model: str                      # 모델명
    base_price: Optional[float]     # 현재 기본가
    benefit: str                    # 적용된 혜택/쿠폰
    final_price: Optional[float]    # ★ 최종 체감가
    note: str = ""                  # 특이사항 (온도 등)
    url: str = ""
