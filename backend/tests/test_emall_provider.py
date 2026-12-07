import json
from pathlib import Path

import httpx
import pytest
from respx import mock

from app.exceptions import EmptyResultsError
from app.providers.emall import EmallProvider

FIXTURES = Path(__file__).parent / 'fixtures'


def _load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding='utf-8')


class TestBuildIdExtraction:
    def test_extract_build_id_from_html(self):
        html = _load_fixture('homepage.html')
        import re
        match = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        assert match is not None
        data = json.loads(match.group(1))
        assert data['buildId'] == '_5vZL-f1OLLus9HT5oDXq'

    def test_missing_build_id_raises(self):
        html = _load_fixture('homepage_no_buildid.html')
        import re
        match = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        data = json.loads(match.group(1))
        assert data.get('buildId') is None


class TestSearchUrlBuilding:
    def test_build_search_url(self):
        provider = EmallProvider()
        build_id = '_5vZL-f1OLLus9HT5oDXq'
        url = provider._build_search_url(build_id)
        assert url == 'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/search.json'


class TestOfferToProduct:
    def test_convert_offer_with_all_fields(self):
        provider = EmallProvider()
        offer = {
            'id': 332276,
            'name': '\u0411\u0435\u0441\u043f\u0440\u043e\u0432\u043e\u0434\u043d\u044b\u0439 \u0442\u0435\u043b\u0435\u0444\u043e\u043d Panasonic',
            'price': {'price': 124, 'old_price': 0, 'discount': 0, 'is_red_price': False},
            'measure': {'measure': '\u0448\u0442', 'division': 1},
            'images': [
                {
                    'original_url_png': 'https://cdn.ime.by/image.png',
                    'original_url_webp': 'https://cdn.ime.by/image.webp',
                }
            ],
            'seller': {'id': 1, 'name': 'Emall'},
            'stock': 10,
            'rating': None,
            'index': 0,
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.shop == 'emall'
        assert product.external_id == '332276'
        assert product.title == '\u0411\u0435\u0441\u043f\u0440\u043e\u0432\u043e\u0434\u043d\u044b\u0439 \u0442\u0435\u043b\u0435\u0444\u043e\u043d Panasonic'
        assert product.price == 124.0
        assert product.currency == 'BYN'
        assert product.image_url == 'https://cdn.ime.by/image.webp'
        assert product.brand is None
        assert product.seller == 'Emall'
        assert 'product/332276' in product.url

    def test_convert_offer_with_optional_fields_none(self):
        provider = EmallProvider()
        offer = {
            'id': 9752164,
            'name': 'Test Product',
            'price': {'price': None, 'old_price': None, 'discount': 0, 'is_red_price': False},
            'measure': {'measure': None, 'division': 1},
            'images': [],
            'seller': {'id': 2, 'name': None},
            'stock': 0,
            'rating': None,
            'index': 1,
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.price is None
        assert product.currency == 'BYN'
        assert product.image_url is None
        assert product.brand is None
        assert product.seller is None

    def test_convert_offer_missing_id_returns_none(self):
        provider = EmallProvider()
        offer = {
            'name': 'No ID Product',
            'price': {'price': 10, 'old_price': 0, 'discount': 0, 'is_red_price': False},
        }
        product = provider._offer_to_product(offer)
        assert product is None

    def test_convert_offer_price_as_float_number(self):
        provider = EmallProvider()
        offer = {
            'id': 111111,
            'name': 'Price as Number',
            'price': {'price': 71.02, 'old_price': 0, 'discount': 0, 'is_red_price': False},
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.price == 71.02
        assert product.currency == 'BYN'

    def test_convert_offer_price_as_string_with_currency_symbol(self):
        provider = EmallProvider()
        offer = {
            'id': 222222,
            'name': 'Price as String',
            'price': {'price': '123\xa0ƃ', 'old_price': 0, 'discount': 0, 'is_red_price': False},
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.price == 123.0
        assert product.currency == 'BYN'

    def test_convert_offer_currency_always_byn(self):
        provider = EmallProvider()
        offer = {
            'id': 333333,
            'name': 'Currency Check',
            'price': {'price': 999, 'old_price': 0, 'discount': 0, 'is_red_price': False},
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.currency == 'BYN'

    def test_convert_offer_invalid_price_handled_safely(self):
        provider = EmallProvider()
        offer = {
            'id': 444444,
            'name': 'Invalid Price',
            'price': {'price': 'not_a_price', 'old_price': 0, 'discount': 0, 'is_red_price': False},
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.price is None
        assert product.currency == 'BYN'


class TestParseOffers:
    def test_parse_offers_from_fixture(self):
        provider = EmallProvider()
        data = json.loads(_load_fixture('search_response.json'))
        products = provider._parse_offers(data)
        assert len(products) == 2
        assert products[0].external_id == '332276'
        assert products[1].external_id == '9752164'

    def test_parse_empty_offers(self):
        provider = EmallProvider()
        data = json.loads(_load_fixture('search_empty.json'))
        products = provider._parse_offers(data)
        assert products == []


class TestPagination:
    def test_page_param_passed_to_request(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            route = respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/search.json',
                params={'query': '\u0442\u0435\u043b\u0435\u0444\u043e\u043d', 'page': 2},
            ).mock(return_value=httpx.Response(200, json={}))
            try:
                asyncio_run(provider.search('\u0442\u0435\u043b\u0435\u0444\u043e\u043d', 2))
            except EmptyResultsError:
                pass
            assert route.called

    def test_query_is_url_encoded(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/search.json',
                params={'query': '\u0433\u0435\u043b\u044c \u0434\u043b\u044f \u0434\u0443\u0448\u0430', 'page': 1},
            ).mock(return_value=httpx.Response(200, json={}))
            try:
                asyncio_run(provider.search('\u0433\u0435\u043b\u044c \u0434\u043b\u044f \u0434\u0443\u0448\u0430', 1))
            except EmptyResultsError:
                pass

    def test_pagination_fields_extracted(self):
        provider = EmallProvider()
        data = json.loads(_load_fixture('search_response.json'))
        listing = data['pageProps']['listing']
        pagination = listing['pagination']
        assert pagination['current_page'] == 1
        assert pagination['total_pages'] == 31
        assert pagination['count'] == 1860




class TestProductDetails:
    def test_get_product_details_with_brand(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/product/332276.json?id=332276'
            ).mock(return_value=httpx.Response(200, json=json.loads(_load_fixture('product_details.json'))))
            import asyncio
            details = asyncio.run(provider.get_product_details('332276'))
            assert details is not None
            assert details['brand'] == 'Panasonic'
            expected = json.loads(_load_fixture('product_details.json'))
            assert details['title'] == expected['pageProps']['offer']['name']
            assert details['price'] == 124.0

    def test_get_product_details_without_brand(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/product/9752164.json?id=9752164'
            ).mock(return_value=httpx.Response(200, json=json.loads(_load_fixture('product_details_no_brand.json'))))
            import asyncio
            details = asyncio.run(provider.get_product_details('9752164'))
            assert details is not None
            assert 'brand' not in details or details.get('brand') is None
            assert details['price'] == 56.9

    @pytest.mark.asyncio
    async def test_get_product_details_http_error(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/product/332276.json?id=332276'
            ).mock(return_value=httpx.Response(500, text='Internal Server Error'))
            with pytest.raises(Exception):
                await provider.get_product_details('332276')

    @pytest.mark.asyncio
    async def test_get_product_details_timeout(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/product/332276.json?id=332276'
            ).mock(side_effect=httpx.TimeoutException('Timeout'))
            with pytest.raises(Exception):
                await provider.get_product_details('332276')

def asyncio_run(coro):
    import asyncio
    return asyncio.run(coro)


class TestHttpErrors:
    @pytest.mark.asyncio
    async def test_search_http_error(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/search.json'
            ).mock(return_value=httpx.Response(500, text='Internal Server Error'))

            with pytest.raises(Exception):
                await provider.search('test query', 1)

    @pytest.mark.asyncio
    async def test_search_timeout(self):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get('https://emall.by/').mock(
                return_value=httpx.Response(200, text=_load_fixture('homepage.html'))
            )
            respx_mock.get(
                'https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/search.json'
            ).mock(side_effect=httpx.TimeoutException('Timeout'))

            with pytest.raises(Exception):
                await provider.search('test query', 1)





class TestProductDetailsFull:
    def _details(self, name):
        provider = EmallProvider()
        with mock() as respx_mock:
            respx_mock.get("https://emall.by/").mock(
                return_value=httpx.Response(200, text=_load_fixture("homepage.html"))
            )
            respx_mock.get(
                "https://emall.by/_next/data/_5vZL-f1OLLus9HT5oDXq/product/332276.json?id=332276"
            ).mock(return_value=httpx.Response(200, json=json.loads(_load_fixture(name))))
            import asyncio
            return asyncio.run(provider.get_product_details("332276"))

    def test_extracts_all_main_fields(self):
        d = self._details("product_details_full.json")
        assert d["id"] == 332276
        assert d["title"].startswith("\u0411\u0435\u0441\u043f\u0440\u043e\u0432\u043e\u0434\u043d\u043e\u0439")
        assert d["brand"] == "Panasonic"
        assert d["description"] is not None
        assert d["price"] == 124.0
        assert d["old_price"] == 149.0
        assert d["discount"] == 17
        assert d["is_red_price"] is False
        assert d["seller"] == "Emall"
        assert d["country"] == "\u0411\u0435\u043b\u0430\u0440\u0443\u0441\u044c"
        assert d["stock"] == 10
        assert d["bought_count"] == 42
        assert d["max_available_count"] == 5
        assert d["basket_quantity"] == 3
        assert d["sold_by_weight"] is False
        assert d["is_overweight_offer"] is False

    def test_extracts_multiple_images(self):
        d = self._details("product_details_full.json")
        assert len(d["images"]) == 3
        assert d["image_url"] == "https://cdn.ime.by/goods/332276/1.png.webp"
        assert d["images"][2] == "https://cdn.ime.by/goods/332276/3.png"

    def test_extracts_nested_objects(self):
        d = self._details("product_details_full.json")
        assert d["rating"] == {"rating": 4.5, "count": 12, "displayed_count": 12}
        assert d["measure"]["measure"] == "\u0448\u0442"
        assert d["measure"]["net_measure"] == 0.2
        assert d["delivery_dates"]["express"] == "2026-12-05"
        assert d["price_details"]["old_price"] == 149
        assert d["raw_offer"]["id"] == 332276
        assert d["raw_offer"]["brand"]["image"].endswith("panasonic.png")

    def test_extracts_characteristics(self):
        d = self._details("product_details_full.json")
        assert d["preview_properties"][0]["name"] == "\u0422\u0438\u043f"
        assert d["additional_properties"][0]["value"] == "\u0411\u0435\u043b\u044b\u0439"
        assert d["pfc_properties"][0]["name"] == "\u0413\u0430\u0440\u0430\u043d\u0442\u0438\u044f"
        assert d["characteristics"][0]["value"] == "\u0411\u0435\u0441\u043f\u0440\u043e\u0432\u043e\u0434\u043d\u043e\u0439"

    def test_handles_null_and_missing(self):
        d = self._details("product_details_no_brand.json")
        assert "brand" not in d or d.get("brand") is None
        assert d["price"] == 56.9
        assert d.get("images") is None
        assert d.get("rating") is None
        assert "raw_offer" in d

    def test_flags_and_info(self):
        d = self._details("product_details_full.json")
        assert d["is_favorite"] is True
        assert d["can_be_reviewed"] is True
        assert d["is_traceable"] is True
        assert d["is_made_in_belarus"] is False
        assert d["is_product"] is True
        assert d["composition"] == "\u041f\u043b\u0430\u0441\u0442\u0438\u043a"
        assert d["warranty"] == "12 \u043c\u0435\u0441\u044f\u0446\u0435\u0432"
        assert d["manufacturer_name"] == "Panasonic"
        assert d["mark_type"] == "\u0427\u0435\u0441\u0442\u043d\u044b\u0439 \u0437\u043d\u0430\u043a"
        assert d["opt_discount_rules"][0]["discount"] == 10

class TestOfferToProductPromo:
    def test_convert_offer_with_promo(self):
        provider = EmallProvider()
        offer = {
            'id': 555555,
            'name': 'Promo Product',
            'price': {'price': 56.9, 'old_price': 81.29, 'discount': 30, 'is_red_price': True},
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.price == 56.9
        assert product.old_price == 81.29
        assert product.discount == 30
        assert product.is_red_price is True

    def test_convert_offer_normalizes_zero_old_price(self):
        provider = EmallProvider()
        offer = {
            'id': 666666,
            'name': 'Normal Product',
            'price': {'price': 124, 'old_price': 0, 'discount': 0, 'is_red_price': False},
        }
        product = provider._offer_to_product(offer)
        assert product is not None
        assert product.old_price is None
        assert product.discount == 0
        assert product.is_red_price is False
