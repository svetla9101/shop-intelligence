"""API client for Shop Intelligence Backend."""
from __future__ import annotations

import requests
from typing import Any, Optional

from config import API_BASE_URL


class APIError(Exception):
    """Raised when API returns an error."""


class APIClient:
    """Thin wrapper around requests for the FastAPI backend."""

    def __init__(self, base_url: str = API_BASE_URL, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

    def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self.base_url}{path}"
        try:
            resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        except requests.RequestException as exc:
            raise APIError(f"Request failed: {exc}") from exc
        if resp.status_code >= 400:
            detail = None
            try:
                body = resp.json()
                detail = body.get("detail") or body.get("error")
            except Exception:
                detail = resp.text
            raise APIError(f"{resp.status_code}: {detail}")
        return resp.json()

    def health(self) -> dict:
        return self._request("GET", "/health")

    def search(self, query: str, page: int = 1) -> dict:
        return self._request("POST", "/search", json={"query": query, "page": page})

    def get_product(self, product_id: int) -> dict:
        return self._request("GET", f"/products/{product_id}")

    def get_price_history(self, product_id: int) -> list:
        return self._request("GET", f"/products/{product_id}/price-history")


_client: Optional[APIClient] = None


def get_client() -> APIClient:
    global _client
    if _client is None:
        _client = APIClient()
    return _client
