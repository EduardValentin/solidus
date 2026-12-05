import socket
import threading
import time

import pytest
import requests
import responses
import urllib3.connection
import urllib3.util.connection

from solidus.sources.web import source as web_source
from solidus.sources.web.source import HttpWebSource
from solidus.collection.ports.sources import WebPage, WebUnavailable

pytestmark = pytest.mark.usefixtures("mocked_network")

URL = "https://investor.example.com/q4-call"
PAGE = b"<html><body><p>Our quarter went well.</p></body></html>"
HOSTS = {
    "investor.example.com": ["93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"],
    "cdn.example.com": ["151.101.1.1"],
    "localhost": ["127.0.0.1", "::1"],
    "internal.example.com": ["10.0.0.5"],
    "mixed.example.com": ["93.184.216.34", "192.168.1.10"],
    "mapped.example.com": ["::ffff:127.0.0.1"],
    "nat64.example.com": ["64:ff9b::a00:5"],
    "nowhere.example.com": [],
}


def resolve(host):
    if host not in HOSTS:
        raise socket.gaierror(socket.EAI_NONAME, "unknown host")
    return HOSTS[host]


@pytest.fixture
def source():
    return HttpWebSource(resolve)


def test_a_public_page_is_fetched_with_the_service_user_agent(source, monkeypatch):
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Jane Analyst jane@example.com")
    responses.get(URL, body=PAGE, content_type="text/html; charset=utf-8")
    assert source.fetch(URL) == WebPage(URL, "text/html; charset=utf-8", PAGE)
    request = responses.calls[0].request
    assert request.headers["User-Agent"] == "research-data"
    assert not any("jane@example.com" in value for value in request.headers.values())
    assert request.req_kwargs["timeout"] == 30


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/",
    "http://10.0.0.5/admin",
    "http://169.254.169.254/latest/meta-data/",
    "http://[::1]:8321/health",
    "http://localhost:8321/health",
    "http://internal.example.com/",
    "http://mixed.example.com/",
    "http://mapped.example.com/",
    "http://[::ffff:10.0.0.5]/",
    "http://nat64.example.com/",
    "http://0.0.0.0/",
    "http://224.0.1.1/",
    "http://[ff0e::1]/",
    "http://240.0.0.1/",
    "http://100.64.0.1/",
    "http://127.0.0.1\\@investor.example.com/",
    "HTTP://LOCALHOST/",
    "http://[::7f00:1]/",
    "http://[::ffff:0:a00:5]/",
    "http://[fec0::1]/",
    "http://[5f00::1]/",
    "http://[2002:7f00:1::1]/",
    "http://[2001:0:4136:e378:8000:63bf:3fff:fdd2]/",
    "http://[64:ff9b::5db8:d822]/",
    "http://[::5db8:d822]/",
    "http://[::ffff:0:5db8:d822]/",
])
def test_an_address_on_this_machine_or_a_private_network_is_refused(source, url):
    with pytest.raises(WebUnavailable, match="is not a public internet address"):
        source.fetch(url)
    assert len(responses.calls) == 0



def test_an_ipv4_mapped_address_is_judged_by_the_ipv4_address_it_maps():
    url = "https://mapped.example.org/q4-call"
    responses.get(url, body=PAGE)
    assert HttpWebSource(lambda host: ["::ffff:93.184.216.34"]).fetch(url).content == PAGE
    with pytest.raises(WebUnavailable, match="is not a public internet address"):
        HttpWebSource(lambda host: ["::ffff:127.0.0.1"]).fetch(url)

def test_the_default_resolver_refuses_this_machine():
    with pytest.raises(WebUnavailable, match="localhost is not a public internet address"):
        HttpWebSource().fetch("http://localhost:8321/health")
    assert len(responses.calls) == 0


@pytest.mark.parametrize("url", ["http://nowhere.example.com/", "http://unknown.example.com/"])
def test_a_host_that_does_not_resolve_is_refused(source, url):
    with pytest.raises(WebUnavailable, match="could not be resolved"):
        source.fetch(url)


@pytest.mark.parametrize("location", [
    "http://169.254.169.254/latest/meta-data/", "http://localhost/", "file:///etc/passwd"])
