import asyncio
import logging
import time
from collections.abc import AsyncIterator

from core.availability import CheckResult, check_username


async def run_monitor(
    username: str, interval_seconds: int, logger: logging.Logger
) -> AsyncIterator[tuple[CheckResult | None, int, float]]:
    """Yield each check and countdown updates until the consumer cancels."""
    total_checks = 0
    while True:
        result = await check_username(username)
        total_checks += 1
        logger.info(
            "username=%s result=%s request=%s message=%s",
            result.username,
            result.status,
            result.request_status,
            result.message,
        )
        delay = interval_seconds
        if result.status == "RATE LIMITED" and result.retry_after is not None:
            delay = max(delay, result.retry_after)
        next_check = time.monotonic() + delay
        yield result, total_checks, next_check

        while True:
            remaining = max(0, int(next_check - time.monotonic() + 0.999))
            yield None, total_checks, next_check
            if remaining == 0:
                break
            await asyncio.sleep(min(1, remaining))
