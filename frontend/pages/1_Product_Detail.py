"""Product Detail page - loaded via URL query param ?id=NNN."""
import sys
import os
import html
from urllib.parse import quote, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st

from api.client import get_client, APIError
from config import STREAMLIT_BASE_URL
from utils import display_discount, format_price_per_measure

st.set_page_config(
    page_title="Product Detail - Shop Intelligence",
    page_icon="\U0001F4E6",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DETAIL_CSS = """
<style>
.detail-title { font-size: 1.6rem; font-weight: 700; color: #222; margin: 0.2rem 0 0.6rem 0; line-height: 1.3; }
.detail-img-box { height: 300px; width: 100%; overflow: hidden; display: flex; align-items: center; justify-content: center; background: #f7f7f7; border-radius: 10px; border: 1px solid #e2e2e2; }
.detail-img-box img { max-height: 300px; max-width: 100%; object-fit: contain; }
.detail-img-empty { color: #ccc; font-size: 48px; }
.price-current { font-size: 30px; font-weight: 800; color: #1a73e8; }
.price-old { font-size: 16px; color: #999; text-decoration: line-through; margin-left: 10px; }
.discount-badge { display: inline-block; background: #e8f0fe; color: #1a73e8; font-weight: 700; border-radius: 6px; padding: 2px 8px; font-size: 13px; margin-left: 10px; }
.price-unit { font-size: 14px; color: #666; margin-left: 10px; }
.field-label { color: #666; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; margin-top: 4px; }
.field-value { color: #222; font-size: 15px; margin-bottom: 6px; }
.kv-row { font-size: 14px; margin: 2px 0; line-height: 1.4; }
.kv-key { color: #666; font-weight: 600; }
.kv-val { color: #222; }
.kv-compact table { font-size: 13px; }
.badge { display: inline-block; background: #f1f3f4; color: #333; border-radius: 999px; padding: 2px 10px; font-size: 12px; margin: 2px 4px 2px 0; }
#stSidebarNavItems { display: none; }
#stSidebar { display: none; }
#stSidebarContent { display: none; }
[data-testid="stSidebarCollapsedControl"] { display: none; }
</style>
"""


def _fmt_dt(value):
    if not value:
        return None
    try:
        return value.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(value)


_MONTHS_RU = {
    1: "\u044f\u043d\u0432\u0430\u0440\u044f", 2: "\u0444\u0435\u0432\u0440\u0430\u043b\u044f",
    3: "\u043c\u0430\u0440\u0442\u0430", 4: "\u0430\u043f\u0440\u0435\u043b\u044f",
    5: "\u043c\u0430\u044f", 6: "\u0438\u044e\u043d\u044f",
    7: "\u0438\u044e\u043b\u044f", 8: "\u0430\u0432\u0433\u0443\u0441\u0442\u0430",
    9: "\u0441\u0435\u043d\u0442\u044f\u0431\u0440\u044f", 10: "\u043e\u043a\u0442\u044f\u0431\u0440\u044f",
    11: "\u043d\u043e\u044f\u0431\u0440\u044f", 12: "\u0434\u0435\u043a\u0430\u0431\u0440\u044f",
}


def _fmt_date_ru(value):
    if not value:
        return None
    if isinstance(value, str):
        s = value.strip()
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y"):
            try:
                from datetime import datetime as _dt
                dt = _dt.strptime(s[:10], "%Y-%m-%d") if "-" in s[:4] else _dt.strptime(s, fmt)
                # normalize
                dt = _dt.strptime(s[:10], "%Y-%m-%d")
                return f"{dt.day} {_MONTHS_RU[dt.month]} {dt.year}"
            except Exception:
                continue
        return s
    try:
        return f"{value.day} {_MONTHS_RU[value.month]} {value.year}"
    except Exception:
        return str(value)


def _md_cell(value):
    return html.escape(str(value)).replace("|", "\\|")


def _field(label, value):
    if value is None or value == "":
        return
    st.markdown('<div class="field-label">' + html.escape(str(label)) + '</div>', unsafe_allow_html=True)
    st.markdown('<div class="field-value">' + html.escape(str(value)) + '</div>', unsafe_allow_html=True)


def _kv(label, value):
    if value is None or value == "":
        return
    st.markdown(
        '<div class="kv-row"><span class="kv-key">' + html.escape(str(label))
        + ':</span> <span class="kv-val">' + html.escape(str(value)) + '</span></div>',
        unsafe_allow_html=True,
    )


def _kv_table(rows):
    rows = [(k, v) for k, v in rows if v is not None and v != ""]
    if not rows:
        return
    body = "\n".join("| " + _md_cell(k) + " | " + _md_cell(v) + " |" for k, v in rows)
    st.markdown(
        "| \u0425\u0430\u0440\u0430\u043a\u0442\u0435\u0440\u0438\u0441\u0442\u0438\u043a\u0430 | \u0417\u043d\u0430\u0447\u0435\u043d\u0438\u0435 |\n|---|---|\n" + body,
        unsafe_allow_html=True,
    )


def _props_table(props):
    rows = []
    if isinstance(props, list):
        for p in props:
            if isinstance(p, dict):
                rows.append((p.get("name"), p.get("value")))
    _kv_table(rows)


def _nested(obj, *keys):
    cur = obj
    for k in keys:
        if isinstance(cur, dict):
            cur = cur.get(k)
        else:
            return None
    return cur


def _image_url(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("original_url_png", "original_url_webp", "url", "src"):
            v = value.get(key)
            if isinstance(v, str):
                return v
    return None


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


def _img_tag(url, extra=""):
    safe = _safe_url(url)
    if not safe:
        return ""
    return "<img src=\"" + html.escape(safe, quote=True) + "\" onerror=\"this.onerror=null;var s=this.src;if(s.endsWith('.webp')){this.src=s.slice(0,-5)}else{this.src=s+'.webp'}\"" + extra + " />"


client = get_client()

query_params = st.query_params
pid_str = query_params.get("id")
pid = None
if pid_str is not None:
    try:
        pid = int(pid_str)
    except (ValueError, TypeError):
        pid = None

if pid is None:
    pid = st.session_state.get("selected_product_id")
    manual_pid = st.number_input(
        "Product ID",
        min_value=1,
        value=pid if pid is not None else 1,
        step=1,
        key="manual_pid",
    )
    if st.button("Load", type="primary"):
        pid = manual_pid
        st.session_state["selected_product_id"] = pid
        st.rerun()
    if pid is None:
        pid = manual_pid

product = None
if pid is not None:
    with st.spinner("Loading product " + str(pid) + "..."):
        try:
            product = client.get_product(pid)
            st.session_state["current_product"] = product
        except APIError as exc:
            st.error("Failed to load product: " + str(exc))
            st.session_state.pop("current_product", None)
        except Exception as exc:
            st.error("Unexpected error: " + str(exc))
            st.session_state.pop("current_product", None)

if product is None:
    product = st.session_state.get("current_product")

back_url = STREAMLIT_BASE_URL
back_q = query_params.get("q")
back_p = query_params.get("page")
if back_q:
    back_url += "?q=" + quote(back_q)
    if back_p:
        back_url += "&page=" + quote(str(back_p))
st.markdown(
    '<a href="' + back_url + '" style="display:inline-block;padding:6px 12px;'
    'border:1px solid #ddd;border-radius:6px;text-decoration:none;color:#1a73e8;">'
    '\u2190 Back to Search</a>',
    unsafe_allow_html=True,
)

if product is not None:
    st.markdown(DETAIL_CSS, unsafe_allow_html=True)

    raw = product.get("raw_offer") or {}
    images = product.get("images") or []
    if not images and product.get("image_url"):
        images = [product.get("image_url")]

    title = product.get("title")
    _title_text = title if title else "\u0422\u043e\u0432\u0430\u0440 " + str(product.get("id"))
    st.markdown('<div class="detail-title">' + html.escape(str(_title_text)) + '</div>', unsafe_allow_html=True)

    col_img, col_info = st.columns([1, 2])

    with col_img:
        if images:
            sel = st.session_state.get("sel_img", 0)
            if sel is None or sel >= len(images):
                sel = 0
            if len(images) > 1:
                left, mid, right = st.columns([1, 8, 1])
                with left:
                    if st.button("\u25C0", key="img_prev", use_container_width=True):
                        st.session_state["sel_img"] = (sel - 1) % len(images)
                        st.rerun()
                with mid:
                    st.markdown(
                        '<div class="detail-img-box">' + _img_tag(images[sel]) + '</div>',
                        unsafe_allow_html=True,
                    )
                with right:
                    if st.button("\u25B6", key="img_next", use_container_width=True):
                        st.session_state["sel_img"] = (sel + 1) % len(images)
                        st.rerun()
                st.caption("\u0424\u043e\u0442\u043e " + str(sel + 1) + " \u0438\u0437 " + str(len(images)))
                thumbs = ""
                for i in range(len(images)):
                    border = "border:2px solid #1a73e8;" if i == sel else "border:2px solid #e0e0e0;"
                    thumbs += (
                        '<div style="flex:0 0 56px;height:56px;margin-right:6px;'
                        'border-radius:6px;padding:2px;' + border + '">'
                        + _img_tag(images[i], ' style="width:100%;height:52px;object-fit:contain;"')
                        + '</div>'
                    )
                st.markdown(
                    '<div style="display:flex;overflow-x:auto;max-width:100%;padding-bottom:4px;">'
                    + thumbs + '</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="detail-img-box">' + _img_tag(images[0]) + '</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                '<div class="detail-img-box detail-img-empty">\U0001F4F7</div>',
                unsafe_allow_html=True,
            )

    with col_info:
        price = product.get("price")
        currency = product.get("currency") or ""
        old_price = product.get("old_price")
        discount = product.get("discount")

        if price is not None:
            is_red = product.get("is_red_price")
            has_promo = bool(product.get("old_price")) or (product.get("discount") or 0) > 0
            price_html = '<div>'
            if is_red and has_promo:
                price_html += '<div style="color:#d93025;font-weight:700;font-size:13px;margin-bottom:2px;">\U0001F525 \u0410\u043a\u0446\u0438\u043e\u043d\u043d\u0430\u044f \u0446\u0435\u043d\u0430</div>'
            price_html += '<span class="price-current"> ' + html.escape(str(price)) + " " + html.escape(str(currency)) + "</span>"
            if old_price:
                price_html += '<span class="price-old">' + html.escape(str(old_price)) + " " + html.escape(str(currency)) + "</span>"
            disc = display_discount(old_price, price, discount)
            if disc:
                price_html += '<span class="discount-badge">-' + html.escape(str(disc)) + "%</span>"
            price_html += "</div>"

            pd = product.get("price_details") if isinstance(product.get("price_details"), dict) else {}
            measure_info = product.get("measure") if isinstance(product.get("measure"), dict) else {}
            enabled_amount = bool(measure_info.get("is_enabled_price_per_amount"))
            if enabled_amount and pd.get("price_per_amount"):
                ppm = pd.get("price_per_amount")
                unit = measure_info.get("measure")
            else:
                ppm = pd.get("price_per_measure")
                unit = measure_info.get("price_net_measure") or measure_info.get("measure")
            ppm_txt = format_price_per_measure(ppm, currency, unit)
            if ppm_txt:
                price_html += '<div style="font-size:12px;color:#666;margin-top:2px;">' + html.escape(ppm_txt) + '</div>'
            st.markdown(price_html, unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="field-value"> \u0426\u0435\u043d\u0430 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0430</div>',
                unsafe_allow_html=True,
            )

        _kv("\u0411\u0440\u0435\u043d\u0434", product.get("brand"))

        rating = product.get("rating")
        if isinstance(rating, dict) and rating.get("rating") is not None:
            cnt = rating.get("count")
            txt = "\u2605 " + str(rating.get("rating"))
            if cnt is not None:
                txt += " (" + str(cnt) + " \u043e\u0442\u0437\u044b\u0432\u043e\u0432)"
            _kv("\u0420\u0435\u0439\u0442\u0438\u043d\u0433", txt)

        _kv("\u041c\u0430\u0433\u0430\u0437\u0438\u043d", product.get("shop"))
        _kv("\u041f\u0440\u043e\u0434\u0430\u0432\u0435\u0446", product.get("seller"))
        _kv("\u0421\u0442\u0440\u0430\u043d\u0430", product.get("country"))

        url = _safe_url(product.get("url"))
        if url:
            st.markdown(
                '<div class="kv-row"><span class="kv-key">\u0421\u0441\u044b\u043b\u043a\u0430:</span> <a href="' + html.escape(url, quote=True)
                + '" target="_blank" rel="noopener noreferrer">\u041e\u0442\u043a\u0440\u044b\u0442\u044c \u043d\u0430 emall.by \u2197</a></div>',
                unsafe_allow_html=True,
            )


        # Action buttons
        fav_key = "fav_" + str(product.get("id"))
        track_key = "track_" + str(product.get("id"))
        if fav_key not in st.session_state:
            st.session_state[fav_key] = False
        if track_key not in st.session_state:
            st.session_state[track_key] = False
        btn_cols = st.columns([1, 1, 4])
        with btn_cols[0]:
            if st.button("\u2605 \u0412 \u0438\u0437\u0431\u0440\u0430\u043d\u043d\u043e\u0435" if not st.session_state[fav_key] else "\u2605 \u0412 \u0438\u0437\u0431\u0440\u0430\u043d\u043d\u043e\u0435 \u2713"):
                st.session_state[fav_key] = not st.session_state[fav_key]
                st.rerun()
        with btn_cols[1]:
            if st.button("\U0001F514 \u0421\u043b\u0435\u0434\u0438\u0442\u044c \u0437\u0430 \u0446\u0435\u043d\u043e\u0439" if not st.session_state[track_key] else "\U0001F514 \u041e\u0442\u0441\u043b\u0435\u0436\u0438\u0432\u0430\u0435\u0442\u0441\u044f \u2713"):
                st.session_state[track_key] = not st.session_state[track_key]
                st.rerun()
        if st.session_state[fav_key]:
            st.caption("\u0422\u043e\u0432\u0430\u0440 \u0434\u043e\u0431\u0430\u0432\u043b\u0435\u043d \u0432 \u0438\u0437\u0431\u0440\u0430\u043d\u043d\u043e\u0435 (\u043b\u043e\u043a\u0430\u043b\u044c\u043d\u043e, \u0431\u0435\u0437 \u0441\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0438\u044f).")
        if st.session_state[track_key]:
            st.caption("\u041e\u0442\u0441\u043b\u0435\u0436\u0438\u0432\u0430\u043d\u0438\u0435 \u0446\u0435\u043d\u044b \u0432\u043a\u043b\u044e\u0447\u0435\u043d\u043e (\u043b\u043e\u043a\u0430\u043b\u044c\u043d\u043e).")


    badges = product.get("badges")
    if badges:
        parts = []
        for b in badges:
            name = b.get("name") if isinstance(b, dict) else b
            if name:
                parts.append('<span class="badge">' + html.escape(str(name)) + "</span>")
        if parts:
            st.markdown("".join(parts), unsafe_allow_html=True)

    avail_rows = []
    if product.get("stock") is not None:
        avail_rows.append(("\u041e\u0441\u0442\u0430\u0442\u043e\u043a \u043d\u0430 \u0441\u043a\u043b\u0430\u0434\u0435", product.get("stock")))
    if product.get("max_available_count") is not None:
        avail_rows.append(("\u041c\u0430\u043a\u0441. \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e", product.get("max_available_count")))
    if product.get("bought_count") is not None:
        avail_rows.append(("\u041a\u0443\u043f\u043b\u0435\u043d\u043e", product.get("bought_count")))
    if product.get("basket_quantity") is not None:
        avail_rows.append(("\u0412 \u043a\u043e\u0440\u0437\u0438\u043d\u0435", product.get("basket_quantity")))
    if product.get("sold_by_weight") is not None:
        avail_rows.append(("\u041f\u0440\u043e\u0434\u0430\u0436\u0430 \u043d\u0430 \u0432\u0435\u0441", "\u0414\u0430" if product.get("sold_by_weight") else "\u041d\u0435\u0442"))
    if avail_rows:
        st.subheader("\U0001F6D2 \u041d\u0430\u043b\u0438\u0447\u0438\u0435 \u0438 \u043f\u0440\u043e\u0434\u0430\u0436\u0438")
        _kv_table(avail_rows)

    dd = product.get("delivery_dates")
    if isinstance(dd, dict) and any(dd.get(k) is not None for k in ("warehouse", "delivery", "express")):
        st.subheader("\U0001F69A \u0414\u043e\u0441\u0442\u0430\u0432\u043a\u0430")
        _kv_table([
            ("\u0421\u043e \u0441\u043a\u043b\u0430\u0434\u0430", _fmt_date_ru(dd.get("warehouse"))),
            ("\u041e\u0431\u044b\u0447\u043d\u0430\u044f", _fmt_date_ru(dd.get("delivery"))),
            ("\u042d\u043a\u0441\u043f\u0440\u0435\u0441\u0441", _fmt_date_ru(dd.get("express"))),
        ])

    desc = product.get("description")
    comp = product.get("composition")
    store = product.get("storage_period")
    warr = product.get("warranty")
    if any([desc, comp, store, warr]):
        st.markdown("---")
        st.subheader("\U0001F4DD \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u0438 \u0441\u043e\u0441\u0442\u0430\u0432")
        _field("\u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435", desc)
        _field("\u0421\u043e\u0441\u0442\u0430\u0432", comp)
        _field("\u0423\u0441\u043b\u043e\u0432\u0438\u044f \u0445\u0440\u0430\u043d\u0435\u043d\u0438\u044f", store)
        _field("\u0413\u0430\u0440\u0430\u043d\u0442\u0438\u044f", warr)

    mfr = product.get("manufacturer_name")
    imp = product.get("importer_name")
    country = product.get("country")
    mark = product.get("mark_type")
    made_by = product.get("is_made_in_belarus")
    if any([mfr, imp, country, mark, made_by is not None]):
        st.markdown("---")
        st.subheader("\U0001F3ED \u041f\u0440\u043e\u0438\u0437\u0432\u043e\u0434\u0438\u0442\u0435\u043b\u044c \u0438 \u0438\u043c\u043f\u043e\u0440\u0442\u0451\u0440")
        _field("\u041f\u0440\u043e\u0438\u0437\u0432\u043e\u0434\u0438\u0442\u0435\u043b\u044c", mfr)
        _field("\u0418\u043c\u043f\u043e\u0440\u0442\u0451\u0440", imp)
        _field("\u0421\u0442\u0440\u0430\u043d\u0430 \u043f\u0440\u043e\u0438\u0441\u0445\u043e\u0436\u0434\u0435\u043d\u0438\u044f", country)
        _field("\u0422\u0438\u043f \u043c\u0430\u0440\u043a\u0438\u0440\u043e\u0432\u043a\u0438", mark)
        if made_by is not None:
            _field("\u0421\u0434\u0435\u043b\u0430\u043d\u043e \u0432 \u0411\u0435\u043b\u0430\u0440\u0443\u0441\u0438", "\u0414\u0430" if made_by else "\u041d\u0435\u0442")

    history = product.get("price_history") or []
    st.markdown("---")
    st.subheader("\U0001F4C8 \u0418\u0441\u0442\u043e\u0440\u0438\u044f \u0446\u0435\u043d")
    if history:
        prices = [h.get("price") for h in history if h.get("price") is not None]
        if prices:
            c1, c2, c3 = st.columns(3)
            current = price if price is not None else prices[-1]
            c1.metric("\u0422\u0435\u043a\u0443\u0449\u0430\u044f", str(current) + " " + currency)
            c2.metric("\u041c\u0438\u043d\u0438\u043c\u0443\u043c", str(min(prices)) + " " + currency)
            c3.metric("\u041c\u0430\u043a\u0441\u0438\u043c\u0443\u043c", str(max(prices)) + " " + currency)
        for h in history:
            rec = _fmt_dt(h.get("recorded_at")) or "\u2014"
            st.write("\U0001F4C5 " + rec + " \u2014  " + str(h.get("price")) + " " + currency)
        if len(history) > 1:
            import plotly.graph_objects as go
            dates = [h.get("recorded_at") for h in history]
            pr = [h.get("price") for h in history]
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=dates, y=pr, mode="lines+markers",
                    line=dict(color="#1a73e8", width=2),
                    marker=dict(size=8, color="#1a73e8"),
                    hovertemplate="%{x|%d.%m.%Y %H:%M}<br>\u0426\u0435\u043d\u0430: %{y} " + currency + "<extra></extra>",
                )
            )
            fig.update_layout(
                title="\u0426\u0435\u043d\u0430 \u0441\u043e \u0432\u0440\u0435\u043c\u0435\u043d\u0438",
                xaxis_title="\u0414\u0430\u0442\u0430",
                yaxis_title="\u0426\u0435\u043d\u0430",
                height=420,
                template="plotly_white",
                hovermode="x unified",
            )
            fig.update_xaxes(rangeslider_visible=True)
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("\u0418\u0441\u0442\u043e\u0440\u0438\u044f \u0446\u0435\u043d \u043e\u0442\u0441\u0443\u0442\u0441\u0442\u0432\u0443\u0435\u0442.")

else:
    st.info("No product ID provided.")
