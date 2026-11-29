"""프라다 공식몰(prada.com) — 카테고리 페이지에 들어 있는 상품 검색 결과(Algolia hits)를 읽는다.

2026-11 초부터 페이지가 Nuxt 3 로 바뀌어 hits 가 `__NUXT_DATA__` 의 devalue 페이로드 안에 들어 있다.
예전 형식(HTML 안에 `"hits":[{...ProductName...}]` JSON 이 그대로 있는 경우)도 계속 읽는다.
`?page=` 는 서버에서 무시되어 첫 페이지만 가져온다.
사이즈 정보는 목록에 없어 사이즈 추천은 하지 않는다.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import quote

from ..classify import classify
from ..models import Product
from .base import DEFAULT_LIMIT, Http, Source
from .nuxt import extract_payload, find_lists, unflatten

log = logging.getLogger(__name__)

SITE = "https://www.prada.com"
# 원본(1800px, ~600KB) 대신 1000px 렌디션 (~200KB)
RENDITION = "/_jcr_content/renditions/cq5dam.web.hebebed.1000.1000.jpg"


def _is_hit(x) -> bool:
    return isinstance(x, dict) and "ProductName" in x


def parse_hits(html: str) -> list[dict]:
    payload = extract_payload(html)
    if payload is not None:
        lists = find_lists(unflatten(payload), "hits", _is_hit)
        if lists:
            return max(lists, key=len)
    return _parse_inline_hits(html)


def _parse_inline_hits(html: str) -> list[dict]:
    """예전 형식: HTML 안에 hits 배열 JSON 이 그대로 들어 있다."""
    dec = json.JSONDecoder()
    for m in re.finditer(r'"hits":\[', html):
        try:
            arr, _ = dec.raw_decode(html, m.end() - 1)
        except json.JSONDecodeError:
            continue
        if arr and _is_hit(arr[0]):
            return arr
    return []


def _ko(field, default=""):
    if isinstance(field, dict):
        return field.get("ko_KR") or field.get("en_GB") or default
    return field or default


def build_product(brand_id: str, brand_name: str, hit: dict, locale_path: str, rank: int) -> Product | None:
    name = _ko(hit.get("ProductName"))
    path = _ko(hit.get("UrlReconstructed"))
    if not name or not path:
        return None
    imgs = hit.get("Images") or {}
    images = []
    for key in ("PLPBKG", "HoverBKG", "PLPBKG_MDD"):
        src = imgs.get(key)
        if src and src + RENDITION not in images:
            images.append(src + RENDITION)
    price = hit.get("Price") or {}
    value = int(price.get("Value") or 0)
    sale = int(price.get("DiscountedPrice") or value)
    color = _ko(hit.get("Color")).split("|||")[0]
    return Product(
        id=f"{brand_id}:{hit.get('objectID') or path}",
        brand=brand_id,
        brand_name=brand_name,
        name=name,
        url=SITE + locale_path + quote(path),
        images=images,
        price=sale,
        original_price=max(value, sale),
        type=classify(name),
        color=color,
        rank=rank,
    )


class PradaSource(Source):
    def __init__(self, brand_id: str, brand_name: str, http: Http, category_path: str, locale_path: str = "/kr/ko", limit: int = DEFAULT_LIMIT):
        super().__init__(brand_id, brand_name, http, limit)
        self.url = SITE + locale_path + category_path
        self.locale_path = locale_path

    def fetch(self) -> list[Product]:
        html = self.http.get_text(self.url)
        hits = parse_hits(html)
        if not hits:
            # 차단 페이지인지 구조 변경인지 로그만 보고 알 수 있게 응답 앞부분을 남긴다
            title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
            snippet = " ".join(html[:300].split())
            raise RuntimeError(
                "상품 데이터(hits)를 찾지 못함 — 차단되었거나 페이지 구조가 바뀌었을 수 있음 "
                f"({len(html)}자, title={(title.group(1).strip() if title else '')!r}): {snippet!r}"
            )
        products = []
        for hit in hits[: self.limit]:
            p = build_product(self.brand_id, self.brand_name, hit, self.locale_path, rank=len(products))
            if p and p.images:
                products.append(p)
        return products
