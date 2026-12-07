"""Shop Intelligence - main Streamlit app."""
import sys
import os
import html
from urllib.parse import quote, urlparse

sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st

from api.client import get_client, APIError
from config import APP_TITLE, APP_ICON, STREAMLIT_BASE_URL
from utils import display_discount

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
)

CARD_CSS = """
<style>
.product-card {
    border: 1px solid #ececec;
    border-radius: 12px;
    padding: 8px;
    background: #ffffff;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    height: 300px;
    box-sizing: border-box;
    transition: box-shadow 0.18s ease, transform 0.18s ease;
}
.product-card:hover {
    box-shadow: 0 6px 18px rgba(0,0,0,0.10);
    transform: translateY(-2px);
}
.card-img {
    height: 108px;
    width: 100%;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #fafafa;
    border-radius: 8px;
    margin-bottom: 6px;
    flex-shrink: 0;
}
.card-img img {
    max-height: 108px;
    max-width: 100%;
    object-fit: contain;
}
.card-img-empty {
    color: #d0d0d0;
    font-size: 30px;
}
.card-title {
    height: 38px;
    overflow: hidden;
    font-weight: 600;
    font-size: 12.5px;
    line-height: 1.4;
    margin-bottom: 3px;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    color: #222;
    flex-shrink: 0;
}
.card-price {
    font-size: 16px;
    font-weight: 700;
    color: #1a73e8;
    margin-bottom: 3px;
    flex-shrink: 0;
}
.card-old-price {
    font-size: 12px;
    color: #999;
    text-decoration: line-through;
    font-weight: 400;
    margin-left: 6px;
}
.card-discount {
    display: inline-block;
    background: #fce8e6;
    color: #d93025;
    font-size: 11px;
    font-weight: 700;
    border-radius: 4px;
    padding: 1px 6px;
    margin-left: 6px;
    vertical-align: middle;
}
.card-meta {
    font-size: 11px;
    color: #666;
    height: 16px;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    flex-shrink: 0;
}
.card-meta-empty {
    height: 16px;
    flex-shrink: 0;
}
.card-id {
    font-size: 10px;
    color: #999;
    margin-bottom: 5px;
    flex-shrink: 0;
}
.card-btn {
    display: block;
    text-align: center;
    background: #1a73e8;
    color: #ffffff !important;
    border-radius: 8px;
    padding: 6px 0;
    font-size: 12px;
    text-decoration: none !important;
    margin-top: auto;
    flex-shrink: 0;
    min-height: 32px;
    line-height: 1.2;
    transition: background 0.18s;
}
.card-btn:hover {
    background: #1557b0;
    color: #ffffff !important;
    text-decoration: none !important;
}
</style>
"""

COMPACT_CSS = """
<style>
.block-container { padding-top: 3.6rem; padding-bottom: 0.6rem; max-width: 1100px; }
h1 {
    line-height: 1.4 !important;
    padding: 0.2rem 0 0.6rem 0 !important;
    margin: 0 0 0.3rem 0 !important;
    overflow: visible !important;
}
.app-header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 2rem;
    font-weight: 700;
    color: #222;
    line-height: 1.4;
    padding: 0 0 0.8rem 0;
    margin: 0;
    overflow: visible;
}
.app-logo {
    font-size: 2rem;
    line-height: 1;
    display: inline-block;
}
.pagination {
    list-style: none;
    display: flex;
    gap: 0.4rem;
    justify-content: center;
    padding: 0.3rem 0 0.6rem 0;
    margin: 0;
}
.pagination li a,
.pagination li span {
    display: inline-block;
    min-width: 2.2rem;
    padding: 0.35rem 0.6rem;
    text-align: center;
    border: 1px solid #e2e2e2;
    border-radius: 8px;
    font-size: 0.9rem;
    text-decoration: none;
    color: #1a73e8;
    background: #ffffff;
    line-height: 1.2;
    transition: background 0.15s;
}
.pagination li a:hover { background: #f0f6ff; }
.pagination li.current span {
    background: #1a73e8;
    color: #ffffff;
    border-color: #1a73e8;
    font-weight: 700;
}
.pagination li.disabled span { color: #bbb; background: #fafafa; }
div[data-testid="stVerticalBlock"] { gap: 0.3rem; }
div[data-testid="stHorizontalBlock"] { gap: 0.5rem; align-items: flex-start; }
#stSidebarNavItems { display: none; }
#stSidebar { display: none; }
#stSidebarContent { display: none; }
[data-testid="stSidebarCollapsedControl"] { display: none; }
</style>
"""


