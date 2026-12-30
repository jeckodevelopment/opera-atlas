"""Opt-in official page retrieval honoring explicit robots prohibitions and bounded HTTP.

No scheduling, no recursive crawling, no storage of copyrighted HTML by default.
"""
from __future__ import annotations

import hashlib
import socket
import ssl
import shutil
import subprocess
import sqlite3
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser

MAX_BYTES = 2_000_000
# The official Camogli season page embeds a large event calendar.
LARGE_INDEX_LIMITS = {
    **{"https://santacecilia.it/concerti/calendario-concerti/?more=1&pg=" + str(page): 8_000_000
       for page in range(2, 17)},
    "https://www.teatrosocialecamogli.it/programma-stagione/": 3_000_000,
}
# The municipality redirects /robots.txt to its language-scoped file.
# Fetch that exact, same-origin REP document directly. Other redirects stay blocked.
ROBOTS_LOCATIONS = {
    "https://www.comune.luni.sp.it/": "https://www.comune.luni.sp.it/it-it/robots.txt",
    "https://www.comune.rho.mi.it/": "https://www.comune.rho.mi.it/it-it/robots.txt",
}
USER_AGENT = "OperaAtlasResearch/0.1 (+https://github.com/jeckodevelopment/opera-atlas)"
TIMEOUT = 12


class AccessDenied(ValueError):
    pass


