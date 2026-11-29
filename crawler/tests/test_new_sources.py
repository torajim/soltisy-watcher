from pathlib import Path

from watcher.sources import cafe24, prada, ssf

FIX = Path(__file__).parent / "fixtures"


def read(name):
    return (FIX / name).read_text("utf-8")


# ---------- 스컬프스토어 (Cafe24 편집숍 스킨) ----------


def test_sculp_parse_list():
    items = cafe24.parse_list(read("sculp_list.html"), "https://www.sculpstore.com", 255)
    assert len(items) == 3
    first = items[0]
    assert first["product_no"] == "36058"
    assert first["sub_brand"] == "TIMBERLAND"
    assert first["name"] == "AUTHENTIC BOAT SHOE MD BROWN FG W MD BROWN"
    assert (first["price"], first["original_price"]) == (159600, 228000)  # 할인가 / 정가
    assert first["url"] == "https://www.sculpstore.com/product/detail.html?product_no=36058&cate_no=255"


def test_sculp_detail_images_from_every_slide():
    images = cafe24.parse_images(read("sculp_detail.html"))
    assert len(images) >= 3  # og:image + 슬라이드마다 1장
    assert all(u.startswith("https://") and "/extra/small/" not in u for u in images)


def test_sculp_build_product_shows_real_brand():
    item = cafe24.parse_list(read("sculp_list.html"), "https://www.sculpstore.com", 255)[0]
    p = cafe24.build_product("sculpstore", "SCULP STORE", item, read("sculp_detail.html"), rank=0)
    assert p.brand == "sculpstore"
    assert p.brand_name == "TIMBERLAND · SCULP STORE"
    assert p.type == "shoes"
    assert [s.label for s in p.sizes][:2] == ["260", "265"]


def test_solid_list_has_no_sub_brand():
    items = cafe24.parse_list(read("cafe24_list.html"), "https://www.solidhomme.com", 83)
    assert items[0]["sub_brand"] == ""
    p = cafe24.build_product("solidhomme", "SOLID HOMME", items[0], read("cafe24_detail.html"), rank=0)
    assert p.brand_name == "SOLID HOMME"


# ---------- SSF SHOP (비이커) ----------


def test_ssf_parse_list():
    items = ssf.parse_list(read("ssf_list.html"))
    assert len(items) == 2
    first = items[0]
    assert first["god_no"] == "GM0026091417942"
    assert first["sub_brand"] == "ANCELLM"
    assert first["name"] == "Geep Tuck Jacket - Black"
    assert (first["price"], first["original_price"]) == (2612500, 2750000)
    assert first["url"].startswith("https://m.ssfshop.com/ANCELLM/GM0026091417942/good?")


def test_ssf_detail():
    html = read("ssf_detail.html")
    images = ssf.parse_images(html, "GM0026091417942")
    assert len(images) == 7
    assert images[0].startswith(ssf.IMG_RESIZE) and "_0_THNAIL" in images[0] and "_6_THNAIL" in images[-1]
    sizes, kind = ssf.parse_sizes(html)
    assert kind == "top"  # MALE_TOP
    assert [(s.label, s.aliases, s.in_stock) for s in sizes] == [("002", ["2"], True), ("003", ["3"], True)]


def test_ssf_build_product():
    item = ssf.parse_list(read("ssf_list.html"))[0]
    p = ssf.build_product("beaker", "BEAKER", item, read("ssf_detail.html"), rank=0)
    assert p.id == "beaker:GM0026091417942"
    assert p.brand_name == "ANCELLM · BEAKER"
    assert p.type == "outer"  # 사이즈 구분은 TOP 이지만 상품명이 재킷
    assert len(p.images) == 7


# ---------- 프라다 ----------


def test_prada_parse_and_build():
    hits = prada.parse_hits(read("prada_list.html"))
    assert len(hits) == 3
    p = prada.build_product("prada", "PRADA", hits[0], "/kr/ko", rank=0)
    assert p.name == "가죽 코트"
    assert p.type == "outer"
    assert p.price == 19700000 and p.original_price == 19700000
    assert p.url.startswith("https://www.prada.com/kr/ko/p/%EA%B0%80%EC%A3%BD") and p.url.endswith("UPS719_1967_F077U_S_OOO")
    assert p.images and all(u.endswith(prada.RENDITION) for u in p.images)
    assert p.color == "에메랄드 그린"
    assert p.sizes == []


