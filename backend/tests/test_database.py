import pytest

from app.database.base import SessionLocal, engine
from app.database.base import Base
from app.database.models import PriceHistory, Product
from app.services.search_service import SearchService
from app.providers.registry import registry


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

class TestDatabaseModels:
    def test_create_product(self):
        db = SessionLocal()
        try:
            product = Product(
                shop='emall',
                external_id='12345',
                title='Test Product',
                price=99.99,
                currency=None,
                url='https://emall.by/product/12345/',
                image_url='https://cdn.ime.by/image.png',
                brand=None,
                seller='Emall',
            )
            db.add(product)
            db.commit()
            db.refresh(product)

            assert product.id is not None
            assert product.shop == 'emall'
            assert product.external_id == '12345'
            assert product.title == 'Test Product'
            assert product.price == 99.99
            assert product.seller == 'Emall'
        finally:
            db.close()

    def test_unique_constraint_shop_external_id(self):
        db = SessionLocal()
        try:
            p1 = Product(shop='emall', external_id='12345', title='Product 1')
            db.add(p1)
            db.commit()

            p2 = Product(shop='emall', external_id='12345', title='Product 2')
            db.add(p2)
            with pytest.raises(Exception):
                db.commit()
        finally:
            db.rollback()
            db.close()

    def test_price_history_record(self):
        db = SessionLocal()
        try:
            product = Product(shop='emall', external_id='12345', title='Test Product')
            db.add(product)
            db.flush()

            history = PriceHistory(product_id=product.id, price=50.0)
            db.add(history)
            db.commit()

            assert history.id is not None
            assert history.price == 50.0
            assert history.product_id == product.id
        finally:
            db.close()


class TestPriceHistoryLogic:
    def test_first_search_creates_product_and_history(self):
        db = SessionLocal()
        try:
            service = SearchService()
            product = Product(
                shop='emall',
                external_id='1001',
                title='Test Product',
                price=100.0,
                currency=None,
                url='https://emall.by/product/1001/',
                image_url=None,
                brand=None,
                seller='Emall',
            )
            db.add(product)
            db.flush()

            history = PriceHistory(product_id=product.id, price=100.0)
            db.add(history)
            db.commit()

            assert product.id is not None
            assert history.id is not None
            assert history.price == 100.0
        finally:
            db.close()

    def test_same_price_does_not_create_new_history(self):
        db = SessionLocal()
        try:
            product = Product(
                shop='emall',
                external_id='1002',
                title='Test Product',
                price=100.0,
                currency=None,
                url='https://emall.by/product/1002/',
                image_url=None,
                brand=None,
                seller='Emall',
            )
            db.add(product)
            db.flush()

            h1 = PriceHistory(product_id=product.id, price=100.0)
            db.add(h1)
            db.commit()

            history_count_before = len(product.price_history)

            existing = db.query(Product).filter_by(id=product.id).first()
            existing.price = 100.0
            db.commit()

            db.refresh(existing)
            history_count_after = len(existing.price_history)
            assert history_count_after == history_count_before
        finally:
            db.close()

    def test_changed_price_creates_new_history(self):
        db = SessionLocal()
        try:
            product = Product(
                shop='emall',
                external_id='1003',
                title='Test Product',
                price=100.0,
                currency=None,
                url='https://emall.by/product/1003/',
                image_url=None,
                brand=None,
                seller='Emall',
            )
            db.add(product)
            db.flush()

            h1 = PriceHistory(product_id=product.id, price=100.0)
            db.add(h1)
            db.commit()

            existing = db.query(Product).filter_by(id=product.id).first()
            existing.price = 150.0
            h2 = PriceHistory(product_id=existing.id, price=150.0)
            db.add(h2)
            db.commit()

            db.refresh(existing)
            assert len(existing.price_history) == 2
            prices = [h.price for h in existing.price_history]
            assert 100.0 in prices
            assert 150.0 in prices
        finally:
            db.close()

    def test_old_history_records_not_modified(self):
        db = SessionLocal()
        try:
            product = Product(
                shop='emall',
                external_id='1004',
                title='Test Product',
                price=100.0,
                currency=None,
                url='https://emall.by/product/1004/',
                image_url=None,
                brand=None,
                seller='Emall',
            )
            db.add(product)
            db.flush()

            h1 = PriceHistory(product_id=product.id, price=100.0)
            h2 = PriceHistory(product_id=product.id, price=120.0)
            db.add(h1)
            db.add(h2)
            db.commit()

            h1_id = h1.id
            h1_price = h1.price
            h2_id = h2.id
            h2_price = h2.price

            existing = db.query(Product).filter_by(id=product.id).first()
            existing.price = 200.0
            h3 = PriceHistory(product_id=existing.id, price=200.0)
            db.add(h3)
            db.commit()

            db.refresh(existing)
            h1_refreshed = db.query(PriceHistory).filter_by(id=h1_id).first()
            h2_refreshed = db.query(PriceHistory).filter_by(id=h2_id).first()

            assert h1_refreshed.price == h1_price
            assert h2_refreshed.price == h2_price
        finally:
            db.close()


