import ipaddress
import socket
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin, urlsplit

import requests
from urllib3.exceptions import LocationParseError
from urllib3.util import parse_url

MAXIMUM_BYTES = 50 * 1024 * 1024
TIMEOUT_SECONDS = 30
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


class HttpWebSource:
    def __init__(self, resolve: Callable[[str], Sequence[str]] = _addresses_of) -> None:
        self._resolve = resolve
        self._session = requests.Session()
        self._session.trust_env = False

    def fetch(self, url: str) -> WebPage:
        for _ in range(MAXIMUM_REDIRECTS + 1):
            request = self._checked_request(url)
            with self._send(request) as response:
                location = response.headers.get("Location")
                if response.status_code in REDIRECT_STATUSES and location:
                    url = urljoin(request.url, location)
                    continue
                if response.status_code >= 400:
                    raise WebUnavailable(f"the site answered {response.status_code}")
                return WebPage(request.url, response.headers.get("Content-Type", ""), _body(response))
        raise WebUnavailable("the page redirects too many times")

    def _checked_request(self, url: str) -> requests.PreparedRequest:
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
        if not all(_is_public(address) for address in self._addresses(host)):
            raise WebUnavailable(f"{host} is not a public internet address")
        return request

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

    def _send(self, request: requests.PreparedRequest) -> requests.Response:
        try:
            return self._session.send(request, timeout=TIMEOUT_SECONDS, allow_redirects=False, stream=True)
        except requests.Timeout:
            raise WebUnavailable("the site did not answer in time") from None
        except requests.RequestException:
            raise WebUnavailable("the site could not be reached") from None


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


def _body(response: requests.Response) -> bytes:
    body = bytearray()
    try:
        for chunk in response.iter_content(CHUNK_BYTES):
            body.extend(chunk)
            if len(body) > MAXIMUM_BYTES:
                raise WebUnavailable("the page is too large to save")
    except requests.Timeout:
        raise WebUnavailable("the site did not answer in time") from None
    except requests.RequestException:
        raise WebUnavailable("the site could not be reached") from None
    return bytes(body)