def test_prada_without_hits_raises():
    class Http:
        def get_text(self, url, **_):
            return "<html>no data</html>"

    src = prada.PradaSource("prada", "PRADA", Http(), category_path="/mens/new-in/c/10182KR.html")
    try:
        src.fetch()
    except RuntimeError as e:
        assert "hits" in str(e)
    else:
        raise AssertionError("구조가 바뀌면 실패로 알려야 함")


# ---------- 리뷰에서 나온 회귀 케이스 ----------


def test_cafe24_name_numbers_are_not_prices():
    html = """<div class="xans-product-listnormal"><ul>
      <li id="anchorBoxId_1"><a href="/product/m-1965/1/category/255/display/1/"><p class="nm">M-1965 FIELD JACKET</p></a></li>
    </ul></div>"""
    item = cafe24.parse_list(html, "https://x", 255)[0]
    assert (item["price"], item["original_price"]) == (0, 0)


def test_cafe24_ignores_items_outside_main_list():
    html = """<div class="xans-product-listmain"><ul>
      <li id="anchorBoxId_9"><a href="/product/best/9/"><p class="nm">BEST ITEM</p></a></li></ul></div>
    <div class="xans-product-listnormal"><ul>
      <li id="anchorBoxId_1"><a href="/product/new/1/"><p class="nm">NEW ITEM</p><div class="price">228,000원</div></a></li></ul></div>"""
    assert [i["product_no"] for i in cafe24.parse_list(html, "https://x", 255)] == ["1"]


def test_ssf_missing_regular_price_does_not_use_name():
    html = """<ul><li name="gooditem" data-prdno="GM1"><a class="godItem" href="/B/GM1/good">
      <span class="brndNm">B</span><span class="godNm">Graphic Tee 2 Pack</span>
      <span class="lastSalePrc"><em class="dcRt">10%</em> 59,000</span></a></li></ul>"""
    item = ssf.parse_list(html)[0]
    assert (item["price"], item["original_price"]) == (59000, 59000)


# ---------- 2026-11 프라다 Nuxt 3 전환 / 비 JSON 응답 ----------


def test_prada_parses_nuxt_payload():
    hits = prada.parse_hits(read("prada_nuxt.html"))
    assert len(hits) == 3
    p = prada.build_product("prada", "PRADA", hits[0], "/kr/ko", rank=0)
    assert p.name == "미디엄 웨이트 리울 다운 재킷"
    assert p.price == 5850000 and p.color == "블랙"
    assert p.url.endswith("SGD233_1ACZ_F0002_S_OOO")
    assert p.images and all(u.endswith(prada.RENDITION) for u in p.images)


def test_prada_fetch_from_nuxt_page():
    class Http:
        def get_text(self, url, **_):
            return read("prada_nuxt.html")

    src = prada.PradaSource("prada", "PRADA", Http(), category_path="/mens/new-in/c/10182KR.html", limit=2)
    assert [p.rank for p in src.fetch()] == [0, 1]


def test_nuxt_unflatten_handles_wrappers_and_cycles():
    from watcher.sources.nuxt import unflatten

    arr = [["Reactive", 1], {"a": 2, "self": 0, "s": 4, "u": -1}, [3, 3], "x", ["Set", 3]]
    root = unflatten(arr)
    assert root["a"] == ["x", "x"] and root["s"] == ["x"] and root["u"] is None
    assert root["self"] is root


def test_get_json_retries_non_json_then_reports_body(monkeypatch):
    from watcher.sources.base import Http

    class Resp:
        status_code = 200
        headers = {"Content-Type": "text/html"}
        url = "https://x/api"

        def __init__(self, text):
            self.text = text
            self.content = text.encode()

        def raise_for_status(self):
            pass

        def json(self):
            import json

            return json.loads(self.text)

    bodies = iter(["<html>점검 중</html>", '{"code": "0000"}'])
    http = Http(delay=0, backoff=0)
    monkeypatch.setattr(http.session, "get", lambda *a, **k: Resp(next(bodies)))
    assert http.get_json("https://x/api") == {"code": "0000"}

    http = Http(delay=0, backoff=0, retries=2)
    monkeypatch.setattr(http.session, "get", lambda *a, **k: Resp("<html>점검 중</html>"))
    try:
        http.get_json("https://x/api")
    except RuntimeError as e:
        assert "점검 중" in str(e) and "HTTP 200" in str(e)
    else:
        raise AssertionError("JSON 이 아니면 실패해야 함")


