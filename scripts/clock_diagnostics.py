"""Coarse, unauthenticated time diagnostics; never grants trading authority.

Date headers may be cached and a server's clock may be wrong. This tool cannot
establish trusted time or independence. Only fixed HTTPS endpoints are used.
"""
import json
import ssl
import time
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

SOURCES = (('github', 'https://api.github.com/'), ('pypi', 'https://pypi.org/'),
           ('npm', 'https://registry.npmjs.org/'))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def measure(name, url, *, opener=None, clock=None, monotonic=None):
    clock = clock or (lambda: datetime.now(timezone.utc))
    monotonic = monotonic or time.monotonic
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
    start, tick = clock(), monotonic()
    result = {'source': name, 'endpoint': url, 'start_utc': start.isoformat(),
              'status': 'UNAVAILABLE'}
    try:
        request = urllib.request.Request(url, method='HEAD', headers={'Cache-Control': 'no-cache',
                                          'User-Agent': 'DY-TRADES-clock-diagnostic'})
        with opener.open(request, timeout=8) as response:
            end, elapsed = clock(), monotonic() - tick
            if response.status != 200 or response.geturl() != url:
                raise ValueError('unexpected response')
            header = response.headers.get('Date')
            remote = parsedate_to_datetime(header)
            if remote.tzinfo is None or remote.utcoffset() is None:
                raise ValueError('date lacks timezone')
            remote = remote.astimezone(timezone.utc)
            result.update(status='OBSERVED_UNTRUSTED', response_status=response.status,
                end_utc=end.isoformat(), elapsed_seconds=round(elapsed, 6),
                date_header=header, age_header=response.headers.get('Age'),
                cache_control=response.headers.get('Cache-Control'),
                date_minus_local_end_seconds=round((remote-end).total_seconds(), 6))
    except Exception as exc:
        # Never log exception strings, which can contain URLs, headers or secrets.
        result['error_class'] = type(exc).__name__
        result['end_utc'] = clock().isoformat()
    return result


def main():
    report = {'schema': 'dy-clock-diagnostics@1', 'generated_at_utc': datetime.now(timezone.utc).isoformat(),
              'samples': [measure(name, url) for name, url in SOURCES],
              'local_synchronization': 'NOT_CHECKED', 'trusted_time_verified': False,
              'note': 'HTTPS Date headers are coarse, may be cached, and are not authenticated time synchronization. No safety or acceptance decision follows from this diagnostic.'}
    print(json.dumps(report, indent=2))
    return 0 if all(x['status'] == 'OBSERVED_UNTRUSTED' for x in report['samples']) else 1

if __name__ == '__main__':
    raise SystemExit(main())
