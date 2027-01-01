import json
from pathlib import Path

import pytest

from watcher.__main__ import run
from watcher.sources import cafe24, thehandsome

FIX = Path(__file__).parent / "fixtures"


def load_json(name):
    return json.loads((FIX / name).read_text("utf-8"))


def read(name):
    return (FIX / name).read_text("utf-8")


# ---------- 더한섬 ----------


def test_handsome_build_product():
    goods = load_json("handsome_list.json")["payload"]["goodsList"][0]
    detail = load_json("handsome_detail.json")["payload"]
    actual = load_json("handsome_actual.json")["payload"]

    p = thehandsome.build_product("timehomme", "TIME HOMME", goods, detail, actual, rank=0)

    assert p.id == "timehomme:TH2G8WJM900M"
    assert p.name == "페이드 텍스처 투웨이 점퍼"
    assert p.type == "outer"
    assert p.category == "점퍼"
    assert p.price == 955000
    assert p.url.startswith("https://www.thehandsome.com/ko/PM/productDetail/TH2G8WJM900M?itmNo=")
    assert p.images and all(u.startswith("https://cdn-img.thehandsome.com/studio/goods/") for u in p.images)
    assert "rs=684X1032" in p.images[0]

    labels = [s.label for s in p.sizes]
    assert labels == ["95", "100", "105", "110"]
    m95 = p.sizes[0]
    assert "M" in m95.aliases
    assert m95.measurements["chest"] == 67.5  # 가슴둘레 135 → 단면
    assert m95.measurements["length"] == 64.5
    assert m95.measurements["hem"] == 51.0  # 밑단둘레 102 → 단면 (소매부리 13 이 아님)
    assert p.size_note == "실측 사이즈 (105) 기준"


def test_handsome_build_product_without_detail():
    goods = load_json("handsome_list.json")["payload"]["goodsList"][0]
    p = thehandsome.build_product("timehomme", "TIME HOMME", goods, None, None, rank=3)
    assert p.sizes == [] and p.images and p.rank == 3


class FakeHttp:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def _match(self, url, params):
        self.calls.append((url, params))
        for key, value in self.routes.items():
            if key in url:
                return value(params) if callable(value) else value
        raise AssertionError(f"예상치 못한 요청: {url}")

    def get_json(self, url, params=None, **_):
        return self._match(url, params)

    def get_text(self, url, params=None, **_):
        return self._match(url, params)


def test_handsome_fetch_tags_women_line():
    lst = load_json("handsome_list.json")
    detail = load_json("handsome_detail.json")
    women = json.loads(json.dumps(detail))
    women["payload"]["dispCtgList"] = [{"dispCtgNm": "여성"}, {"dispCtgNm": "팬츠"}]
    second = lst["payload"]["goodsList"][1]["goodsNo"]

    def goods_detail(_params):
        return detail

    http = FakeHttp(
        {
            "categoryGoodsList": lst,
            f"goods/{second}/actualSizes": {"code": "0000", "payload": None},
            f"goods/{second}": women,
            "actualSizes": load_json("handsome_actual.json"),
            "/goods/": goods_detail,
        }
    )
    src = thehandsome.TheHandsomeSource("timehomme", "TIME HOMME", http, brand_no="BR06", limit=10)
    products = src.fetch()

    # 옴므 브랜드에 섞인 여성 라인은 빼지 않고 여성으로 표시한다
    assert [(p.id, p.gender) for p in products] == [("timehomme:TH2G8WJM900M", "men"), (f"timehomme:{second}", "women")]


def test_handsome_fetch_skips_goods_when_detail_fails():
    lst = load_json("handsome_list.json")
    http = FakeHttp({"categoryGoodsList": lst, "/goods/": {"code": "9999", "message": "error"}})
    src = thehandsome.TheHandsomeSource("timehomme", "TIME HOMME", http, brand_no="BR06", limit=10)
    assert src.fetch() == []
    list_call = http.calls[0]
    assert list_call[1]["sortGbn"] == "10" and list_call[1]["brandNo"] == "BR06"
    # 목록이 20개 미만이면 다음 페이지를 요청하지 않는다
    assert sum("categoryGoodsList" in u for u, _ in http.calls) == 1


# ---------- Cafe24 (솔리드옴므) ----------


def test_cafe24_parse_list():
    items = cafe24.parse_list(read("cafe24_list.html"), "https://www.solidhomme.com", 83)
    assert len(items) == 11
    first = items[0]
    assert first["product_no"] == "5804"
    assert first["name"] == "아이보리 스트라이프 카라넥 가디건"
    assert first["price"] == 478000
    assert first["url"] == "https://www.solidhomme.com/product/detail.html?product_no=5804&cate_no=83"


