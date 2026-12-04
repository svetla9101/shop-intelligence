from typing import Optional

import httpx

from app.config import get_settings
from app.exceptions import ScraperError
from app.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)


class HttpClient:
    """HTTPX client wrapper with retries, timeouts, and error handling."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
        user_agent: Optional[str] = None,
        max_retries: Optional[int] = None,
    ):
        self.base_url = base_url or settings.emall_base_url
        self.timeout = timeout or settings.request_timeout
        self.max_retries = max_retries or settings.request_retries
        self.headers = {"User-Agent": user_agent or settings.user_agent}

    def get(
        self,
        path: str,
        params: Optional[dict] = None,
        headers: Optional[dict] = None,
    ) -> httpx.Response:
        url = f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        merged_headers = {**self.headers, **(headers or {})}

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.debug("GET %s (attempt %d)", url, attempt)
                response = httpx.get(
                    url,
                    params=params,
                    headers=merged_headers,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                return response
            except httpx.HTTPStatusError as exc:
                last_error = exc
                logger.warning(
                    "HTTP %s on %s (attempt %d/%d)",
                    exc.response.status_code,
                    url,
                    attempt,
                    self.max_retries,
                )
            except httpx.TimeoutException as exc:
                last_error = exc
                logger.warning(
                    "Timeout on %s (attempt %d/%d)", url, attempt, self.max_retries
                )
            except httpx.RequestError as exc:
                last_error = exc
                logger.warning(
                    "Request error on %s (attempt %d/%d): %s",
                    url,
                    attempt,
                    self.max_retries,
                    exc,
                )

        raise ScraperError(
            f"Failed to GET {url} after {self.max_retries} attempts: {last_error}"
        )
