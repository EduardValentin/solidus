import ipaddress
import socket
import time
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin, urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3 import HTTPConnectionPool, PoolManager
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.exceptions import LocationParseError
from urllib3.util import parse_url

MAXIMUM_BYTES = 50 * 1024 * 1024
TIMEOUT_SECONDS = 30
TOTAL_SECONDS = 120
USER_AGENT = "research-data"
MAXIMUM_REDIRECTS = 5
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
SCHEMES = frozenset({"http", "https"})
CHUNK_BYTES = 64 * 1024
NAT64_PREFIX = ipaddress.ip_network("64:ff9b::/96")

type Address = ipaddress.IPv4Address | ipaddress.IPv6Address


@dataclass(frozen=True)
class WebPage:
    url: str
    content_type: str
    content: bytes


class WebUnavailable(Exception):
    pass


class WebSource(Protocol):
    def fetch(self, url: str) -> WebPage: ...


def _addresses_of(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]


class _PinnedConnection(HTTPConnection):
    def __init__(self, *args, address: str, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._address = address

    def _new_conn(self) -> socket.socket:
        host_name, self._dns_host = self._dns_host, self._address
        try:
            return super()._new_conn()
        finally:
            self._dns_host = host_name


class _PinnedHTTPConnection(_PinnedConnection):
    pass


class _PinnedHTTPSConnection(_PinnedConnection, HTTPSConnection):
    pass


_PINNED_CONNECTIONS = {"http": _PinnedHTTPConnection, "https": _PinnedHTTPSConnection}


class _PinnedPoolManager(PoolManager):
    def __init__(self, address: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self._address = address

    def _new_pool(self, scheme: str, host: str, port: int,
                  request_context: dict | None = None) -> HTTPConnectionPool:
        pool = super()._new_pool(scheme, host, port, request_context)
        pool.ConnectionCls = _PINNED_CONNECTIONS[scheme]
        pool.conn_kw = {**pool.conn_kw, "address": self._address}
        return pool


class _PinnedAdapter(HTTPAdapter):
    """Connects to the address that was checked, while TLS and the Host header keep the host name."""

    def __init__(self, address: str) -> None:
        self._address = address
        super().__init__()

    def init_poolmanager(self, connections: int, maxsize: int, block: bool = False, **pool_kwargs) -> None:
        self.poolmanager = _PinnedPoolManager(self._address, num_pools=connections, maxsize=maxsize, block=block,
                                              **pool_kwargs)


class HttpWebSource:
    def __init__(self, resolve: Callable[[str], Sequence[str]] = _addresses_of,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._resolve = resolve
        self._clock = clock
        self._session = requests.Session()
        self._session.trust_env = False

    def fetch(self, url: str) -> WebPage:
        deadline = self._clock() + TOTAL_SECONDS
        for _ in range(MAXIMUM_REDIRECTS + 1):
            request, address = self._checked_request(url)
            with closing(_PinnedAdapter(address)) as adapter, self._send(adapter, request, deadline) as response:
                location = response.headers.get("Location")
                if response.status_code in REDIRECT_STATUSES and location:
                    url = urljoin(request.url, location)
                    continue
                if response.status_code >= 400:
                    raise WebUnavailable(f"the site answered {response.status_code}")
                return WebPage(request.url, response.headers.get("Content-Type", ""), self._body(response, deadline))
        raise WebUnavailable("the page redirects too many times")

    def _checked_request(self, url: str) -> tuple[requests.PreparedRequest, str]:
        if _scheme(url) not in SCHEMES:
            raise WebUnavailable("only http and https addresses can be fetched")
        try:
            request = self._session.prepare_request(
                requests.Request("GET", url, headers={"User-Agent": USER_AGENT}))
            parts = parse_url(request.url)
        except (ValueError, LocationParseError, requests.RequestException):
            raise WebUnavailable("the address is not a valid web address") from None
        if parts.auth is not None:
            raise WebUnavailable("an address with a user name or password is refused")
        host = (parts.host or "").removeprefix("[").removesuffix("]")
        if not host:
            raise WebUnavailable("the address is not a valid web address")
        addresses = self._addresses(host)
        if not all(_is_public(address) for address in addresses):
            raise WebUnavailable(f"{host} is not a public internet address")
        return request, str(addresses[0])

    def _addresses(self, host: str) -> list[Address]:
        try:
            return [ipaddress.ip_address(host)]
        except ValueError:
            pass
        try:
            addresses = [ipaddress.ip_address(address) for address in self._resolve(host)]
        except (OSError, UnicodeError, ValueError):
            addresses = []
        if not addresses:
            raise WebUnavailable(f"{host} could not be resolved")
        return addresses

    def _send(self, adapter: HTTPAdapter, request: requests.PreparedRequest, deadline: float) -> requests.Response:
        try:
            return adapter.send(request, stream=True, timeout=min(TIMEOUT_SECONDS, self._time_left(deadline)))
        except requests.Timeout:
            raise WebUnavailable("the site did not answer in time") from None
        except requests.RequestException:
            raise WebUnavailable("the site could not be reached") from None

    def _body(self, response: requests.Response, deadline: float) -> bytes:
        body = bytearray()
        try:
            for chunk in response.iter_content(CHUNK_BYTES):
                body.extend(chunk)
                if len(body) > MAXIMUM_BYTES:
                    raise WebUnavailable("the page is too large to save")
                self._time_left(deadline)
        except requests.Timeout:
            raise WebUnavailable("the site did not answer in time") from None
        except requests.RequestException:
            raise WebUnavailable("the site could not be reached") from None
        return bytes(body)

    def _time_left(self, deadline: float) -> float:
        left = deadline - self._clock()
        if left <= 0:
            raise WebUnavailable("the page took too long to answer")
        return left


def _scheme(url: str) -> str:
    try:
        return urlsplit(url).scheme
    except ValueError:
        raise WebUnavailable("the address is not a valid web address") from None


def _is_public(address: Address) -> bool:
    if isinstance(address, ipaddress.IPv6Address):
        embedded = address.ipv4_mapped or (
            ipaddress.IPv4Address(int(address) & 0xFFFFFFFF) if address in NAT64_PREFIX else None)
        if embedded is not None:
            return _is_public(embedded)
    return address.is_global and not address.is_multicast

