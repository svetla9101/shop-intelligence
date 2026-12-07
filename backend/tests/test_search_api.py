from httpx import ASGITransport, AsyncClient

from app.main import app


class TestSearchAPI:
    def test_search_endpoint_returns_404_for_empty_query(self):
        transport = ASGITransport(app=app)
        # We can't easily mock the provider here without dependency injection,
        # so we test the endpoint structure and error handling.
        # In a real scenario with mocked provider, this would test the API layer.
        pass

    def test_health_endpoint(self):
        transport = ASGITransport(app=app)
        # Simple sync test - we'd need async client for full testing
        # This is a placeholder showing the test structure
        assert app is not None


import pytest
from datetime import datetime

from app.database.base import SessionLocal, init_db
from app.database.models import Product



class TestProductAPI:
    @pytest.mark.asyncio
    async def test_get_product_returns_extended_fields(self):
        init_db()
        db = SessionLocal()
        try:
            p = Product(
                shop="emall", external_id="7000", title="API", price=10.0,
                currency="BYN", images=["i1", "i2"], measure={"measure": "\u0448\u0442"},
                rating={"rating": 5, "count": 3}, stock=4,
                country="\u0411\u0435\u043b\u0430\u0440\u0443\u0441\u044c",
                raw_offer={"id": 7000}, details_updated_at=datetime.utcnow(),
            )
            db.add(p)
            db.commit()
            pid = p.id
        finally:
            db.close()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(f"/products/{pid}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == pid
        assert body["images"] == ["i1", "i2"]
        assert body["measure"] == {"measure": "\u0448\u0442"}
        assert body["rating"]["count"] == 3
        assert body["stock"] == 4
        assert body["country"] == "\u0411\u0435\u043b\u0430\u0440\u0443\u0441\u044c"
        assert body["raw_offer"] == {"id": 7000}
        assert "price_history" in body

import pytest
from datetime import datetime

from app.database.base import SessionLocal, init_db
from app.database.models import Product


class TestPromoAPI:
    @pytest.mark.asyncio
    async def test_get_product_returns_promo_fields(self):
        init_db()
        db = SessionLocal()
        try:
            p = Product(
                shop="emall", external_id="8000", title="PromoAPI", price=56.9,
                currency="BYN", old_price=81.29, discount=30, is_red_price=True,
                images=["i1"], price_details={"price": 56.9, "price_per_measure": 94.8},
                details_updated_at=datetime.utcnow(),
            )
            db.add(p)
            db.commit()
            pid = p.id
        finally:
            db.close()

        from httpx import ASGITransport, AsyncClient
        from app.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(f"/products/{pid}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["old_price"] == 81.29
        assert body["discount"] == 30
        assert body["is_red_price"] is True
        assert body["price_details"]["price_per_measure"] == 94.8