def test_cafe24_parse_detail():
    html = read("cafe24_detail.html")
    assert cafe24.parse_options(html) == [("46", True), ("48", True), ("50", True), ("52", True)]

    table = cafe24.parse_size_table(html)
    assert table["46"] == {"shoulder": 46.0, "chest": 57.0, "sleeve": 61.0, "length": 67.0}
    assert set(table) == {"46", "48", "50", "52"}

    images = cafe24.parse_images(html)
    assert images[0].endswith(".jpg") and "/product/big/" in images[0]
    assert len(images) == 6
    assert all("/extra/small/" not in u for u in images)


def test_cafe24_options_soldout():
    html = '<script>var option_stock_data = \'{\\"A\\":{\\"option_value\\":\\"46\\",\\"is_selling\\":\\"F\\",\\"is_display\\":\\"T\\"},\\"B\\":{\\"option_value\\":\\"48\\",\\"is_selling\\":\\"T\\",\\"is_display\\":\\"T\\",\\"use_stock\\":true,\\"stock_number\\":0}}\';</script>'
    assert cafe24.parse_options(html) == [("46", False), ("48", False)]


def test_cafe24_build_product():
    item = cafe24.parse_list(read("cafe24_list.html"), "https://www.solidhomme.com", 83)[0]
    p = cafe24.build_product("solidhomme", "SOLID HOMME", item, read("cafe24_detail.html"), rank=0)
    assert p.type == "top"
    assert [s.label for s in p.sizes] == ["46", "48", "50", "52"]
    assert p.sizes[2].measurements["chest"] == 63.0
    j = p.to_json()
    assert j["brandName"] == "SOLID HOMME" and j["sizes"][0]["inStock"] is True


# ---------- 전체 실행 ----------


def test_run_keeps_previous_data_when_brand_fails(tmp_path, monkeypatch):
    out = tmp_path / "products.json"
    out.write_text(
        json.dumps(
            {
                "generatedAt": "2026-10-01T00:00:00+00:00",
                "brands": [{"id": "b", "name": "B", "ok": True, "count": 1}],  # updatedAt 이 없던 예전 형식
                "products": [{"id": "b:1", "brand": "b"}],
            }
        ),
        "utf-8",
    )

    from watcher import __main__ as main_mod
    from watcher.models import Product

    class Ok:
        def fetch(self):
            return [Product(id="a:1", brand="a", brand_name="A", name="n", url="u", images=["i"], price=1, original_price=1, type="top")]

    class Broken:
        def fetch(self):
            raise RuntimeError("boom")

    monkeypatch.setattr(main_mod, "create_source", lambda conf, http: Ok() if conf["id"] == "a" else Broken())
    ok = run([{"id": "a", "name": "A", "source": "x"}, {"id": "b", "name": "B", "source": "x"}], out, http=object())

    data = json.loads(out.read_text("utf-8"))
    assert ok == 1
    assert [p["id"] for p in data["products"]] == ["a:1", "b:1"]
    assert data["brands"][0]["updatedAt"] == data["generatedAt"]
    # 실패한 브랜드는 마지막으로 성공한 시각을 남긴다
    assert data["brands"][1] == {"id": "b", "name": "B", "ok": False, "count": 1, "updatedAt": "2026-10-01T00:00:00+00:00"}

    # 다음 실행에서도 계속 실패하면 같은 시각이 유지된다
    ok = run([{"id": "a", "name": "A", "source": "x"}, {"id": "b", "name": "B", "source": "x"}], out, http=object())
    data = json.loads(out.read_text("utf-8"))
    assert data["brands"][1]["updatedAt"] == "2026-10-01T00:00:00+00:00"