def test_a_redirect_to_a_private_address_is_refused(source, location):
    responses.get(URL, status=302, headers={"Location": location})
    with pytest.raises(WebUnavailable):
        source.fetch(URL)
    assert [call.request.url for call in responses.calls] == [URL]


def test_a_redirect_to_a_public_page_is_followed_by_hand(source):
    responses.get(URL, status=301, headers={"Location": "/transcripts/q4"})
    responses.get("https://investor.example.com/transcripts/q4", status=302,
                  headers={"Location": "https://cdn.example.com/q4.html"})
    responses.get("https://cdn.example.com/q4.html", body=PAGE, content_type="text/html")
    assert source.fetch(URL) == WebPage("https://cdn.example.com/q4.html", "text/html", PAGE)
    assert [call.request.url for call in responses.calls] == [
        URL, "https://investor.example.com/transcripts/q4", "https://cdn.example.com/q4.html"]


def test_more_than_five_redirects_are_refused(source):
    for hop in range(6):
        responses.get(f"{URL}/{hop}", status=302, headers={"Location": f"{URL}/{hop + 1}"})
    responses.get(f"{URL}/6", body=PAGE)
    with pytest.raises(WebUnavailable, match="redirects too many times"):
        source.fetch(f"{URL}/0")
    assert len(responses.calls) == 6


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://investor.example.com/call.txt", "gopher://investor.example.com/", "q4-call",
    "javascript:alert(1)"])
def test_a_scheme_other_than_http_is_refused(source, url):
    with pytest.raises(WebUnavailable, match="only http and https addresses can be fetched"):
        source.fetch(url)
    assert len(responses.calls) == 0


@pytest.mark.parametrize("url", [
    "https://user:secret@investor.example.com/q4-call", "https://user@investor.example.com/q4-call"])
def test_an_address_with_a_user_name_or_password_is_refused(source, url):
    with pytest.raises(WebUnavailable, match="an address with a user name or password is refused"):
        source.fetch(url)
    assert len(responses.calls) == 0


def test_a_response_over_the_size_limit_is_refused(source, monkeypatch):
    monkeypatch.setattr(web_source, "MAXIMUM_BYTES", 10)
    responses.get(URL, body=b"0123456789")
    assert source.fetch(URL).content == b"0123456789"
    responses.replace(responses.GET, URL, body=b"0123456789!")
    with pytest.raises(WebUnavailable, match="the page is too large to save"):
        source.fetch(URL)


@pytest.mark.parametrize("answer, reason", [
    ({"status": 403}, "the site answered 403"),
    ({"status": 404}, "the site answered 404"),
    ({"status": 500}, "the site answered 500"),
    ({"body": requests.Timeout()}, "the site did not answer in time"),
    ({"body": requests.ConnectionError()}, "the site could not be reached"),
])
def test_a_failed_request_gives_a_plain_reason(source, answer, reason):
    responses.get(URL, **answer)
    with pytest.raises(WebUnavailable) as refusal:
        source.fetch(URL)
    assert str(refusal.value) == reason


class RebindingResolver:
    def __init__(self):
        self.calls = []

    def __call__(self, host):
        self.calls.append(host)
        return ["93.184.216.34"] if len(self.calls) == 1 else ["127.0.0.1"]


@pytest.fixture
def connections(monkeypatch):
    dialled, tls_names, sockets = [], [], []

    def create_connection(address, *args, **kwargs):
        dialled.append(address)
        sockets.extend(socket.socketpair())
        return sockets[-2]

    def ssl_wrap_socket(sock, *args, server_hostname=None, **kwargs):
        tls_names.append(server_hostname)
        sock.close()
        raise OSError("no network in unit tests")

    monkeypatch.setattr(urllib3.util.connection, "create_connection", create_connection)
    monkeypatch.setattr(urllib3.connection, "ssl_wrap_socket", ssl_wrap_socket)
    yield dialled, tls_names
    for end in sockets:
        end.close()


def test_the_connection_goes_to_the_address_that_was_checked_and_tls_keeps_the_host_name(connections):
    dialled, tls_names = connections
    responses.add_passthru("https://rebind.example.com")
    resolver = RebindingResolver()
    with pytest.raises(WebUnavailable, match="the site could not be reached"):
        HttpWebSource(resolver).fetch("https://rebind.example.com/q4-call")
    assert dialled == [("93.184.216.34", 443)]
    assert tls_names == ["rebind.example.com"]
    assert resolver.calls == ["rebind.example.com"]



