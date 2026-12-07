from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List

from app.database.models import Product


@dataclass
class SearchResult:
    """Provider search outcome with pagination metadata."""

    products: List[Product]
    total: int
    page: int
    total_pages: int
    page_size: int


class BaseProvider(ABC):
    """Abstract base class for shop providers.

    A provider is responsible for fetching product data from a specific
    online shop and converting it into Product model instances.
    """

    @property
    @abstractmethod
    def shop_name(self) -> str:
        """Return the shop identifier (e.g. 'emall')."""

    @abstractmethod
    async def search(self, query: str, page: int = 1) -> SearchResult:
        """Search for products by query string.

        Args:
            query: Search phrase.
            page: Page number (1-based).

        Returns:
            SearchResult with products and pagination metadata.
        """

    @abstractmethod
    async def close(self) -> None:
        """Release provider resources (HTTP clients, sessions, etc.)."""