def _safe_url(url):
    if not isinstance(url, str):
        return None
    try:
        parsed = urlparse(url)
    except Exception:
        return None
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return url
    return None


def _card_image_html(image_url):
    safe = _safe_url(image_url)
    if safe:
        return '<div class="card-img"><img src="' + html.escape(safe, quote=True) + '" /></div>'
    return '<div class="card-img card-img-empty">\U0001F4F7</div>'


def _card_meta_html(icon, text):
    if text:
        return '<div class="card-meta">' + icon + ' ' + html.escape(str(text)) + '</div>'
    return '<div class="card-meta-empty"></div>'


def render_product_card(prod, query=None, page=None):
    pid = prod.get("id")
    title = prod.get("title") or "N/A"
    price = prod.get("price")
    currency = prod.get("currency") or ""
    brand = prod.get("brand")
    seller = prod.get("seller")
    external_id = prod.get("external_id") or ""
    image_url = prod.get("image_url")

    parts = ['<div class="product-card">']
    parts.append(_card_image_html(image_url))
    parts.append('<div class="card-title">' + html.escape(str(title)) + '</div>')

    if price is not None:
        card_price = '<div class="card-price"> ' + html.escape(str(price)) + ' ' + html.escape(str(currency))
        old_price = prod.get("old_price")
        if old_price:
            card_price += ' <span class="card-old-price">' + html.escape(str(old_price)) + '</span>'
        disc = display_discount(old_price, price, prod.get("discount"))
        if disc:
            card_price += ' <span class="card-discount">-' + html.escape(str(disc)) + '%</span>'
        card_price += '</div>'
        parts.append(card_price)
    else:
        parts.append('<div class="card-price">\u2014</div>')

    parts.append(_card_meta_html('', brand))
    parts.append(_card_meta_html('\U0001F3EA', seller))
    parts.append('<div class="card-id">ID: ' + html.escape(str(pid)) + ' | emall: ' + html.escape(str(external_id)) + '</div>')

    link_url = STREAMLIT_BASE_URL + '/Product_Detail?id=' + str(pid)
    if query:
        link_url += '&q=' + quote(query)
    if page:
        link_url += '&page=' + str(page)
    parts.append('<a href="' + html.escape(link_url, quote=True) + '" target="_blank" class="card-btn">\u041F\u043E\u0434\u0440\u043E\u0431\u043D\u0435\u0435 \u2192</a>')
    parts.append('</div>')

    st.markdown(''.join(parts), unsafe_allow_html=True)


def render_grid(products, query=None, page=None, ncols=3):
    for r in range(0, len(products), ncols):
        chunk = products[r:r + ncols]
        rcols = st.columns(ncols)
        for c, prod in zip(rcols, chunk):
            with c:
                render_product_card(prod, query, page)