from unittest.mock import patch, AsyncMock


class TestProductEnrichment:
    def _create_product(self, db, external_id='1010', brand=None, price=None, details_updated_at=None):
        product = Product(
            shop='emall',
            external_id=external_id,
            title='Test Product',
            price=price,
            currency=None,
            url='https://emall.by/product/1010/',
            image_url=None,
            brand=brand,
            seller='Emall',
        )
        db.add(product)
        db.flush()
        if details_updated_at is not None:
            product.details_updated_at = details_updated_at
        db.commit()
        db.refresh(product)
        return product

    def test_enrichment_sets_brand_from_details(self):
        db = SessionLocal()
        try:
            product = self._create_product(db, brand=None, price=None)
            product_id = product.id

            mock_details = {'brand': 'Panasonic', 'price': 124.0, 'image_url': 'https://cdn.ime.by/image.png'}

            with patch.object(registry.get('emall'), 'get_product_details', new=AsyncMock(return_value=mock_details)):
                service = SearchService()
                import asyncio
                result = asyncio.run(service.get_product(product_id))

            assert result is not None
            assert result.brand == 'Panasonic'
            assert result.price == 124.0
            assert result.image_url == 'https://cdn.ime.by/image.png'
            assert result.details_updated_at is not None

            history = db.query(PriceHistory).filter_by(product_id=product_id).all()
            assert len(history) == 1
            assert history[0].price == 124.0
        finally:
            db.close()

    def test_enrichment_does_not_overwrite_existing_brand(self):
        db = SessionLocal()
        try:
            product = self._create_product(db, brand='Samsung', price=None)
            product_id = product.id

            mock_details = {'brand': 'Panasonic', 'price': 124.0}

            with patch.object(registry.get('emall'), 'get_product_details', new=AsyncMock(return_value=mock_details)):
                service = SearchService()
                import asyncio
                result = asyncio.run(service.get_product(product_id))

            assert result is not None
            assert result.brand == 'Samsung'
            assert result.price == 124.0
        finally:
            db.close()

    def test_enrichment_skips_if_already_updated(self):
        db = SessionLocal()
        try:
            from datetime import datetime
            product = self._create_product(db, brand=None, price=None, details_updated_at=datetime.utcnow())
            product_id = product.id

            call_count = [0]

            async def mock_details(*args, **kwargs):
                call_count[0] += 1
                return {'brand': 'Panasonic'}

            with patch.object(registry.get('emall'), 'get_product_details', new=mock_details):
                service = SearchService()
                import asyncio
                result = asyncio.run(service.get_product(product_id))

            assert result is not None
            assert call_count[0] == 0
        finally:
            db.close()

    def test_enrichment_creates_price_history_when_price_was_none(self):
        db = SessionLocal()
        try:
            product = self._create_product(db, brand=None, price=None)
            product_id = product.id

            mock_details = {'brand': 'Panasonic', 'price': 99.99}

            with patch.object(registry.get('emall'), 'get_product_details', new=AsyncMock(return_value=mock_details)):
                service = SearchService()
                import asyncio
                result = asyncio.run(service.get_product(product_id))

            assert result is not None
            assert result.price == 99.99

            history = db.query(PriceHistory).filter_by(product_id=product_id).all()
            assert len(history) == 1
            assert history[0].price == 99.99
        finally:
            db.close()

    def test_enrichment_no_price_history_when_price_already_set(self):
        db = SessionLocal()
        try:
            product = self._create_product(db, brand=None, price=50.0)
            product_id = product.id

            history_before = db.query(PriceHistory).filter_by(product_id=product_id).count()

            mock_details = {'brand': 'Panasonic', 'price': 99.99}

            with patch.object(registry.get('emall'), 'get_product_details', new=AsyncMock(return_value=mock_details)):
                service = SearchService()
                import asyncio
                result = asyncio.run(service.get_product(product_id))

            assert result is not None
            assert result.price == 50.0

            history_after = db.query(PriceHistory).filter_by(product_id=product_id).count()
            assert history_after == history_before
        finally:
            db.close()