def test_run_only_keeps_other_brands_status(tmp_path, monkeypatch):
    out = tmp_path / "products.json"
    out.write_text(
        json.dumps(
            {
                "generatedAt": "2026-10-02T00:00:00+00:00",
                "brands": [
                    {"id": "a", "name": "A", "ok": True, "count": 0, "updatedAt": "2026-10-02T00:00:00+00:00"},
                    {"id": "b", "name": "B", "ok": True, "count": 1, "updatedAt": "2026-10-01T00:00:00+00:00"},
                    {"id": "c", "name": "C", "ok": False, "count": 1, "updatedAt": "2026-09-30T00:00:00+00:00"},
                ],
                "products": [{"id": "b:1", "brand": "b"}, {"id": "c:1", "brand": "c"}],
            }
        ),
        "utf-8",
    )

    from watcher import __main__ as main_mod
    from watcher.models import Product

    class Ok:
        def fetch(self):
            return [Product(id="a:1", brand="a", brand_name="A", name="n", url="u", images=["i"], price=1, original_price=1, type="top")]

    def only_a(conf, http):
        assert conf["id"] == "a", "--only 에 없는 브랜드는 수집하지 않음"
        return Ok()

    monkeypatch.setattr(main_mod, "create_source", only_a)
    brands = [{"id": i, "name": i.upper(), "source": "x"} for i in ("a", "b", "c")]
    run(brands, out, only={"a"}, http=object())

    data = json.loads(out.read_text("utf-8"))
    assert [p["id"] for p in data["products"]] == ["a:1", "b:1", "c:1"]
    assert data["brands"][1] == {"id": "b", "name": "B", "ok": True, "count": 1, "updatedAt": "2026-10-01T00:00:00+00:00"}
    assert data["brands"][2]["ok"] is False  # 직전에 실패한 상태는 그대로


# ---------- HTTP 재시도 ----------


class _Resp:
    def __init__(self, status):
        self.status_code = status
        self.encoding = "utf-8"

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"{self.status_code}", response=self)


def _http_with(statuses, monkeypatch):
    from watcher.sources import base

    sleeps = []
    monkeypatch.setattr(base.time, "sleep", sleeps.append)
    http = base.Http(delay=0)
    calls = iter(statuses)
    http.session.get = lambda url, **kw: _Resp(next(calls))
    return http, sleeps


def test_http_does_not_retry_not_found(monkeypatch):
    import requests

    http, sleeps = _http_with([404, 200], monkeypatch)
    with pytest.raises(requests.HTTPError):
        http.get("https://example.com/x")
    assert sleeps == []


def test_http_retries_server_errors_without_sleeping_after_last(monkeypatch):
    import requests

    http, sleeps = _http_with([503, 429, 500], monkeypatch)
    with pytest.raises(requests.HTTPError):
        http.get("https://example.com/x")
    assert sleeps == [1, 2]


def test_http_recovers_after_retry(monkeypatch):
    http, sleeps = _http_with([502, 200], monkeypatch)
    assert http.get("https://example.com/x").status_code == 200
    assert sleeps == [1]


def test_brands_config_is_valid():
    from watcher.__main__ import ROOT, load_brands
    from watcher.sources import SOURCE_TYPES

    brands = load_brands(ROOT / "brands.toml")
    ids = [b["id"] for b in brands]
    assert len(ids) == len(set(ids))
    assert {"solidhomme", "timehomme", "systemhomme"} <= set(ids)
    assert all(b["source"] in SOURCE_TYPES or (b["source"] == "link" and b["url"].startswith("https://")) for b in brands)


def test_link_brand_is_not_crawled(tmp_path, monkeypatch):
    from watcher import __main__ as main_mod

    def boom(conf, http):
        raise AssertionError("link 브랜드는 수집하면 안 됨")

    monkeypatch.setattr(main_mod, "create_source", boom)
    out = tmp_path / "products.json"
    ok = run([{"id": "polo", "name": "POLO", "source": "link", "url": "https://example.com/men"}], out, http=object())
    data = json.loads(out.read_text("utf-8"))
    assert ok == 0
    assert data["brands"] == [{"id": "polo", "name": "POLO", "ok": True, "count": 0, "link": "https://example.com/men"}]
    assert data["products"] == []


# ---------- 남성 / 여성 ----------


def _product(pid, gender=""):
    from watcher.models import Product

    brand = pid.split(":")[0]
    return Product(id=pid, brand=brand, brand_name=brand.upper(), name="n", url="u", images=["i"], price=1, original_price=1, type="top", gender=gender)


def test_gender_feeds():
    from watcher.__main__ import gender_feeds

    plain = {"id": "a", "name": "A", "source": "x", "limit": 5}
    assert gender_feeds(plain) == [("men", plain)]
    assert gender_feeds({**plain, "gender": "women"}) == [("women", plain)]
    split = {**plain, "men": {"path": "/m"}, "women": {"path": "/w", "limit": 9}}
    assert gender_feeds(split) == [("men", {**plain, "path": "/m"}), ("women", {**plain, "path": "/w", "limit": 9})]


