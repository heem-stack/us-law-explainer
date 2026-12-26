"""Who is using the review tool, and refusing requests from anyone else.

HTTP Basic login on every route except /healthz. The logged-in name is what
gets recorded as reviewed_by / added_by, so an approval can be traced to an
account instead of whatever someone typed into a text box.

Fails closed: against a real (non-sqlite) database with no REVIEW_USERS the
app refuses to start. A local sqlite file with none configured runs without a
login, as LOCAL_REVIEWER.

Browsers attach Basic credentials to cross-site requests too, so a form on
another website could otherwise submit an approval. Any state-changing request
that a browser marks as coming from another origin is refused.

Guessing is stopped in two ways: against a shared database every password must
be long, and an address that keeps getting it wrong has to wait. The second is
kept in memory, so it covers one running copy of the app.
"""
import base64
import binascii
import hmac
import time
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import PlainTextResponse

from app.config import Settings, settings

LOCAL_REVIEWER = "local-reviewer"
PUBLIC_PATHS = {"/healthz"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

MIN_PASSWORD = 16
MAX_WRONG = 10
WAIT_SECONDS = 15 * 60
MAX_ADDRESSES = 10_000


class AuthConfigurationError(Exception):
    """REVIEW_USERS is missing or malformed. Never includes a password."""


def parse_users(raw: str) -> dict[str, str]:
    users: dict[str, str] = {}
    for position, entry in enumerate((e.strip() for e in raw.split(",")), start=1):
        if not entry:
            continue
        name, separator, password = entry.partition(":")
        name = name.strip()
        if not separator or not name or not password:
            raise AuthConfigurationError(
                f"REVIEW_USERS entry {position} must look like name:password (passwords cannot contain a comma)."
            )
        if name in users:
            raise AuthConfigurationError(f"REVIEW_USERS lists {name!r} more than once.")
        users[name] = password
    return users


def check_configuration(config: Settings = settings) -> None:
    """Called when the app is imported, so a misconfigured deployment never starts."""
    if config.is_sqlite:
        return
    users = parse_users(config.review_users)
    if not users:
        raise AuthConfigurationError(
            "REVIEW_USERS is not set. This tool publishes legal content, so it will not start "
            "against a shared database without a login. Set REVIEW_USERS=name:password."
        )
    short = [name for name, password in users.items() if len(password) < MIN_PASSWORD]
    if short:
        raise AuthConfigurationError(
            f"REVIEW_USERS: the password of {', '.join(short)} is shorter than {MIN_PASSWORD} characters."
        )


class WrongLogins:
    """How often each address got the login wrong, for the last WAIT_SECONDS."""

    def __init__(self) -> None:
        self._seen: dict[str, tuple[int, float]] = {}

    def blocked(self, address: str) -> bool:
        count, until = self._seen.get(address, (0, 0.0))
        return count >= MAX_WRONG and time.monotonic() < until

    def add(self, address: str) -> None:
        now = time.monotonic()
        count, until = self._seen.pop(address, (0, 0.0))
        if len(self._seen) >= MAX_ADDRESSES:
            del self._seen[next(iter(self._seen))]  # the one that has been quiet longest
        self._seen[address] = (count + 1 if now < until else 1, now + WAIT_SECONDS)

    def forget(self, address: str) -> None:
        self._seen.pop(address, None)


wrong_logins = WrongLogins()


def caller(request: Request) -> str:
    """The visitor's address. A hosting proxy puts it in X-Real-IP; without one it is the connection's own."""
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "")


def authenticate(header: str | None, users: dict[str, str]) -> str | None:
    scheme, _, encoded = (header or "").partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        decoded = base64.b64decode(encoded.strip(), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    name, separator, password = decoded.partition(":")
    if not separator:
        return None

    # Compare against every account so timing does not reveal which names exist.
    matched = None
    for known_name, known_password in users.items():
        name_ok = hmac.compare_digest(name.encode(), known_name.encode())
        password_ok = hmac.compare_digest(password.encode(), known_password.encode())
        if name_ok & password_ok:
            matched = known_name
    return matched


def is_cross_origin(request: Request) -> bool:
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site and fetch_site not in {"same-origin", "none"}:
        return True
    origin = request.headers.get("origin")
    if origin is None:
        return False  # not sent by a browser form, so not a forged browser request
    return urlsplit(origin).netloc.lower() != request.headers.get("host", "").lower()


async def require_login(request: Request, call_next):
    if request.url.path in PUBLIC_PATHS:
        return await call_next(request)

    users = parse_users(settings.review_users)
    if users:
        address = caller(request)
        if wrong_logins.blocked(address):
            return PlainTextResponse("Too many wrong logins. Try again in 15 minutes.", status_code=429)
        header = request.headers.get("authorization")
        reviewer = authenticate(header, users)
        if reviewer is None:
            if header:  # a browser's first request has none, and is not a guess
                wrong_logins.add(address)
            return PlainTextResponse(
                "Login required.",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Editorial review", charset="UTF-8"'},
            )
        wrong_logins.forget(address)
    elif settings.is_sqlite:
        reviewer = LOCAL_REVIEWER
    else:
        return PlainTextResponse("Login is not configured.", status_code=503)

    if request.method not in SAFE_METHODS and is_cross_origin(request):
        return PlainTextResponse("This request came from another website and was refused.", status_code=403)

    request.state.reviewer = reviewer
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    return response


def current_reviewer(request: Request) -> str:
    return request.state.reviewer