def test_a_plain_http_request_names_the_host_while_going_to_the_checked_address(monkeypatch):
    service_end, site_end = socket.socketpair()
    site_end.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\n\r\n%s" % (
        len(PAGE), PAGE))
    dialled = []

    def create_connection(address, *args, **kwargs):
        dialled.append(address)
        return service_end

    monkeypatch.setattr(urllib3.util.connection, "create_connection", create_connection)
    responses.add_passthru("http://rebind.example.com")
    page = HttpWebSource(RebindingResolver()).fetch("http://rebind.example.com/q4-call")
    with site_end, service_end:
        request = site_end.recv(65536)
    assert page == WebPage("http://rebind.example.com/q4-call", "text/html", PAGE)
    assert dialled == [("93.184.216.34", 80)]
    assert b"\r\nHost: rebind.example.com\r\n" in request

class SteppingClock:
    def __init__(self, step):
        self.now = 0.0
        self.step = step

    def __call__(self):
        self.now += self.step
        return self.now


def test_a_body_that_trickles_past_the_overall_limit_is_refused():
    responses.get(URL, body=b"x" * (web_source.CHUNK_BYTES * 4))
    with pytest.raises(WebUnavailable) as refusal:
        HttpWebSource(resolve, clock=SteppingClock(web_source.TOTAL_SECONDS / 3)).fetch(URL)
    assert str(refusal.value) == "the page took too long to answer"


def test_redirects_count_toward_the_overall_limit():
    for hop in range(5):
        responses.get(f"{URL}/{hop}", status=302, headers={"Location": f"{URL}/{hop + 1}"})
    responses.get(f"{URL}/5", body=PAGE)
    with pytest.raises(WebUnavailable, match="the page took too long to answer"):
        HttpWebSource(resolve, clock=SteppingClock(web_source.TOTAL_SECONDS / 4)).fetch(f"{URL}/0")
    assert len(responses.calls) < 6


def test_each_request_waits_no_longer_than_the_time_left():
    responses.get(URL, body=PAGE)
    started, later = 0.0, web_source.TOTAL_SECONDS - 10
    times = iter([started, later])
    HttpWebSource(resolve, clock=lambda: next(times, later)).fetch(URL)
    assert responses.calls[0].request.req_kwargs["timeout"] == 10


TICK_SECONDS = 0.05
TRICKLE_LIMIT_SECONDS = 0.5


@pytest.fixture
def trickling_site(monkeypatch):
    monkeypatch.setattr(web_source, "TOTAL_SECONDS", TRICKLE_LIMIT_SECONDS)
    service_end, site_end = socket.socketpair()
    stop = threading.Event()
    threads = []

    def serve(opening: bytes) -> None:
        try:
            site_end.sendall(opening)
            for _ in range(80):
                if stop.wait(TICK_SECONDS):
                    return
                site_end.sendall(b"a")
        except OSError:
            pass

    def create_connection(address, *args, **kwargs):
        return service_end

    def start(opening: bytes) -> None:
        monkeypatch.setattr(urllib3.util.connection, "create_connection", create_connection)
        responses.add_passthru("http://rebind.example.com")
        threads.append(threading.Thread(target=serve, args=(opening,), daemon=True))
        threads[-1].start()

    yield start
    stop.set()
    for thread in threads:
        thread.join(timeout=5)
    service_end.close()
    site_end.close()


@pytest.mark.parametrize("opening", [
    b"HTTP/1.1 200 OK\r\nX-Trickle: ",
    b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 10000\r\n\r\n",
], ids=["headers", "body"])
def test_a_site_that_trickles_bytes_is_cut_off_at_the_overall_limit(trickling_site, opening):
    trickling_site(opening)
    started = time.monotonic()
    with pytest.raises(WebUnavailable) as refusal:
        HttpWebSource(RebindingResolver()).fetch("http://rebind.example.com/q4-call")
    assert str(refusal.value) == "the page took too long to answer"
    assert time.monotonic() - started < TRICKLE_LIMIT_SECONDS + 1.0