def test_run_split_brand_tags_gender_and_merges_unisex(tmp_path, monkeypatch):
    from watcher import __main__ as main_mod

    class Feed:
        def __init__(self, conf):
            self.conf = conf

        def fetch(self):
            if self.conf["path"] == "/m":
                return [_product("a:1"), _product("a:both")]
            return [_product("a:2"), _product("a:both"), _product("a:3", gender="men")]

    monkeypatch.setattr(main_mod, "create_source", lambda conf, http: Feed(conf))
    out = tmp_path / "products.json"
    run([{"id": "a", "name": "A", "source": "x", "men": {"path": "/m"}, "women": {"path": "/w"}}], out, http=object())

    data = json.loads(out.read_text("utf-8"))
    genders = {p["id"]: p["gender"] for p in data["products"]}
    # 소스가 정한 성별(a:3)은 피드 성별보다 우선한다
    assert genders == {"a:1": "men", "a:both": "unisex", "a:2": "women", "a:3": "men"}
    assert data["brands"][0]["ok"] is True and data["brands"][0]["count"] == 4


def test_run_keeps_previous_data_only_for_failed_gender(tmp_path, monkeypatch):
    from watcher import __main__ as main_mod

    out = tmp_path / "products.json"
    out.write_text(
        json.dumps(
            {
                "generatedAt": "2026-10-01T00:00:00+00:00",
                "brands": [{"id": "a", "name": "A", "ok": True, "count": 2, "updatedAt": "2026-10-01T00:00:00+00:00"}],
                "products": [{"id": "a:old-m", "brand": "a", "gender": "men"}, {"id": "a:old-w", "brand": "a", "gender": "women"}],
            }
        ),
        "utf-8",
    )

    class Feed:
        def __init__(self, conf):
            self.conf = conf

        def fetch(self):
            if self.conf["path"] == "/w":
                raise RuntimeError("boom")
            return [_product("a:new")]

    monkeypatch.setattr(main_mod, "create_source", lambda conf, http: Feed(conf))
    ok = run([{"id": "a", "name": "A", "source": "x", "men": {"path": "/m"}, "women": {"path": "/w"}}], out, http=object())

    data = json.loads(out.read_text("utf-8"))
    assert ok == 0
    assert [p["id"] for p in data["products"]] == ["a:new", "a:old-w"]
    assert data["brands"][0] == {"id": "a", "name": "A", "ok": False, "count": 2, "updatedAt": "2026-10-01T00:00:00+00:00"}


def test_brands_config_genders():
    from watcher.__main__ import ROOT, gender_feeds, load_brands

    for b in load_brands(ROOT / "brands.toml"):
        if b["source"] == "link":
            continue
        for gender, _ in gender_feeds(b):
            assert gender in ("men", "women"), b["id"]


def test_run_keeps_brand_order_across_parallel_sites(tmp_path, monkeypatch):
    """사이트별로 동시에 수집해도 결과 파일의 브랜드·상품 순서는 brands.toml 순서를 따른다."""
    import threading
    import time

    from watcher import __main__ as main_mod
    from watcher.models import Product

    threads: dict[str, set[int]] = {}

    class Src:
        def __init__(self, conf):
            self.conf = conf

        def fetch(self):
            threads.setdefault(self.conf["source"], set()).add(threading.get_ident())
            time.sleep(0.01 if self.conf["id"] == "a" else 0)  # 먼저 시작한 브랜드가 늦게 끝나게
            bid = self.conf["id"]
            return [Product(id=f"{bid}:1", brand=bid, brand_name=bid, name="n", url="u", images=["i"], price=1, original_price=1, type="top")]

    monkeypatch.setattr(main_mod, "create_source", lambda conf, http: Src(conf))
    brands = [
        {"id": "a", "name": "A", "source": "s1"},
        {"id": "b", "name": "B", "source": "s2"},
        {"id": "l", "name": "L", "source": "link", "url": "https://example.com"},
        {"id": "c", "name": "C", "source": "s1"},
    ]
    out = tmp_path / "products.json"
    ok = run(brands, out, http=object())

    data = json.loads(out.read_text("utf-8"))
    assert ok == 3
    assert [b["id"] for b in data["brands"]] == ["a", "b", "l", "c"]
    assert [p["id"] for p in data["products"]] == ["a:1", "b:1", "c:1"]
    assert len(threads["s1"]) == 1  # 같은 사이트는 한 스레드에서 차례로


# ---------- 봇 차단 처리 ----------


