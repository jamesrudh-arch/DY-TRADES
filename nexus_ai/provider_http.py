"""Bounded public Binance HTTPS transport; metadata is not independent proof."""
from dataclasses import dataclass
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

MAX_BYTES = 8 * 1024 * 1024

@dataclass(frozen=True)
class ProviderResponse:
    body: bytes
    status: int
    endpoint: str
    content_type: str

class ProviderHTTPError(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__('provider HTTP error')

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch(url: str, host: str, path: str) -> ProviderResponse:
    parts = urlsplit(url)
    if (parts.scheme, parts.netloc, parts.path) != ('https', host, path) or parts.fragment:
        raise ValueError('unsupported provider endpoint')
    # Use system trust roots, block redirects and proxy inheritance. Operators
    # must manage outbound firewall/DNS and independently verify the host.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()), _NoRedirect())
    for attempt in range(3):
        req = urllib.request.Request(url, headers={'User-Agent':'DY-TRADES research', 'Accept':'application/json'})
        try:
            with opener.open(req, timeout=10) as response:
                status = response.status
                if status != 200:
                    raise ProviderHTTPError(status)
                final = urlsplit(response.geturl())
                if (final.scheme, final.netloc, final.path) != (parts.scheme, parts.netloc, parts.path):
                    raise ValueError('provider endpoint changed')
                if response.headers.get('Content-Encoding', 'identity').lower() != 'identity':
                    raise ValueError('unsupported content encoding')
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValueError('provider response exceeds size limit')
                content_type = response.headers.get_content_type()[:100]
                return ProviderResponse(data, status, 'https://' + host + path, content_type)
        except urllib.error.HTTPError as exc:
            if (exc.code == 429 or 500 <= exc.code <= 599) and attempt < 2:
                retry_after = exc.headers.get('Retry-After') if exc.headers else None
                try:
                    delay = float(retry_after) if retry_after is not None else 0.5 * 2**attempt
                except ValueError:
                    raise ProviderHTTPError(exc.code) from exc
                if not 0 <= delay <= 5:
                    raise ProviderHTTPError(exc.code) from exc
                time.sleep(delay)
                continue
            raise ProviderHTTPError(exc.code) from exc
    raise RuntimeError('unreachable')


def fetch_binance(url: str) -> ProviderResponse:
    return _fetch(url, 'api.binance.com', '/api/v3/klines')


def fetch_kraken(url: str) -> ProviderResponse:
    return _fetch(url, 'api.kraken.com', '/0/public/OHLC')
