from fastapi import APIRouter, HTTPException, Path, status

from app.api.schemas import ErrorResponse, PriceHistoryItem
from app.exceptions import ProductNotFoundError
from app.logging import get_logger
from app.services.search_service import SearchService

logger = get_logger(__name__)

router = APIRouter(prefix="/products", tags=["price-history"])


@router.get(
    "/{product_id}/price-history",
    response_model=list[PriceHistoryItem],
    responses={404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def get_price_history(
    product_id: int = Path(..., ge=1, description="Product internal ID"),
) -> list[PriceHistoryItem]:
    """Get price history for a product."""
    service = SearchService()
    try:
        history = service.get_price_history(product_id)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error("Price history error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )

    return [PriceHistoryItem.model_validate(h) for h in history]
