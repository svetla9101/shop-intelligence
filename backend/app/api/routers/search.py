from fastapi import APIRouter, HTTPException, status

from app.api.schemas import (
    ErrorResponse,
    PriceHistoryItem,
    ProductDetailResponse,
    ProductResponse,
    SearchRequest,
    SearchResponse,
)
from app.exceptions import EmptyResultsError, ProductNotFoundError, ProviderError
from app.logging import get_logger
from app.services.search_service import SearchService

logger = get_logger(__name__)

router = APIRouter(prefix="/search", tags=["search"])


@router.post(
    "",
    response_model=SearchResponse,
    responses={
        404: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def search_products(
    request: SearchRequest,
) -> SearchResponse:
    """Search for products by query string."""
    service = SearchService()
    try:
        products = await service.search(request.query, request.page)
    except EmptyResultsError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except ProviderError as exc:
        logger.error("Provider error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External shop service unavailable: {exc}",
        )
    except Exception as exc:
        logger.error("Search error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )

    product_responses = [
        ProductResponse.model_validate(p) for p in products
    ]
    return SearchResponse(
        query=request.query,
        page=request.page,
        total=len(product_responses),
        products=product_responses,
    )