class FetchUnavailable(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None,
                 category: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.category = category


@dataclass(frozen=True)
class FetchResult:
    url: str
    html: str
    sha256: str
    byte_count: int


def _network_failure_category(exc: BaseException) -> str:
    """Return a bounded diagnostic without exposing URLs or remote messages."""
    cause = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(cause, socket.gaierror):
        return "dns_error"
    if isinstance(cause, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(cause, ssl.SSLError):
        return "tls_error"
    return "connection_error"


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AccessDenied("redirect blocked; verify destination explicitly")


def _official_target(url: str, official_url: str) -> None:
    target = urlsplit(url)
    official = urlsplit(official_url)
    if (target.scheme != "https" or official.scheme != "https"
            or target.username or target.password
            or target.port is not None
            or target.hostname != official.hostname
            or not target.hostname):
        raise AccessDenied("HTTPS URL must have exactly the approved official hostname")


# These institutional sites have returned chains accepted by the system curl
# trust store but not by Python's OpenSSL. Keep the fallback narrowly scoped.
SYSTEM_TLS_HOSTS = frozenset({"www.basilicataturistica.it", "www.comune.luni.sp.it"})


def _certificate_failure(exc):
    cause = exc.reason if isinstance(exc, URLError) else exc
    return isinstance(cause, ssl.SSLCertVerificationError)


def _system_tls_fetch(url, limit):
    """Use curl's verified system trust store, without redirects or user config."""
    target = urlsplit(url)
    if (target.scheme != "https" or target.hostname not in SYSTEM_TLS_HOSTS
            or target.username or target.password or target.port is not None
            or not shutil.which("curl")):
        raise FetchUnavailable("page unavailable", category="tls_error")
    command = [
        "curl", "-q", "--silent", "--show-error", "--no-location",
        "--proto", "=https", "--max-redirs", "0", "--max-time", str(TIMEOUT),
        "--max-filesize", str(limit), "--user-agent", USER_AGENT,
        "--header", "Accept: text/html", "--write-out",
        "%{stderr}%{http_code}\n%{content_type}", "--", url,
    ]
    try:
        result = subprocess.run(command, capture_output=True, timeout=TIMEOUT + 3,
                                check=False)
    except subprocess.TimeoutExpired as exc:
        raise FetchUnavailable("page unavailable", category="timeout") from exc
    except OSError as exc:
        raise FetchUnavailable("page unavailable", category="connection_error") from exc
    if result.returncode:
        # curl uses distinct exit codes for timeouts, DNS and TLS failures.
        category = {28: "timeout", 5: "connection_error", 6: "connection_error",
                    7: "connection_error", 18: "connection_error",
                    52: "connection_error", 55: "connection_error",
                    56: "connection_error", 35: "tls_error",
                    51: "tls_error", 60: "tls_error"}.get(
                        result.returncode, "connection_error")
        raise FetchUnavailable("page unavailable", category=category)
    metadata = result.stderr.decode("utf-8", errors="replace").split("\n", 1)
    if len(metadata) != 2 or not metadata[0].isdigit():
        raise FetchUnavailable("page unavailable", category="http_status")
    status = int(metadata[0])
    if status not in (200, 202):
        raise FetchUnavailable("page unavailable", status_code=status, category="http_status")
    if len(result.stdout) > limit:
        raise FetchUnavailable("HTML response too large", category="response_too_large")
    return result.stdout, metadata[1].lower()


class RobotsPolicyCache:
    """One robots observation per approved source in an acquisition scan.

    Remember parsed policies or confirmed absence (HTTP 404/410); never
    remember temporary failures, incomplete or malformed responses. The next
    acquisition starts with a new cache. Only policy decisions are retained,
    never response bodies, and each target is independently evaluated.
    """
    def __init__(self):
        self._entries = {}
        self._restricted = set()
        self._denied = set()
        self.reused = 0

    def get(self, key):
        parser = None if key in self._restricted else self._entries.get(key)
        if parser is not None:
            self.reused += 1
        return parser

    def remember(self, key, parser):
        if key not in self._restricted:
            self._entries[key] = parser

    def restrict(self, key, *urls):
        """One applicable denial switches the rest of the source to per-page checks."""
        self._entries.pop(key, None)
        self._restricted.add(key)
        for url in urls:
            self._denied.add((key, url))

    def previously_denied(self, key, *urls):
        return any((key, url) in self._denied for url in urls)

    def remember_absence(self, key):
        parser = RobotFileParser()
        parser.allow_all = True
        self.remember(key, parser)
        return parser


def _valid_robots_observation(raw):
    # A successfully read empty/comment-only file has no restrictions.
    # HTML placeholders, undecodable or unstructured content are not a
    # confirmed policy and must be requested again on the next page.
    if raw is None or "\ufffd" in raw or "<" in raw or "\x00" in raw:
        return False
    group = False
    for line in raw.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            return False
        key_name, value = (part.strip() for part in line.split(":", 1))
        key_name = key_name.lower()
        if not key_name or not all(c.isascii() and (c.isalnum() or c in "_-") for c in key_name):
            return False
        if key_name == "user-agent":
            if not value:
                return False
            group = True
        elif key_name in ("allow", "disallow") and not group:
            return False
    return True



def fetch_official_html(
    conn: sqlite3.Connection, *,
    source_id: int, url: str, network_enabled: bool = False,
    opener=None, robots_cache: RobotsPolicyCache | None = None,
) -> FetchResult:
    """Fetch one explicitly selected official URL, honoring explicit robots disallow.

    Unavailable, absent or malformed robots.txt is not a Disallow directive.
    User must opt in; no retry or follow links. Source and destination HTTP
    controls remain independent; a blocked destination stays blocked.
    """
    if not network_enabled:
        raise AccessDenied("network disabled unless explicitly enabled")
    source = conn.execute(
        "SELECT official_url,access_status FROM sources WHERE id=?", (source_id,)
    ).fetchone()
    if source is None or source["access_status"] != "approved":
        raise AccessDenied("source must be approved in SQLite")
    _official_target(url, source["official_url"])
    from opera_atlas.rovigo_public_calendar import transport_url
    representation = transport_url(url)
    target_url = representation or url
    _official_target(target_url, source["official_url"])
    client = opener or build_opener(_NoRedirects())
    origin = source["official_url"].rstrip("/") + "/"
    robots_url = ROBOTS_LOCATIONS.get(origin, urljoin(origin, "robots.txt"))
    _official_target(robots_url, origin)
    # Atlas policy: only an *explicit applicable* robots.txt Disallow stops
    # acquisition. A missing/unreachable file is not such a directive.
    # Never override a destination's HTTP denial or follow redirects.
    policy_key = (source_id, source["official_url"], robots_url)
    if robots_cache is not None and robots_cache.previously_denied(policy_key, url, target_url):
        raise AccessDenied("robots.txt denies access")
    parser = robots_cache.get(policy_key) if robots_cache is not None else None
    if parser is None:
        robots = None
        absent = False
        try:
            with client.open(Request(robots_url, headers={"User-Agent": USER_AGENT}),
                             timeout=TIMEOUT) as response:
                if response.status == 200:
                    raw_robots = response.read(256_001)
                    if len(raw_robots) <= 256_000:
                        robots = raw_robots.decode("utf-8", errors="replace")
                elif response.status in (404, 410):
                    absent = True
        except (HTTPError, URLError, OSError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and exc.code in (404, 410):
                absent = True
            elif (opener is None and _certificate_failure(exc)
                    and urlsplit(robots_url).hostname in SYSTEM_TLS_HOSTS):
                try:
                    raw_robots, _ = _system_tls_fetch(robots_url, 256_000)
                    robots = raw_robots.decode("utf-8", errors="replace")
                except FetchUnavailable as failure:
                    absent = failure.status_code in (404, 410)
            # Other failures provide no explicit Disallow and are not retained;
            # the next approved destination will try robots again.
        if absent and robots_cache is not None:
            parser = robots_cache.remember_absence(policy_key)
        elif robots is not None:
            rules = robots.splitlines()
            if any(line.strip().casefold().startswith("user-agent:") for line in rules):
                parser = RobotFileParser()
                parser.parse(rules)
            if robots_cache is not None and _valid_robots_observation(robots):
                if parser is None:
                    # Valid empty/comments-only or sitemap-only file.
                    parser = robots_cache.remember_absence(policy_key)
                else:
                    robots_cache.remember(policy_key, parser)
    if parser is not None and (not parser.can_fetch(USER_AGENT, url)
                               or not parser.can_fetch(USER_AGENT, target_url)):
        if robots_cache is not None:
            robots_cache.restrict(policy_key, url, target_url)
        raise AccessDenied("robots.txt denies access")
    # A transient connection failure or server-side 5xx may be retried once.
    # Do not retry 401/403/429, redirects, robots denial, invalid content or
    # any other policy/validation failure. Each attempt remains time-bounded.
    from opera_atlas.catania_season_brochure import brochure_url, extract_pdf_text
    is_pdf = brochure_url(url)
    expected_type = "application/pdf" if is_pdf else ("application/json" if representation else "text/html")
    max_bytes = 12_000_000 if is_pdf else LARGE_INDEX_LIMITS.get(url, MAX_BYTES)
    for attempt in range(2):
        try:
            with client.open(Request(target_url, headers={
                "User-Agent": USER_AGENT, "Accept": expected_type
            }), timeout=TIMEOUT) as response:
                # Some approved official pages answer 202 while still
                # returning their complete HTML representation. Let the
                # source-specific parser validate that representation before
                # marking the source scan successful.
                if response.status not in (200, 202):
                    raise FetchUnavailable("unexpected HTTP status",
                                           status_code=response.status, category="http_status")
                content_type = response.headers.get("Content-Type", "").lower()
                if expected_type not in content_type:
                    raise FetchUnavailable("not an HTML page",
                                           status_code=(response.status
                                                        if response.status != 200
                                                        else None), category="non_html")
                body = response.read(max_bytes + 1)
                if len(body) > max_bytes:
                    raise FetchUnavailable("HTML response too large", category="response_too_large")
            break
        except HTTPError as exc:
            if representation and exc.code in (401,403,429):
                raise AccessDenied("Rovigo public source access denied or rate limited") from exc
            if attempt == 0 and 500 <= exc.code <= 599:
                continue
            raise FetchUnavailable("page unavailable", status_code=exc.code,
                                   category="http_status") from exc
        except (URLError, OSError, TimeoutError) as exc:
            if (opener is None and _certificate_failure(exc)
                    and urlsplit(url).hostname in SYSTEM_TLS_HOSTS):
                body, content_type = _system_tls_fetch(url, max_bytes)
                if "text/html" not in content_type:
                    raise FetchUnavailable("not an HTML page", category="non_html")
                break
            if attempt == 0:
                continue
            raise FetchUnavailable("page unavailable",
                                   category=_network_failure_category(exc)) from exc
    if is_pdf:
        try: text = extract_pdf_text(body)
        except (ValueError, UnicodeError) as exc:
            raise FetchUnavailable("invalid official PDF document", category="invalid_pdf") from exc
    else:
        text = body.decode("utf-8", errors="replace")
    return FetchResult(url, text, hashlib.sha256(body).hexdigest(), len(body))


def scoped_robots_fetcher(fetcher=fetch_official_html):
    """Bind the same policy rules to one acquisition, preserving injected adapters."""
    if fetcher is not fetch_official_html:
        return fetcher
    from functools import partial
    return partial(fetcher, robots_cache=RobotsPolicyCache())


def record_source_check(
    conn: sqlite3.Connection, *, source_id: int, url: str,
    outcome: str, status_code: int | None = None,
    content_sha256: str | None = None, byte_count: int | None = None,
    observed_count: int | None = None, message: str | None = None,
) -> int:
    """Store operational metadata only; never a full page or credentials."""
    cur = conn.execute(
        """INSERT INTO source_checks
           (source_id,url,outcome,status_code,content_sha256,bytes_received,
            observed_count,message) VALUES (?,?,?,?,?,?,?,?)""",
        (source_id,url,outcome,status_code,content_sha256,byte_count,
         observed_count,(message or "")[:250]),
    )
    return int(cur.lastrowid)
