"""프라다 공식몰(prada.com) — 카테고리 페이지에 들어 있는 상품 검색 결과(Algolia hits)를 읽는다.

2026-11 초부터 페이지가 Nuxt 3 로 바뀌어 hits 가 `__NUXT_DATA__` 의 devalue 페이로드 안에 들어 있다.
예전 형식(HTML 안에 `"hits":[{...ProductName...}]` JSON 이 그대로 있는 경우)도 계속 읽는다.
`?page=` 는 서버에서 무시되므로, 첫 페이지(40개)보다 많이 받을 때는 페이지가 스스로 쓰는
Algolia 검색 요청(앱 id·검색 전용 키·인덱스·요청 파라미터가 모두 페이로드에 있다)의 page 만 바꿔 다음 페이지를 받는다.
사이즈 정보는 목록에 없어 사이즈 추천은 하지 않는다.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import quote, urlencode

from ..classify import classify
from ..models import Product
from .base import DEFAULT_LIMIT, Http, Source
from .nuxt import extract_payload, find_lists, unflatten

log = logging.getLogger(__name__)

SITE = "https://www.prada.com"
# 원본(1800px, ~600KB) 대신 1000px 렌디션 (~200KB)
MAX_PAGES = 10  # Algolia 페이지(40개) 상한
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


def algolia_query(html: str) -> dict | None:
    """페이지 페이로드에서 상품 목록 Algolia 요청 정보를 꺼낸다. 없으면 None."""
    payload = extract_payload(html)
    if payload is None:
        return None
    root = unflatten(payload)
    conf = _find_key(root, "algoliaPLPConfigurations")
    states = _find_key(root, "initialAlgoliaState")
    if not isinstance(conf, dict) or not isinstance(states, dict):
        return None
    app_id, api_key = conf.get("algoliaApplicationId"), conf.get("algoliaApiKey")
    for index, entry in states.items():
        params = (entry or {}).get("requestParams") if isinstance(entry, dict) else None
        if app_id and api_key and params and isinstance(params[0], dict):
            results = entry.get("results") or [{}]
            return {
                "app_id": app_id,
                "api_key": api_key,
                "index": index,
                "params": dict(params[0]),
                "nb_pages": int((results[0] or {}).get("nbPages") or 0),
            }
    return None


def _find_key(root, key: str, max_depth: int = 30):
    """중첩된 dict/list 에서 key 의 첫 값을 찾는다 (너비 우선, 순환 안전)."""
    queue, seen = [(root, 0)], set()
    while queue:
        x, depth = queue.pop(0)
        if id(x) in seen or depth > max_depth:
            continue
        seen.add(id(x))
        if isinstance(x, dict):
            if key in x:
                return x[key]
            queue.extend((v, depth + 1) for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            queue.extend((v, depth + 1) for v in x if isinstance(v, (dict, list)))
    return None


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
        if len(hits) < self.limit:
            hits = hits + self._more_hits(html, {h.get("objectID") for h in hits}, self.limit - len(hits))
        products = []
        for hit in hits[: self.limit]:
            p = build_product(self.brand_id, self.brand_name, hit, self.locale_path, rank=len(products))
            if p and p.images:
                products.append(p)
        return products

    def _more_hits(self, html: str, seen: set, want: int) -> list[dict]:
        """첫 페이지 다음 상품을 Algolia 에서 받는다. 실패하면 첫 페이지만 쓰도록 빈 목록."""
        q = algolia_query(html)
        if q is None:
            log.warning("prada: Algolia 설정을 찾지 못해 첫 페이지만 사용")
            return []
        params = {k: v for k, v in q["params"].items() if k not in ("userToken", "clickAnalytics")}
        url = f"https://{q['app_id']}-dsn.algolia.net/1/indexes/*/queries"
        headers = {
            "X-Algolia-Application-Id": q["app_id"],
            "X-Algolia-API-Key": q["api_key"],
            "Origin": SITE,
            "Referer": self.url,
        }
        more: list[dict] = []
        page = int(params.get("page") or 0) + 1
        while len(more) < want and page < min(q["nb_pages"] or MAX_PAGES, MAX_PAGES):
            params["page"] = page
            encoded = urlencode({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in params.items()})
            try:
                data = self.http.post_json(url, json={"requests": [{"indexName": q["index"], "params": encoded}]}, headers=headers)
                batch = data["results"][0]["hits"]
            except Exception as e:
                log.warning("prada: Algolia %d 페이지 실패 — 받은 데까지만 사용: %s", page, e)
                break
            new = [h for h in batch if _is_hit(h) and h.get("objectID") not in seen]
            if not new:
                break
            seen.update(h.get("objectID") for h in new)
            more.extend(new)
            page += 1
        return more[:want]
