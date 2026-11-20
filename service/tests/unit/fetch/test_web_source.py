import socket

import pytest
import requests
import responses

from research_data.fetch import web_source
from research_data.fetch.web_source import HttpWebSource, WebPage, WebUnavailable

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
])
def test_an_address_on_this_machine_or_a_private_network_is_refused(source, url):
    with pytest.raises(WebUnavailable, match="is not a public internet address"):
        source.fetch(url)
    assert len(responses.calls) == 0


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
