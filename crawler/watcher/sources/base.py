from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from urllib.parse import urlsplit

import requests

from ..models import Product

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1 soltisy-watcher"
)


class SiteBlockedError(RuntimeError):
    """사이트가 봇 차단(403 접근 제한, 확인용 챌린지 페이지 등)으로 요청을 막았다.

    우회하지 않는다. 일부만 받은 목록을 성공으로 올리지 않도록 브랜드 수집을 통째로 실패시켜
    이전 데이터를 유지하게 한다.
    """


def is_access_denied(error: Exception) -> bool:
    """HTTP 403 응답인지. 더한섬(CloudFront)은 요청이 많을 때 403 'Access Restricted' 를 준다."""
    resp = getattr(error, "response", None)
    return resp is not None and getattr(resp, "status_code", None) == 403


def challenge_redirect(requested: str, final: str) -> bool:
    """요청이 다른 호스트의 챌린지 페이지로 넘어갔는지 (예: Cafe24 의 veritas-hub.cafe24.com/challenge)."""
    req, fin = urlsplit(requested), urlsplit(final)
    return bool(fin.netloc) and fin.netloc != req.netloc and "challenge" in fin.path.lower()


# 웹 방화벽이 HTTP 200 으로 돌려주는 차단 안내문 (예: 더현대Hi)
_FIREWALL_TEXT = "Web firewall security policies"


def is_firewall_page(resp: requests.Response) -> bool:
    """상품 대신 웹 방화벽 차단 안내문이 왔는지. 상태 코드가 200 이라 본문으로 구분한다."""
    return _FIREWALL_TEXT in (getattr(resp, "text", "") or "")[:2000]


def _retryable(error: requests.RequestException) -> bool:
    """연결 오류·타임아웃·5xx·429 만 재시도한다."""
    resp = getattr(error, "response", None)
    if resp is None:
        return True
    return resp.status_code >= 500 or resp.status_code == 429


def describe(resp: requests.Response, limit: int = 300) -> str:
    """실패 원인 파악용 응답 요약: 상태·Content-Type·서버·본문 앞부분."""
    text = " ".join((resp.text or "")[:limit].split())
    server = resp.headers.get("Server", "")
    return (
        f"HTTP {resp.status_code}, {resp.headers.get('Content-Type', '?')}, server={server or '?'}, "
        f"{len(resp.content)}B, url={resp.url}, body={text!r}"
    )


class Http:
    """재시도와 요청 간 지연을 가진 얇은 requests 래퍼."""

    def __init__(self, delay: float = 0.2, retries: int = 3, timeout: float = 20.0, backoff: float = 1.0):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "ko-KR,ko;q=0.9"})
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self.backoff = backoff  # 재시도 대기: backoff × 2^n 초

    def get(self, url: str, **kwargs) -> requests.Response:
        return self.request("GET", url, **kwargs)

    def post_json(self, url: str, **kwargs) -> dict:
        return self.request("POST", url, **kwargs).json()

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(self.retries):
            try:
                send = self.session.get if method == "GET" else self.session.post
                resp = send(url, timeout=self.timeout, **kwargs)
                resp.raise_for_status()
                final_url = getattr(resp, "url", None) or url
                if challenge_redirect(url, final_url):
                    # 상품 대신 봇 확인 페이지가 온 것. 재시도·우회하지 않고 바로 알린다
                    raise SiteBlockedError(f"봇 차단 확인 페이지로 이동했어요: {url} → {final_url}")
                if self.delay:
                    time.sleep(self.delay)
                return resp
            except requests.RequestException as e:
                last_error = e
                # 400 등은 본문에 원인이 적혀 있는 경우가 많아 (예: 파라미터 제한) 함께 남긴다
                try:
                    detail = f" — {describe(e.response)}" if getattr(e, "response", None) is not None else ""
                except Exception:  # 요약 실패로 원래 오류 처리가 막히지 않게 한다
                    detail = ""
                log.warning("%s %s 실패 (%d/%d): %s%s", method, url, attempt + 1, self.retries, e, detail)
                if not _retryable(e):
                    break  # 404 등은 다시 요청해도 같으므로 바로 포기한다
                if attempt + 1 < self.retries:
                    time.sleep(self.backoff * 2**attempt)
        raise last_error  # type: ignore[misc]

    def get_json(self, url: str, **kwargs) -> dict:
        """JSON 응답. 200 인데 JSON 이 아니면(점검·차단 페이지 등 일시적인 경우가 많다) 재시도한다."""
        for attempt in range(self.retries):
            resp = self.get(url, **kwargs)
            try:
                return resp.json()
            except ValueError:
                if is_firewall_page(resp):
                    # 사이트가 막은 것. 재시도·우회하지 않고 바로 알린다
                    raise SiteBlockedError(f"웹 방화벽이 요청을 막았어요: {describe(resp)}") from None
                summary = describe(resp)
                log.warning("GET %s: JSON 이 아닌 응답 (%d/%d): %s", url, attempt + 1, self.retries, summary)
                if attempt + 1 < self.retries:
                    time.sleep(self.backoff * 2**attempt)
        # 원인을 알 수 있게 마지막 응답 요약을 남긴다
        raise RuntimeError(f"JSON 이 아닌 응답: {summary}")

    def get_text(self, url: str, **kwargs) -> str:
        resp = self.get(url, **kwargs)
        resp.encoding = resp.encoding if resp.encoding and resp.encoding.lower() != "iso-8859-1" else "utf-8"
        return resp.text


# 브랜드(성별 피드)마다 가져올 신상품 수. brands.toml 에서 limit 을 적지 않으면 이 값을 쓴다.
DEFAULT_LIMIT = 120


class Source(ABC):
    """브랜드 한 곳의 신상품을 가져오는 어댑터. 새 사이트 유형은 이 클래스를 상속해 추가한다."""

    def __init__(self, brand_id: str, brand_name: str, http: Http, limit: int = DEFAULT_LIMIT):
        self.brand_id = brand_id
        self.brand_name = brand_name
        self.http = http
        self.limit = limit

    @abstractmethod
    def fetch(self) -> list[Product]:
        ...
