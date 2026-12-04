class ShopIntelligenceError(Exception):
    """Base exception for Shop Intelligence application."""


class ProviderError(ShopIntelligenceError):
    """Raised when a provider fails."""


class BuildIdError(ProviderError):
    """Raised when buildId cannot be extracted from Next.js HTML."""


class ScraperError(ProviderError):
    """Raised when scraping fails (HTTP, timeout, parsing)."""


class EmptyResultsError(ProviderError):
    """Raised when search returns no results."""


class DatabaseError(ShopIntelligenceError):
    """Raised when database operations fail."""


class ProductNotFoundError(ShopIntelligenceError):
    """Raised when a product is not found in the database."""
