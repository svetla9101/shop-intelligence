from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    shop: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    external_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    brand: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    seller: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    details_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )

    # --- Extended simple fields ---
    country: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    old_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    discount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_red_price: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    bought_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stock: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_available_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    basket_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sold_by_weight: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_overweight_offer: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    composition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    storage_period: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    warranty: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    manufacturer_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    importer_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    mark_type: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    is_adult: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_explicit_content: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_favorite: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    can_be_reviewed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_traceable: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_made_in_belarus: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_product: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    # --- Extended JSON fields ---
    images: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    badges: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    measure: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    delivery_dates: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    rating: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    preview_properties: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    additional_properties: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    pfc_properties: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    price_details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    opt_discount_rules: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    raw_offer: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    price_history: Mapped[list["PriceHistory"]] = relationship(
        "PriceHistory", back_populates="product", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("shop", "external_id", name="uq_shop_external_id"),
    )


class PriceHistory(Base):
    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    product: Mapped["Product"] = relationship("Product", back_populates="price_history")
