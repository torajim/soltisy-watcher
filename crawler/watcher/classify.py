"""상품을 피드 종류 필터용 유형(outer / top / bottom / shoes / etc)으로 분류한다."""
from __future__ import annotations

import re

from .models import ProductType

_SHOES = re.compile(r"펌프스|슬링백|하이힐|힐$|플랫$|발레리나|슈즈|신발|스니커즈|로퍼|부츠|더비|샌들|슬리퍼|뮬|옥스퍼드|pumps?|slingback|heels?\b|ballerina|shoe|sneaker|loafer|boot|sandal|slipper|derby|mule", re.I)
_BOTTOM = re.compile(r"레깅스|팬츠|바지|슬랙스|데님|진$|청바지|쇼츠|반바지|트라우저|조거|카고|치노|스커트|skirt|leggings|pants|trouser|jeans|shorts|denim|chino|slacks|jogger|bermuda", re.I)
_ETC = re.compile(r"글러브|가방|백$|백팩|토트|크로스|지갑|벨트|모자|캡|햇$|비니|머플러|스카프|목도리|장갑|양말|주얼리|반지|목걸이|팔찌|키링|넥타이|타이$|선글라스|잡화|acc|\bbags?\b|backpack|tote|wallet|card ?holder|\bcaps?\b|\bhats?\b|beanie|belt|scarf|muffler|gloves?|socks|necklace|bracelet|\brings?\b|keyring|key ?chain|sunglasses|\btie\b|케이스", re.I)
_OUTER = re.compile(r"아우터|코트|재킷|자켓|셔켓|점퍼|블레이저|패딩|다운|베스트|조끼|질레|블루종|야상|파카|아노락|바람막이|윈드브레이커|플리스|후리스|무스탕|트렌치|트러커|케이프|판초|coats?\b|jackets?\b|parkas?\b|blousons?\b|blazers?\b|anoraks?\b|windbreakers?\b|fleece|vests?\b|gilets?\b|puffer|padding|down jacket|shearling|trench|trucker|cape\b|poncho", re.I)
_TOP = re.compile(r"니트 ?베스트|스웨터 ?베스트|sweater vest|knit vest|원피스|드레스|블라우스|점프수트|셔츠|티셔츠|니트|스웨터|가디건|카디건|맨투맨|스웨트|후드|탑|수트|정장|폴로|dress|blouse|jumpsuit|top|shirt|knit|cardigan|hoodie|\btee\b|t-shirt|sweat(?:shirt)?|overshirt|pullover|crewneck|sweater|polo", re.I)

# 같은 위치에서 끝나면 뒤에 적힌 규칙이 이긴다 (예: '니트 베스트' 는 아우터가 아니라 상의).
_RULES: list[tuple[re.Pattern, ProductType]] = [(_OUTER, "outer"), (_TOP, "top"), (_ETC, "etc"), (_BOTTOM, "bottom"), (_SHOES, "shoes")]


def _last_match(text: str) -> ProductType | None:
    """가장 뒤에 나오는 키워드의 유형. 상품명은 보통 품목명이 맨 끝에 온다 ('데님 재킷', '부츠컷 팬츠')."""
    best: tuple[int, ProductType] | None = None
    for pattern, ptype in _RULES:
        for m in pattern.finditer(text):
            if best is None or m.end() >= best[0]:
                best = (m.end(), ptype)
    return best[1] if best else None


def classify(*texts: str, measurement_keys: set[str] | None = None) -> ProductType:
    """카테고리명, 상품명 등을 받아 유형을 판단한다. 앞쪽 인자가 더 신뢰도 높은 정보여야 한다."""
    for text in texts:
        if text and (ptype := _last_match(text)):
            return ptype
    if measurement_keys:
        if measurement_keys & {"waist", "thigh", "rise", "hip"} and not measurement_keys & {"chest", "shoulder"}:
            return "bottom"
        if measurement_keys & {"chest", "shoulder"}:
            return "top"
    return "etc"
