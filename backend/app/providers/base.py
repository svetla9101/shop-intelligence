from abc import ABC, abstractmethod
from typing import List, Optional

from app.database.models import Product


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
    async def search(self, query: str, page: int = 1) -> List[Product]:
        """Search for products by query string.

        Args:
            query: Search phrase.
            page: Page number (1-based).

        Returns:
            List of Product model instances.
        """

    @abstractmethod
    async def close(self) -> None:
        """Release provider resources (HTTP clients, sessions, etc.)."""
