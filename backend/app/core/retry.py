import asyncio
import functools
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


def retry(
    max_attempts: int = 3,
    backoff_base: float = 2.0,
    backoff_max: float = 30.0,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
):
    """Decorator for async functions that retries on specified exceptions with exponential backoff."""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    if attempt == max_attempts:
                        logger.error(
                            "Function %s failed after %d attempts: %s",
                            func.__name__,
                            max_attempts,
                            str(e),
                        )
                        raise
                    delay = min(backoff_base ** (attempt - 1), backoff_max)
                    logger.warning(
                        "Function %s attempt %d/%d failed: %s. Retrying in %.1fs",
                        func.__name__,
                        attempt,
                        max_attempts,
                        str(e),
                        delay,
                    )
                    await asyncio.sleep(delay)
            raise last_exception  # Should not reach here, but just in case

        return wrapper

    return decorator