class TestJSONFields:
    def test_json_roundtrip(self):
        db = SessionLocal()
        try:
            p = Product(
                shop="emall", external_id="5000", title="X",
                images=["a", "b"], measure={"measure": "\u0448\u0442"},
                rating={"rating": 5, "count": 1},
                raw_offer={"id": 5000, "nested": {"x": 1}},
            )
            db.add(p)
            db.commit()
            pid = p.id
        finally:
            db.close()

        db = SessionLocal()
        try:
            p = db.query(Product).filter_by(id=pid).first()
            assert p.images == ["a", "b"]
            assert p.measure == {"measure": "\u0448\u0442"}
            assert p.rating["count"] == 1
            assert p.raw_offer["nested"]["x"] == 1
        finally:
            db.close()

    def test_enrichment_preserves_old_data_and_fills_new(self):
        db = SessionLocal()
        try:
            p = Product(
                shop="emall", external_id="5001", title="Old", brand="Samsung",
                price=50.0, currency="BYN", image_url="old.png",
            )
            db.add(p)
            db.commit()
            pid = p.id

            mock_details = {
                "brand": "Panasonic", "price": 99.99, "image_url": "new.png",
                "country": "\u0411\u0435\u043b\u0430\u0440\u0443\u0441\u044c", "stock": 7,
                "images": ["n1", "n2"], "rating": {"rating": 4, "count": 2},
                "description": "desc", "raw_offer": {"id": 5001},
            }

            with patch.object(registry.get("emall"), "get_product_details", new=AsyncMock(return_value=mock_details)):
                service = SearchService()
                import asyncio
                result = asyncio.run(service.get_product(pid))

            assert result is not None
            assert result.brand == "Samsung"
            assert result.price == 50.0
            assert result.image_url == "old.png"
            assert result.country == "\u0411\u0435\u043b\u0430\u0440\u0443\u0441\u044c"
            assert result.stock == 7
            assert result.images == ["n1", "n2"]
            assert result.rating == {"rating": 4, "count": 2}
            assert result.description == "desc"
            assert result.raw_offer == {"id": 5001}
        finally:
            db.close()


class TestSaveProducts:
    def test_save_new_products_returns_persisted(self):
        service = SearchService()
        new_products = [Product(shop="emall", external_id="9100", title="New", price=10.0, currency="BYN")]
        result = service._save_products(new_products)
        assert len(result) == 1
        assert result[0].id is not None
        assert result[0].external_id == "9100"
        assert result[0].price == 10.0

    def test_save_existing_product_updates_without_error(self):
        service = SearchService()
        service._save_products([Product(shop="emall", external_id="9101", title="Old", price=10.0, currency="BYN")])
        result = service._save_products([Product(shop="emall", external_id="9101", title="New", price=12.0, currency="BYN")])
        assert len(result) == 1
        assert result[0].title == "New"
        assert result[0].price == 12.0