def main():
    st.markdown('<div class="app-header"><span class="app-logo">' + APP_ICON + '</span><span>' + APP_TITLE + '</span></div>', unsafe_allow_html=True)
    st.markdown(COMPACT_CSS, unsafe_allow_html=True)

    client = get_client()

    # Restore query from URL (used when returning from Product Detail)
    qp = st.query_params
    q_init = qp.get("q")
    p_init = qp.get("page")
    if q_init and "search_query_input" not in st.session_state:
        st.session_state["search_query_input"] = q_init

    # Search form: only the input field and the button
    col_q, col_btn = st.columns([85, 15])
    with col_q:
        query = st.text_input(
            "Search query",
            key="search_query_input",
            label_visibility="collapsed",
        )
    with col_btn:
        do_search = st.button("\u041D\u0430\u0439\u0442\u0438", type="primary", use_container_width=True)

    def _run_search(q, p):
        with st.spinner("Searching for '" + q + "'..."):
            try:
                res = client.search(q, page=p)
                st.session_state["search_result"] = res
                st.session_state["search_query"] = q
                st.session_state["search_page"] = p
                return True
            except APIError as exc:
                st.error("Search failed: " + str(exc))
                st.session_state.pop("search_result", None)
                return False
            except Exception as exc:
                st.error("Unexpected error: " + str(exc))
                st.session_state.pop("search_result", None)
                return False

    if do_search:
        if not query or not query.strip():
            st.warning("Enter a search query.")
        else:
            _run_search(query, 1)
    elif q_init and "search_result" not in st.session_state:
        _pval = 1
        if p_init:
            try:
                _pval = int(p_init)
            except (ValueError, TypeError):
                _pval = 1
        _run_search(q_init, _pval)

    result = st.session_state.get("search_result")
    if result is not None:
        products = result.get("products", [])
        total = result.get("total", 0)
        total_pages = result.get("total_pages", 1)
        current_page = result.get("page", 1)
        res_query = result.get("query")
        st.subheader("Results: " + str(total) + " products")

        if not products:
            st.info("No products found.")
        else:
            ctrl = st.columns([2, 2, 2, 2])
            with ctrl[0]:
                only_discount = st.checkbox("\u0422\u043e\u043b\u044c\u043a\u043e \u0441\u043e \u0441\u043a\u0438\u0434\u043a\u043e\u0439", value=False, key="only_discount")
            with ctrl[1]:
                sort_by = st.selectbox(
                    "\u0421\u043e\u0440\u0442\u0438\u0440\u043e\u0432\u043a\u0430",
                    ["\u0411\u0435\u0437 \u0441\u043e\u0440\u0442\u0438\u0440\u043e\u0432\u043a\u0438", "\u041f\u043e \u0441\u043a\u0438\u0434\u043a\u0435", "\u041f\u043e \u0446\u0435\u043d\u0435 \u2191", "\u041f\u043e \u0446\u0435\u043d\u0435 \u2193", "\u041f\u043e \u043d\u043e\u0432\u0438\u0437\u043d\u0435"],
                    key="sort_by",
                )
            filtered = products
            if only_discount:
                filtered = [p for p in filtered if (p.get("discount") or 0) > 0 or p.get("old_price")]
            if sort_by == "\u041f\u043e \u0441\u043a\u0438\u0434\u043a\u0435":
                filtered = sorted(filtered, key=lambda p: (p.get("discount") or 0), reverse=True)
            elif sort_by == "\u041f\u043e \u0446\u0435\u043d\u0435 \u2191":
                filtered = sorted(filtered, key=lambda p: (p.get("price") if p.get("price") is not None else float("inf")))
            elif sort_by == "\u041f\u043e \u0446\u0435\u043d\u0435 \u2193":
                filtered = sorted(filtered, key=lambda p: (p.get("price") if p.get("price") is not None else -1), reverse=True)
            elif sort_by == "\u041f\u043e \u043d\u043e\u0432\u0438\u0437\u043d\u0435":
                filtered = sorted(filtered, key=lambda p: (p.get("id") or 0), reverse=True)

            st.markdown(CARD_CSS, unsafe_allow_html=True)
            if not filtered:
                st.info("\u041d\u0435\u0442 \u0442\u043e\u0432\u0430\u0440\u043e\u0432, \u043f\u043e\u0434\u0445\u043e\u0434\u044f\u0449\u0438\u0445 \u043f\u043e\u0434 \u0444\u0438\u043b\u044c\u0442\u0440.")
            else:
                render_grid(filtered, res_query, current_page, ncols=3)

            # Compact pagination via ul/li (no fabricated page numbers)
            st.markdown("---")
            has_next = current_page < total_pages

            def _page_url(p):
                return STREAMLIT_BASE_URL + "/?q=" + quote(res_query or "") + "&page=" + str(p)

            if current_page > 1:
                prev_li = '<li><a href="' + _page_url(current_page - 1) + '">\u25C0</a></li>'
            else:
                prev_li = '<li class="disabled"><span>\u25C0</span></li>'
            if has_next:
                next_li = '<li><a href="' + _page_url(current_page + 1) + '">\u25B6</a></li>'
            else:
                next_li = '<li class="disabled"><span>\u25B6</span></li>'
            cur_li = '<li class="current"><span>' + str(current_page) + "</span></li>"

            st.markdown(
                '<ul class="pagination">' + prev_li + cur_li + next_li + "</ul>",
                unsafe_allow_html=True,
            )

if __name__ == "__main__":
    main()
