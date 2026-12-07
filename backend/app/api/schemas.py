from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class ProductBase(BaseModel):
    shop: str
    external_id: str
    title: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None
    brand: Optional[str] = None
    seller: Optional[str] = None

    # Extended simple fields
    country: Optional[str] = None
    description: Optional[str] = None
    old_price: Optional[float] = None
    discount: Optional[float] = None
    is_red_price: Optional[bool] = None
    bought_count: Optional[int] = None
    stock: Optional[int] = None
    max_available_count: Optional[int] = None
    basket_quantity: Optional[int] = None
    sold_by_weight: Optional[bool] = None
    is_overweight_offer: Optional[bool] = None
    composition: Optional[str] = None
    storage_period: Optional[str] = None
    warranty: Optional[str] = None
    manufacturer_name: Optional[str] = None
    importer_name: Optional[str] = None
    mark_type: Optional[str] = None
    is_adult: Optional[bool] = None
    is_explicit_content: Optional[bool] = None
    is_favorite: Optional[bool] = None
    can_be_reviewed: Optional[bool] = None
    is_traceable: Optional[bool] = None
    is_made_in_belarus: Optional[bool] = None
    is_product: Optional[bool] = None

    # Extended JSON fields
    images: Optional[Any] = None
    badges: Optional[Any] = None
    measure: Optional[Any] = None
    delivery_dates: Optional[Any] = None
    rating: Optional[Any] = None
    preview_properties: Optional[Any] = None
    additional_properties: Optional[Any] = None
    pfc_properties: Optional[Any] = None
    price_details: Optional[Any] = None
    opt_discount_rules: Optional[Any] = None
    raw_offer: Optional[Any] = None


class ProductResponse(ProductBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    details_updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PriceHistoryItem(BaseModel):
    id: int
    price: float
    recorded_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProductDetailResponse(ProductResponse):
    price_history: List[PriceHistoryItem] = Field(default_factory=list)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search phrase")
    page: int = Field(1, ge=1, description="Page number")


class SearchResponse(BaseModel):
    query: str
    page: int
    total: int
    total_pages: int
    page_size: int
    products: List[ProductResponse]


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