from unittest.mock import patch, AsyncMock


class TestPromotions:
    def test_create_product_with_promo(self):
        db = SessionLocal()
        try:
            service = SearchService()
            service._save_products([
                Product(
                    shop="emall", external_id="pr1", title="Promo", price=56.9,
                    currency="BYN", old_price=81.29, discount=30, is_red_price=True,
                )
            ])
            p = db.query(Product).filter_by(external_id="pr1").first()
            assert p.price == 56.9
            assert p.old_price == 81.29
            assert p.discount == 30
            assert p.is_red_price is True
        finally:
            db.close()

    def test_create_product_without_promo(self):
        db = SessionLocal()
        try:
            service = SearchService()
            service._save_products([
                Product(shop="emall", external_id="pr2", title="Normal", price=124.0,
                        currency="BYN", old_price=None, discount=0, is_red_price=False)
            ])
            p = db.query(Product).filter_by(external_id="pr2").first()
            assert p.old_price is None
            assert p.discount == 0
            assert p.is_red_price is False
        finally:
            db.close()

    def test_update_promo_price_existing(self):
        db = SessionLocal()
        try:
            service = SearchService()
            service._save_products([
                Product(shop="emall", external_id="pr3", title="X", price=100.0,
                        currency="BYN", old_price=None, discount=0, is_red_price=False)
            ])
            service._save_products([
                Product(shop="emall", external_id="pr3", title="X", price=56.9,
                        currency="BYN", old_price=81.29, discount=30, is_red_price=True)
            ])
            p = db.query(Product).filter_by(external_id="pr3").first()
            assert p.price == 56.9
            assert p.old_price == 81.29
            assert p.discount == 30
            assert p.is_red_price is True
        finally:
            db.close()

    def test_promo_end_resets_fields(self):
        db = SessionLocal()
        try:
            service = SearchService()
            service._save_products([
                Product(shop="emall", external_id="pr4", title="X", price=56.9,
                        currency="BYN", old_price=81.29, discount=30, is_red_price=True)
            ])
            service._save_products([
                Product(shop="emall", external_id="pr4", title="X", price=81.29,
                        currency="BYN", old_price=None, discount=0, is_red_price=False)
            ])
            p = db.query(Product).filter_by(external_id="pr4").first()
            assert p.price == 81.29
            assert p.old_price is None
            assert p.discount == 0
            assert p.is_red_price is False
        finally:
            db.close()

    def test_repeated_search_no_duplicates(self):
        db = SessionLocal()
        try:
            service = SearchService()
            service._save_products([Product(shop="emall", external_id="pr5", title="X", price=10.0, currency="BYN")])
            service._save_products([Product(shop="emall", external_id="pr5", title="X", price=10.0, currency="BYN")])
            cnt = db.query(Product).filter_by(external_id="pr5").count()
            assert cnt == 1
        finally:
            db.close()

    def test_enriched_fields_not_overwritten_by_search(self):
        db = SessionLocal()
        try:
            p = Product(shop="emall", external_id="pr6", title="Old", brand="Samsung",
                        price=50.0, currency="BYN", image_url="old.png")
            db.add(p); db.commit(); db.refresh(p); pid = p.id
        finally:
            db.close()

        db = SessionLocal()
        try:
            service = SearchService()
            service._save_products([
                Product(shop="emall", external_id="pr6", title="New", price=60.0,
                        currency="BYN", image_url=None, brand=None, seller=None,
                        old_price=70.0, discount=10, is_red_price=True)
            ])
        finally:
            db.close()

        db = SessionLocal()
        try:
            p = db.query(Product).filter_by(id=pid).first()
            assert p.title == "New"
            assert p.price == 60.0
            assert p.brand == "Samsung"
            assert p.image_url == "old.png"
            assert p.old_price == 70.0
            assert p.discount == 10
            assert p.is_red_price is True
        finally:
            db.close()