def test_http_raises_blocked_on_challenge_redirect(monkeypatch):
    from watcher.sources import base

    http, sleeps = _http_with([200], monkeypatch)
    resp = _Resp(200)
    resp.url = "https://veritas-hub.cafe24.com/challenge?return=x"
    http.session.get = lambda url, **kw: resp
    with pytest.raises(base.SiteBlockedError):
        http.get("https://www.sculpstore.com/product/list.html")
    # 챌린지는 다시 요청해도 같으므로 재시도하지 않는다
    assert sleeps == []


def test_http_allows_same_host_redirect(monkeypatch):
    http, _ = _http_with([200], monkeypatch)
    resp = _Resp(200)
    resp.url = "https://www.sculpstore.com/product/list.html?page=1"
    http.session.get = lambda url, **kw: resp
    assert http.get("https://sculpstore.com/product/list.html").status_code == 200


def test_handsome_fails_whole_brand_when_access_restricted():
    import requests

    from watcher.sources.base import SiteBlockedError

    lst = load_json("handsome_list.json")

    def forbidden(_params):
        raise requests.HTTPError("403", response=_Resp(403))

    http = FakeHttp({"categoryGoodsList": lst, "/goods/": forbidden})
    src = thehandsome.TheHandsomeSource("time", "TIME", http, brand_no="BR01", limit=10)
    # 403 을 상품 하나의 실패로 보고 건너뛰면 일부만 수집된 목록이 성공으로 올라간다
    with pytest.raises(SiteBlockedError):
        src.fetch()


def test_cafe24_fails_whole_brand_when_detail_blocked():
    from watcher.sources.base import SiteBlockedError

    list_html = read("cafe24_list.html")

    def blocked(_params):
        raise SiteBlockedError("challenge")

    http = FakeHttp({"list.html": list_html, "detail.html": blocked})
    src = cafe24.Cafe24Source("solidhomme", "SOLID HOMME", http, base_url="https://www.solidhomme.com", new_category_no=83, limit=5)
    with pytest.raises(SiteBlockedError):
        src.fetch()


FIREWALL_PAGE = (
    "<br> <br> <center> <h2> The request / response that are contrary to the Web firewall security policies"
    " have been blocked. </h2> </center>"
)


def test_http_raises_blocked_on_firewall_page(monkeypatch):
    from watcher.sources import base

    http, sleeps = _http_with([200], monkeypatch)
    resp = _Resp(200)
    resp.text, resp.content, resp.headers, resp.url = FIREWALL_PAGE, FIREWALL_PAGE.encode(), {}, "https://hi.thehyundai.com/x"
    resp.json = lambda: json.loads(FIREWALL_PAGE)
    calls = []
    http.session.get = lambda url, **kw: calls.append(url) or resp
    with pytest.raises(base.SiteBlockedError):
        http.get_json("https://hi.thehyundai.com/x")
    # 방화벽이 막은 요청을 거듭 보내지 않는다
    assert len(calls) == 1


@pytest.mark.parametrize(("women_error", "blocked"), [("blocked", True), ("broken", False)])
def test_run_marks_brand_blocked_only_when_site_blocked_it(tmp_path, monkeypatch, women_error, blocked):
    from watcher import __main__ as main_mod
    from watcher.sources.base import SiteBlockedError

    out = tmp_path / "products.json"
    old = {
        "generatedAt": "2026-12-31T06:00:00+00:00",
        "brands": [{"id": "p", "name": "P", "ok": True, "count": 1, "updatedAt": "2026-12-31T06:00:00+00:00"}],
        "products": [{"id": "p:1", "brand": "p", "gender": "men"}],
    }
    out.write_text(json.dumps(old), "utf-8")

    class Feed:
        def __init__(self, error):
            self.error = error

        def fetch(self):
            raise self.error

    errors = {"1": SiteBlockedError("firewall"), "2": SiteBlockedError("firewall") if women_error == "blocked" else RuntimeError("boom")}
    monkeypatch.setattr(main_mod, "create_source", lambda conf, http: Feed(errors[conf["sex"]]))
    run([{"id": "p", "name": "P", "source": "x", "men": {"sex": "1"}, "women": {"sex": "2"}}], out, http=object())

    data = json.loads(out.read_text("utf-8"))
    info = data["brands"][0]
    assert info["ok"] is False
    assert info.get("blocked", False) is blocked
    # 막혀도 이전 상품과 마지막 성공 시각은 그대로 남는다
    assert [p["id"] for p in data["products"]] == ["p:1"]
    assert info["updatedAt"] == "2026-12-31T06:00:00+00:00"
