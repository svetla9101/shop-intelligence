from typing import List, Optional
from datetime import datetime

from app.database.base import SessionLocal
from app.database.models import PriceHistory, Product
from app.exceptions import DatabaseError, EmptyResultsError, ProductNotFoundError
from app.logging import get_logger
from app.providers.base import SearchResult
from app.providers.registry import registry

logger = get_logger(__name__)

_SIMPLE_FIELDS = (
    "brand",
    "title",
    "image_url",
    "description",
    "seller",
    "country",
    "old_price",
    "discount",
    "is_red_price",
    "bought_count",
    "stock",
    "max_available_count",
    "basket_quantity",
    "sold_by_weight",
    "is_overweight_offer",
    "composition",
    "storage_period",
    "warranty",
    "manufacturer_name",
    "importer_name",
    "mark_type",
    "is_adult",
    "is_explicit_content",
    "is_favorite",
    "can_be_reviewed",
    "is_traceable",
    "is_made_in_belarus",
    "is_product",
)

_JSON_FIELDS = (
    "images",
    "badges",
    "measure",
    "delivery_dates",
    "rating",
    "preview_properties",
    "additional_properties",
    "pfc_properties",
    "price_details",
    "opt_discount_rules",
    "raw_offer",
)


class SearchService:
    """Business logic for product search.

    Orchestrates provider search, caching, and database persistence.
    """

    def __init__(self, shop_name: str = "emall"):
        self.shop_name = shop_name
        self._cache: dict = {}

    async def search(self, query: str, page: int = 1) -> SearchResult:
        """Search for products, using cache when available."""
        cache_key = f"{self.shop_name}:{query.lower()}:{page}"

        if cache_key in self._cache:
            logger.debug("Cache hit for %s", cache_key)
            return self._cache[cache_key]

        provider = registry.get(self.shop_name)
        try:
            result = await provider.search(query, page)
        except EmptyResultsError:
            raise
        except Exception as exc:
            logger.error("Provider search failed: %s", exc)
            raise

        saved_products = self._save_products(result.products)

        search_result = SearchResult(
            products=saved_products,
            total=result.total,
            page=result.page,
            total_pages=result.total_pages,
            page_size=result.page_size,
        )

        self._cache[cache_key] = search_result

        return search_result

    def _save_products(self, products: List[Product]) -> List[Product]:
        """Save or update products in the database.

        Creates PriceHistory records only when the price changes.
        """
        db = SessionLocal()
        try:
            keys = []
            for product in products:
                existing = (
                    db.query(Product)
                    .filter_by(shop=product.shop, external_id=product.external_id)
                    .first()
                )

                if existing is None:
                    db.add(product)
                    db.flush()
                    if product.price is not None:
                        db.add(
                            PriceHistory(
                                product_id=product.id,
                                price=product.price,
                            )
                        )
                    logger.debug("Created product %s (id=%s)", product.title, product.external_id)
                else:
                    product.id = existing.id
                    old_price = existing.price
                    existing.title = product.title
                    existing.price = product.price
                    existing.currency = product.currency or existing.currency
                    existing.url = product.url or existing.url
                    existing.image_url = product.image_url or existing.image_url
                    # Enriched fields are never clobbered by search-level nulls.
                    if product.brand is not None:
                        existing.brand = product.brand
                    if product.seller is not None:
                        existing.seller = product.seller
                    # Promotion fields reflect the latest search listing: overwrite
                    # (including reset to None/0/False) so finished promotions do
                    # not linger in the database.
                    existing.old_price = product.old_price
                    existing.discount = product.discount
                    existing.is_red_price = product.is_red_price

                    if product.price is not None and old_price != product.price:
                        db.add(
                            PriceHistory(
                                product_id=existing.id,
                                price=product.price,
                            )
                        )
                        logger.debug(
                            "Price changed for %s: %s -> %s",
                            existing.title,
                            existing.price,
                            product.price,
                        )

                keys.append((product.shop, product.external_id))

            db.commit()

            # Re-query using captured plain keys (the original instances may be
            # detached/expired after commit and must not be accessed here).
            result: List[Product] = []
            for shop, external_id in keys:
                p = (
                    db.query(Product)
                    .filter_by(shop=shop, external_id=external_id)
                    .first()
                )
                if p is not None:
                    result.append(p)
            db.expunge_all()
            return result
        except Exception as exc:
            db.rollback()
            logger.error("Database save failed: %s", exc)
            raise DatabaseError(f"Failed to save products: {exc}") from exc
        finally:
            db.close()

    async def get_product(self, product_id: int) -> Optional[Product]:
        """Get a product by its internal database ID.

        Enriches the product with external shop details if not yet loaded.
        Existing non-null values are never overwritten with None.
        """
        db = SessionLocal()
        try:
            product = db.query(Product).filter_by(id=product_id).first()
            if product is None:
                return None

            if product.details_updated_at is None:
                provider = registry.get(self.shop_name)
                try:
                    details = await provider.get_product_details(product.external_id)
                except Exception as exc:
                    logger.warning("Failed to enrich product %s: %s", product.external_id, exc)
                    details = {}

                if details:
                    prev_price = product.price

                    for field in _SIMPLE_FIELDS:
                        if getattr(product, field) is None:
                            value = details.get(field)
                            if value is not None:
                                setattr(product, field, value)

                    if product.price is None and details.get("price") is not None:
                        product.price = details["price"]

                    for field in _JSON_FIELDS:
                        if getattr(product, field) is None:
                            value = details.get(field)
                            if value is not None:
                                setattr(product, field, value)

                    if product.currency is None:
                        product.currency = "BYN"

                    product.details_updated_at = datetime.utcnow()
                    db.add(product)

                    if prev_price is None and product.price is not None:
                        db.add(PriceHistory(product_id=product.id, price=product.price))

                    db.commit()

            _ = product.price_history
            db.expunge(product)
            return product
        except Exception as exc:
            db.rollback()
            logger.error("Failed to get product %d: %s", product_id, exc)
            raise DatabaseError(f"Failed to get product: {exc}") from exc
        finally:
            db.close()

    def get_price_history(self, product_id: int) -> List[PriceHistory]:
        """Get price history for a product."""
        db = SessionLocal()
        try:
            product = db.query(Product).filter_by(id=product_id).first()
            if product is None:
                raise ProductNotFoundError(f"Product {product_id} not found")
            history = product.price_history
            db.expunge_all()
            return history
        except ProductNotFoundError:
            raise
        except Exception as exc:
            logger.error("Failed to get price history: %s", exc)
            raise DatabaseError(f"Failed to get price history: {exc}") from exc
        finally:
            db.close()

    def list_products(self, limit: int = 50, offset: int = 0) -> List[Product]:
        """List all saved products."""
        db = SessionLocal()
        try:
            products = db.query(Product).offset(offset).limit(limit).all()
            db.expunge_all()
            return products
        except Exception as exc:
            logger.error("Failed to list products: %s", exc)
            raise DatabaseError(f"Failed to list products: {exc}") from exc
        finally:
            db.close()
