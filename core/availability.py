import asyncio
import json
import socket
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API_URL = "https://api.mojang.com/users/profiles/minecraft/"
REQUEST_TIMEOUT = 10


@dataclass(frozen=True)
class CheckResult:
    username: str
    status: str
    request_status: str
    message: str
    checked_at: datetime
    retry_after: int | None = None


def _retry_after_seconds(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return max(0, int(value))
    except ValueError:
        try:
            return max(
                0,
                int((parsedate_to_datetime(value) - datetime.now().astimezone()).total_seconds()),
            )
        except (TypeError, ValueError, OverflowError):
            return None


def _lookup(username: str) -> CheckResult:
    checked_at = datetime.now().astimezone()
    request = Request(
        API_URL + quote(username, safe=""),
        headers={"User-Agent": "MinecraftNameSniper/1.0"},
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            body = response.read()
            if response.status == 200:
                try:
                    payload = json.loads(body)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    return CheckResult(
                        username, "ERROR", "HTTP 200", "The API returned invalid data.",
                        checked_at,
                    )
                if isinstance(payload, dict) and payload.get("id"):
                    return CheckResult(
                        username,
                        "PROFILE FOUND",
                        f"HTTP {response.status}",
                        "An existing Minecraft profile uses this name.",
                        checked_at,
                    )
                return CheckResult(
                    username, "ERROR", "HTTP 200", "The API response was unexpected.",
                    checked_at,
                )
            if response.status in (204, 404):
                return CheckResult(
                    username,
                    "NOT FOUND",
                    f"HTTP {response.status}",
                    "No profile was returned; availability is not confirmed.",
                    checked_at,
                )
            return CheckResult(
                username, "ERROR", f"HTTP {response.status}",
                "The profile service returned an unexpected response.", checked_at,
            )
    except HTTPError as error:
        if error.code == 429:
            return CheckResult(
                username,
                "RATE LIMITED",
                "HTTP 429",
                "The service asked this client to slow down.",
                checked_at,
                _retry_after_seconds(
                    error.headers.get("Retry-After") if error.headers else None
                ),
            )
        if error.code in (204, 404):
            return CheckResult(
                username, "NOT FOUND", f"HTTP {error.code}",
                "No profile was returned; availability is not confirmed.", checked_at,
            )
        return CheckResult(
            username, "API ERROR", f"HTTP {error.code}",
            f"The profile service returned HTTP {error.code}.", checked_at,
        )
    except (TimeoutError, socket.timeout):
        return CheckResult(
            username, "TIMEOUT", "TIMEOUT", "The request timed out.", checked_at
        )
    except URLError as error:
        reason = error.reason
        if isinstance(reason, (TimeoutError, socket.timeout)):
            status, message = "TIMEOUT", "The request timed out."
        else:
            status, message = "CONNECTION ERROR", "Could not connect to the profile service."
        return CheckResult(username, status, "CONNECTION ERROR", message, checked_at)
    except OSError:
        return CheckResult(
            username, "CONNECTION ERROR", "CONNECTION ERROR",
            "Could not connect to the profile service.", checked_at,
        )


async def check_username(username: str) -> CheckResult:
    """Look up a profile without claiming that a missing profile is available."""
    return await asyncio.to_thread(_lookup, username)
