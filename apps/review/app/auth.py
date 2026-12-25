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
"""
import base64
import binascii
import hmac
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import PlainTextResponse

from app.config import Settings, settings

LOCAL_REVIEWER = "local-reviewer"
PUBLIC_PATHS = {"/healthz"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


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
    if not parse_users(config.review_users) and not config.is_sqlite:
        raise AuthConfigurationError(
            "REVIEW_USERS is not set. This tool publishes legal content, so it will not start "
            "against a shared database without a login. Set REVIEW_USERS=name:password."
        )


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
        reviewer = authenticate(request.headers.get("authorization"), users)
        if reviewer is None:
            return PlainTextResponse(
                "Login required.",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Editorial review", charset="UTF-8"'},
            )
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
