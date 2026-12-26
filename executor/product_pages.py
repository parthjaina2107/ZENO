"""Read two public product pages as inert HTML. No browser session or actions."""
from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPSConnection
from ipaddress import ip_address
import re
import socket
import time
from urllib.parse import urlsplit

import app_access


@dataclass(frozen=True)
class Product:
    url: str
    summary: str
    fingerprint: str


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        fields = dict(attrs)
        name = fields.get("property") or fields.get("name")
        if name in {"og:title", "product:price:amount", "product:price:currency"}:
            self.values.setdefault(name, set()).add(fields.get("content") or "")

    def single(self, key):
        values = self.values.get(key, set())
        if len(values) != 1:
            raise ValueError("Each page needs a single product title, price and currency in its metadata.")
        return values.pop()


def parse(url, body):
    parser = Metadata()
    parser.feed(body.decode("utf-8"))
    parser.close()
    title = " ".join(parser.single("og:title").split())
    price = parser.single("product:price:amount")
    currency = parser.single("product:price:currency")
    if (not 1 <= len(title) <= 180 or not re.fullmatch(r"\d{1,12}(?:\.\d{1,4})?", price, re.ASCII)
            or not re.fullmatch(r"[A-Z]{3}", currency)):
        raise ValueError("This page has incomplete or ambiguous product metadata.")
    return Product(url, f"{title} · {currency} {price}\n{url}", sha256(body).hexdigest())


def destination(url):
    if (not isinstance(url, str) or len(url) > 1000 or not url.isascii()
            or not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[A-Za-z0-9._~/%-]*", url)):
        raise ValueError("Use a public HTTPS product link without credentials, query or fragment.")
    address = urlsplit(url)
    if not address.hostname or not re.fullmatch(r"(?:[a-z0-9-]{1,63}\.)+[a-z]{2,63}", address.hostname):
        raise ValueError("Use a public website name.")
    return address


class PublicConnection(HTTPSConnection):
    def __init__(self, host: str, timeout: float = 6):
        import ssl
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.tls = context
        super().__init__(host, timeout=timeout, context=context)

    def connect(self):
        # Pin the checked address for this connection, preserving hostname verification.
        answers = socket.getaddrinfo(self.host, 443, socket.AF_INET, socket.SOCK_STREAM)
        for answer in answers:
            ip = ip_address(answer[4][0])
            if not ip.is_global or ip.is_multicast or ip.is_reserved:
                raise ValueError("Only public product pages are supported.")
        if not answers:
            raise ValueError("Cannot find that website.")
        with socket.create_connection((str(answers[0][4][0]), 443), timeout=self.timeout) as raw:
            self.sock = self.tls.wrap_socket(raw, server_hostname=self.host)


def fetch(url, cancel):
    address = destination(url)
    if not address.hostname:
        raise ValueError("Missing website name.")
    connection = PublicConnection(address.hostname, timeout=6)
    try:
        connection.request("GET", address.path, headers={"Accept": "text/html", "User-Agent": "ZENO/0.7"})
        page = connection.getresponse()
        if (page.status != 200 or page.headers.get_content_type() != "text/html"
                or page.getheader("Content-Encoding", "identity") != "identity"):
            raise ValueError("Use a direct, public HTML product page without redirects.")
        body = bytearray()
        deadline = time.monotonic() + 12
        while True:
            if cancel.is_set() or time.monotonic() > deadline or len(body) > 2_000_000:
                raise ValueError("Page reading stopped, timed out or exceeded 2 MB.")
            chunk = page.read1(65536)
            if not chunk:
                return parse(url, bytes(body))
            body.extend(chunk)
    except Exception as exc:
        raise ValueError("Unable to verify a product page. Use direct public pages with product metadata.") from exc
    finally:
        connection.close()


def compare(urls, cancel):
    if not isinstance(urls, (list, tuple)) or len(urls) != 2 or urls[0] == urls[1]:
        raise ValueError("Choose two different product links.")
    for url in urls:
        destination(url)
    products = []
    for url in urls:
        if cancel.is_set() or not app_access.allowed("browser"):
            raise ValueError("Check Web browser in App access and retry.")
        products.append(fetch(url, cancel))
    if cancel.is_set() or not app_access.allowed("browser"):
        raise ValueError("Page comparison stopped.")
    return tuple(products)
