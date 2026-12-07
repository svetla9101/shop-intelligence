import json
import re
from typing import List, Optional

import httpx

from app.config import get_settings
from app.database.models import Product
from app.exceptions import BuildIdError, EmptyResultsError, ScraperError
from app.logging import get_logger
from app.providers.base import BaseProvider, SearchResult

settings = get_settings()
logger = get_logger(__name__)


class EmallProvider(BaseProvider):
    shop_name = "emall"

    def __init__(self, http_client: Optional[httpx.AsyncClient] = None):
        self._http_client = http_client
        self._owns_client = http_client is None
        self._build_id: Optional[str] = None

    @property
    def http_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                headers={"User-Agent": settings.user_agent},
                timeout=settings.request_timeout,
            )
            self._owns_client = True
        return self._http_client

    async def _fetch_build_id(self) -> str:
        if self._build_id is not None:
            return self._build_id

        logger.info("Fetching buildId from %s", settings.emall_base_url)
        try:
            response = await self.http_client.get(settings.emall_base_url)
        except httpx.RequestError as exc:
            raise BuildIdError(f"Failed to fetch homepage: {exc}") from exc

        html = response.text
        match = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        if not match:
            raise BuildIdError(
                "__NEXT_DATA__ script tag not found on homepage. "
                "The site structure may have changed."
            )

        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            raise BuildIdError(
                f"Failed to parse __NEXT_DATA__ JSON: {exc}"
            ) from exc

        build_id = data.get("buildId")
        if not build_id:
            raise BuildIdError(
                "buildId not found in __NEXT_DATA__. "
                "The site structure may have changed."
            )

        self._build_id = build_id
        logger.info("Extracted buildId: %s", build_id)
        return build_id

    def _build_search_url(self, build_id: str) -> str:
        return (
            f"{settings.emall_base_url.rstrip('/')}"
            f"/_next/data/{build_id}/search.json"
        )

    def _build_product_url(self, build_id: str, external_id: str) -> str:
        return (
            f"{settings.emall_base_url.rstrip('/')}"
            f"/_next/data/{build_id}/product/{external_id}.json?id={external_id}"
        )

    async def get_product_details(self, external_id: str) -> Optional[dict]:
        build_id = await self._fetch_build_id()
        url = self._build_product_url(build_id, external_id)
        logger.info("Fetching product details: external_id=%s", external_id)

        try:
            response = await self.http_client.get(url)
        except httpx.RequestError as exc:
            raise ScraperError(f"Product details request failed: {exc}") from exc

        try:
            data = response.json()
        except Exception as exc:
            raise ScraperError(f"Failed to parse product details JSON: {exc}") from exc

        return self._parse_product_details(data)

    @staticmethod
    def _find_characteristic(characteristics, target_name: str):
        if not characteristics or not isinstance(characteristics, list):
            return None
        for char in characteristics:
            if isinstance(char, dict):
                cname = str(char.get("name", "")).strip().lower()
                if cname == target_name:
                    return char.get("value")
        return None

    @staticmethod
    def _extract_image_urls(images) -> List[str]:
        urls: List[str] = []
        if not images or not isinstance(images, list):
            return urls
        for img in images:
            if isinstance(img, dict):
                url = (
                    img.get("original_url_webp")
                    or img.get("original_url_png")
                    or img.get("url")
                )
                if url:
                    urls.append(url)
            elif isinstance(img, str):
                urls.append(img)
        return urls

    def _parse_product_details(self, data: dict) -> dict:
        page_props = data.get("pageProps", {}) or {}
        product = page_props.get("offer", {}) or {}

        result: dict = {}

        if product.get("id") is not None:
            result["id"] = product.get("id")

        title = product.get("name")
        if title is not None:
            result["title"] = title

        description = product.get("description")
        if description is not None:
            result["description"] = description

        brand = product.get("brand")
        if brand is not None:
            if isinstance(brand, dict):
                if brand.get("name") is not None:
                    result["brand"] = brand.get("name")
            else:
                result["brand"] = brand
        if "brand" not in result:
            found = self._find_characteristic(product.get("characteristics"), "brand")
            if found is not None:
                result["brand"] = found

        price_info = product.get("price", {}) or {}
        if isinstance(price_info, dict):
            result["price_details"] = price_info
            price = price_info.get("price")
            if price is not None:
                if isinstance(price, str):
                    price = price.replace(chr(160), "").replace(chr(401), "").strip()
                try:
                    result["price"] = float(price)
                except (TypeError, ValueError):
                    pass
            old_price = price_info.get("old_price")
            if old_price is not None:
                if isinstance(old_price, str):
                    old_price = old_price.replace(chr(160), "").replace(chr(401), "").strip()
                try:
                    parsed_old = float(old_price)
                    if parsed_old != 0:
                        result["old_price"] = parsed_old
                except (TypeError, ValueError):
                    pass
            if price_info.get("discount") is not None:
                result["discount"] = price_info.get("discount")
            if price_info.get("is_red_price") is not None:
                result["is_red_price"] = price_info.get("is_red_price")

        seller_info = product.get("seller", {}) or {}
        if isinstance(seller_info, dict) and seller_info.get("name") is not None:
            result["seller"] = seller_info.get("name")

        country = product.get("country")
        if country is not None:
            if isinstance(country, dict):
                if country.get("name") is not None:
                    result["country"] = country.get("name")
            else:
                result["country"] = country

        image_urls = self._extract_image_urls(product.get("images"))
        if image_urls:
            result["images"] = image_urls
            result["image_url"] = image_urls[0]

        if product.get("badges") is not None:
            result["badges"] = product.get("badges")

        if product.get("measure") is not None:
            result["measure"] = product.get("measure")

        if product.get("rating") is not None:
            result["rating"] = product.get("rating")

        for key in ("basket_quantity", "bought_count", "max_available_count", "stock"):
            if product.get(key) is not None:
                result[key] = product.get(key)

        for key in ("sold_by_weight", "is_overweight_offer"):
            if product.get(key) is not None:
                result[key] = product.get(key)

        if product.get("preview_properties") is not None:
            result["preview_properties"] = product.get("preview_properties")
        if product.get("additional_properties") is not None:
            result["additional_properties"] = product.get("additional_properties")
        if product.get("pfc_properties") is not None:
            result["pfc_properties"] = product.get("pfc_properties")
        if product.get("characteristics") is not None:
            result["characteristics"] = product.get("characteristics")

        if product.get("delivery_dates") is not None:
            result["delivery_dates"] = product.get("delivery_dates")

        for key in (
            "composition",
            "storage_period",
            "warranty",
            "manufacturer_name",
            "importer_name",
            "mark_type",
        ):
            if product.get(key) is not None:
                result[key] = product.get(key)

        for key in (
            "is_adult",
            "is_explicit_content",
            "is_favorite",
            "can_be_reviewed",
            "is_traceable",
            "is_made_in_belarus",
            "is_product",
        ):
            if product.get(key) is not None:
                result[key] = product.get(key)

        if product.get("opt_discount_rules") is not None:
            result["opt_discount_rules"] = product.get("opt_discount_rules")

        result["raw_offer"] = product

        return result

    def _parse_offers(self, data: dict) -> List[Product]:
        page_props = data.get("pageProps", {})
        listing = page_props.get("listing", {})
        offers = listing.get("offers", [])

        if not offers:
            return []

        products: List[Product] = []
        for offer in offers:
            product = self._offer_to_product(offer)
            if product is not None:
                products.append(product)

        return products

    def _offer_to_product(self, offer: dict) -> Optional[Product]:
        try:
            offer_id = offer.get("id")
            if offer_id is None:
                return None
            external_id = str(offer_id)

            title = offer.get("name")

            price_info = offer.get("price", {}) or {}
            price = price_info.get("price")
            if price is not None:
                if isinstance(price, str):
                    price = price.replace("\xa0", "").replace(chr(387), "").strip()
                try:
                    price = float(price)
                except (TypeError, ValueError):
                    price = None

            old_price = price_info.get("old_price")
            if old_price is not None:
                if isinstance(old_price, str):
                    old_price = old_price.replace("\xa0", "").replace(chr(387), "").strip()
                try:
                    old_price = float(old_price)
                except (TypeError, ValueError):
                    old_price = None
            if old_price == 0:
                old_price = None

            discount = price_info.get("discount")
            if discount is not None:
                try:
                    discount = float(discount)
                except (TypeError, ValueError):
                    discount = None

            is_red_price = price_info.get("is_red_price")
            if is_red_price is not None:
                is_red_price = bool(is_red_price)

            currency = "BYN"

            images = offer.get("images", [])
            image_url = None
            if images and isinstance(images, list):
                first_img = images[0]
                if isinstance(first_img, dict):
                    image_url = first_img.get("original_url_webp") or first_img.get("original_url_png")

            seller_info = offer.get("seller", {}) or {}
            seller = seller_info.get("name")

            brand = None

            url = f"{settings.emall_base_url.rstrip('/')}/product/{external_id}/"

            return Product(
                shop=self.shop_name,
                external_id=external_id,
                title=title,
                price=price,
                currency=currency,
                url=url,
                image_url=image_url,
                brand=brand,
                seller=seller,
                old_price=old_price,
                discount=discount,
                is_red_price=is_red_price,
            )
        except Exception as exc:
            logger.warning("Failed to convert offer to Product: %s", exc)
            return None

    async def search(self, query: str, page: int = 1) -> List[Product]:
        build_id = await self._fetch_build_id()
        search_url = self._build_search_url(build_id)

        params = {"query": query, "page": page}
        logger.info("Searching emall.by: query=%r page=%d", query, page)

        try:
            response = await self.http_client.get(search_url, params=params)
        except httpx.RequestError as exc:
            raise ScraperError(f"Search request failed: {exc}") from exc

        try:
            data = response.json()
        except Exception as exc:
            raise ScraperError(f"Failed to parse search JSON: {exc}") from exc

        products = self._parse_offers(data)

        if not products:
            logger.warning("No products found for query=%r page=%d", query, page)
            raise EmptyResultsError(
                f"No products found for query '{query}' on page {page}"
            )

        listing = (data.get("pageProps") or {}).get("listing") or {}
        pagination = listing.get("pagination") or {}

        total = pagination.get("count")
        if total is None:
            total = len(products)
        total = int(total)

        page_size = pagination.get("page_size") or len(products)
        page_size = int(page_size)

        total_pages = pagination.get("total_pages")
        if total_pages is None:
            if page_size > 0:
                total_pages = (total + page_size - 1) // page_size
            else:
                total_pages = 1
        total_pages = max(1, int(total_pages))

        logger.info(
            "Found %d products for query=%r (total=%d, page=%d/%d)",
            len(products), query, total, page, total_pages,
        )
        return SearchResult(
            products=products,
            total=total,
            page=page,
            total_pages=total_pages,
            page_size=page_size,
        )

    async def close(self) -> None:
        if self._owns_client and self._http_client is not None:
            await self._http_client.aclose()
            self._http_client = None
