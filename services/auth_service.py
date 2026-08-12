"""
Simulated authentication & authorization.

In a real system this would be replaced by an identity provider
(OIDC/SAML) issuing signed JWTs, validated on every request, with
row-level authorization checks in the database layer. Here we
simulate it with a simple in-memory bearer token -> employee_id map,
which is enough to demonstrate the access-control boundary the
assignment asks for.
"""
import secrets
from datetime import datetime, timedelta

# token -> {"employee_id": str, "expires_at": datetime}
_SESSIONS = {}

SESSION_TTL_MINUTES = 60


class AuthError(Exception):
    """Raised on invalid/expired/missing credentials."""


def login(employee_id: str, known_employee_ids) -> str:
    """Mock login: in production this verifies a password/SSO assertion.
    Here we just check the employee_id exists and issue a token."""
    if employee_id not in known_employee_ids:
        raise AuthError(f"Unknown employee_id: {employee_id}")

    token = secrets.token_hex(16)
    _SESSIONS[token] = {
        "employee_id": employee_id,
        "expires_at": datetime.utcnow() + timedelta(minutes=SESSION_TTL_MINUTES),
    }
    return token


def resolve_employee_id(auth_header: str) -> str:
    """Given an 'Authorization: Bearer <token>' header value, return the
    owning employee_id, or raise AuthError. This is the single choke
    point every data-access function must go through -- it's what
    prevents cross-user data leakage."""
    if not auth_header or not auth_header.startswith("Bearer "):
        raise AuthError("Missing or malformed Authorization header")

    token = auth_header.split(" ", 1)[1].strip()
    session = _SESSIONS.get(token)
    if not session:
        raise AuthError("Invalid or expired session token")

    if datetime.utcnow() > session["expires_at"]:
        del _SESSIONS[token]
        raise AuthError("Session expired, please log in again")

    return session["employee_id"]


def assert_owns(resource_employee_id: str, requesting_employee_id: str) -> None:
    """Explicit ownership check to call before returning ANY payroll or
    document data. Fail closed."""
    if resource_employee_id != requesting_employee_id:
        raise AuthError("Access denied: this record does not belong to you")
