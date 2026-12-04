from fastapi import APIRouter, HTTPException, Path, status

from app.api.schemas import ErrorResponse, ProductDetailResponse, ProductResponse
from app.exceptions import ProductNotFoundError
from app.logging import get_logger
from app.services.search_service import SearchService

logger = get_logger(__name__)

router = APIRouter(prefix="/products", tags=["products"])


@router.get(
    "/{product_id}",
    response_model=ProductDetailResponse,
    responses={404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def get_product(
    product_id: int = Path(..., ge=1, description="Product internal ID"),
) -> ProductDetailResponse:
    """Get a product by its internal database ID."""
    service = SearchService()
    try:
        product = await service.get_product(product_id)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error("Get product error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )

    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found",
        )

    return ProductDetailResponse.model_validate(product)