def test_ssf_pages_until_limit():
    page1 = read("ssf_list.html")
    first = ssf.parse_list(page1)
    calls = []

    class PagedHttp:
        def get_text(self, url, params=None, **_):
            if "/list" in url:
                calls.append(params["currentPage"])
                if params["currentPage"] == 1:
                    return page1
                if params["currentPage"] == 2:  # 두 번째 페이지: 겹치는 상품 1개 + 새 상품 1개
                    return page1.replace(first[1]["god_no"], "GMNEW0000000001")
                return "<ul></ul>"
            return ""

    src = ssf.SsfSource("beaker", "BEAKER", PagedHttp(), shop_path="BEAKER/MEN", category_no="X", brand_shop_no="Y", brand_shop_id="Z", limit=1000)
    items = src.list_items()
    assert calls == [1, 2, 3]
    ids = [it["god_no"] for it in items]
    assert len(ids) == len(set(ids)) == len(first) + 1
    assert "GMNEW0000000001" in ids

    src.limit = 2
    calls.clear()
    assert len(src.list_items()) == 2 and calls == [1]


def _nuxt_html(root):
    """테스트용: 값을 devalue 평탄화 배열로 만들어 __NUXT_DATA__ 스크립트에 넣는다."""
    import json

    arr = []

    def add(v):
        i = len(arr)
        arr.append(None)
        if isinstance(v, dict):
            arr[i] = {k: add(x) for k, x in v.items()}
        elif isinstance(v, list):
            arr[i] = [add(x) for x in v]
        else:
            arr[i] = v
        return i

    add(root)
    return f'<script type="application/json" id="__NUXT_DATA__">{json.dumps(arr)}</script>'


def _hit(n):
    return {
        "objectID": f"P{n}",
        "ProductName": {"ko_KR": f"셔츠 {n}"},
        "UrlReconstructed": {"ko_KR": f"/p/shirt/P{n}"},
        "Images": {"PLPBKG": f"https://img/{n}.jpg"},
        "Price": {"Value": 1000},
    }


def test_prada_fetches_more_pages_from_algolia():
    params = {"facetFilters": [["CategoriesEnriched:10182KR|false|false"]], "hitsPerPage": 2, "page": 0, "userToken": "anon"}
    html = _nuxt_html(
        {
            "state": {
                "genericConfigurations": {"algoliaPLPConfigurations": {"algoliaApplicationId": "APP", "algoliaApiKey": "KEY"}},
                "alogoliaStore": {
                    "initialAlgoliaState": {
                        "PLP_KR": {"requestParams": [params], "results": [{"nbPages": 3, "hits": [_hit(0), _hit(1)]}]}
                    }
                },
            }
        }
    )
    q = prada.algolia_query(html)
    assert q["app_id"] == "APP" and q["api_key"] == "KEY" and q["index"] == "PLP_KR" and q["nb_pages"] == 3

    posts = []

    class Http:
        def get_text(self, url, **_):
            return html

        def post_json(self, url, json=None, headers=None, **_):
            from urllib.parse import parse_qs

            sent = parse_qs(json["requests"][0]["params"])
            posts.append((url, headers["X-Algolia-API-Key"], json["requests"][0]["indexName"], sent))
            page = int(sent["page"][0])
            return {"results": [{"hits": [_hit(page * 2), _hit(page * 2 + 1)]}]}

    src = prada.PradaSource("prada", "PRADA", Http(), category_path="/mens/new-in/c/10182KR.html", limit=5)
    products = src.fetch()
    assert [p.id for p in products] == [f"prada:P{n}" for n in range(5)]
    assert [p.rank for p in products] == list(range(5))
    # 첫 페이지는 HTML, 1·2 페이지만 Algolia. 페이지 수(nbPages=3)를 넘지 않는다
    assert [int(s["page"][0]) for *_, s in posts] == [1, 2]
    url, key, index, sent = posts[0]
    assert url == "https://APP-dsn.algolia.net/1/indexes/*/queries" and key == "KEY" and index == "PLP_KR"
    assert "userToken" not in sent and "CategoriesEnriched:10182KR" in sent["facetFilters"][0]


def test_prada_keeps_first_page_when_algolia_fails():
    html = _nuxt_html(
        {
            "algoliaPLPConfigurations": {"algoliaApplicationId": "APP", "algoliaApiKey": "KEY"},
            "initialAlgoliaState": {"PLP_KR": {"requestParams": [{"page": 0}], "results": [{"nbPages": 5, "hits": [_hit(0)]}]}},
        }
    )

    class Http:
        def get_text(self, url, **_):
            return html

        def post_json(self, *a, **k):
            raise RuntimeError("403")

    src = prada.PradaSource("prada", "PRADA", Http(), category_path="/x.html", limit=10)
    assert [p.id for p in src.fetch()] == ["prada:P0"]
