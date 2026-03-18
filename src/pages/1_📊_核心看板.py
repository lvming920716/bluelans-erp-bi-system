"""
核心看板页面
功能：关键指标、热销产品TOP10（含供应商联系信息）、订单趋势、海外仓分布
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
from dotenv import load_dotenv
load_dotenv()

from src.database.connection import get_db_manager
from src.cache.redis_client import get_redis_client, CacheKeys, CacheTTL
from src.data_processing.aggregation import (
    get_hot_products, get_order_trend,
    get_warehouse_distribution, get_dashboard_metrics,
)
from src.data_processing.profit_calculator import ProfitCalculator
from src.data_processing.sales_calculator import TREND_TEXT
from src.components.charts import (
    create_order_trend_chart, create_revenue_trend_chart,
    create_warehouse_distribution_chart, create_warehouse_revenue_chart,
    create_profit_rate_gauge,
)
from src.components.metrics import trend_badge
from src.utils.helpers import get_overseas_shop_ids, format_currency, is_demo_mode
from src.utils.config_loader import ConfigLoader

st.set_page_config(page_title="核心看板", page_icon="📊", layout="wide")

# ── 工具函数 ──────────────────────────────────────────────────────────────────

def _mask(value: str, keep: int = 3) -> str:
    """脱敏：保留前N位，其余替换为*"""
    if not value:
        return ''
    return value[:keep] + '*' * max(0, len(value) - keep)


def _desensitize(product: dict) -> dict:
    """演示模式下脱敏供应商信息"""
    if not is_demo_mode():
        return product
    p = product.copy()
    p['supplier_name'] = _mask(p.get('supplier_name', ''), 1)
    p['contact_name'] = _mask(p.get('contact_name', ''), 1)
    p['phone'] = p['phone'][:3] + '****' + p['phone'][-4:] if len(p.get('phone', '')) >= 7 else '***'
    p['email'] = _mask(p.get('email', '').split('@')[0], 1) + '@***' if '@' in p.get('email', '') else '***'
    p['wechat'] = _mask(p.get('wechat', ''), 2)
    p['purchase_price'] = round(p.get('purchase_price', 0) * 0.9, 2)  # 轻微噪声
    return p


@st.cache_data(ttl=CacheTTL.HOT_PRODUCTS, show_spinner=False)
def _load_hot_products(shop_ids_tuple, days):
    db = get_db_manager()
    session = db.get_session()
    try:
        return get_hot_products(session, list(shop_ids_tuple), days=days)
    finally:
        session.close()


@st.cache_data(ttl=CacheTTL.METRICS, show_spinner=False)
def _load_metrics(shop_ids_tuple):
    db = get_db_manager()
    session = db.get_session()
    try:
        return get_dashboard_metrics(session, list(shop_ids_tuple))
    finally:
        session.close()


@st.cache_data(ttl=CacheTTL.METRICS, show_spinner=False)
def _load_trend(shop_ids_tuple, days):
    db = get_db_manager()
    session = db.get_session()
    try:
        return get_order_trend(session, list(shop_ids_tuple), days=days)
    finally:
        session.close()


@st.cache_data(ttl=CacheTTL.METRICS, show_spinner=False)
def _load_warehouse_dist(shop_ids_tuple, days):
    db = get_db_manager()
    session = db.get_session()
    try:
        return get_warehouse_distribution(session, list(shop_ids_tuple), days=days)
    finally:
        session.close()


@st.cache_data(ttl=CacheTTL.HOT_PRODUCTS, show_spinner=False)
def _load_profit_rate(products_id, products_options_values_id, shop_ids_tuple):
    db = get_db_manager()
    session = db.get_session()
    try:
        calc = ProfitCalculator(session)
        return calc.get_profit_rate(products_id, products_options_values_id, list(shop_ids_tuple))
    finally:
        session.close()


# ── 页面主体 ──────────────────────────────────────────────────────────────────

st.title("📊 核心看板")

# 顶部筛选器
col1, col2, col3 = st.columns([2, 2, 1])
with col1:
    date_range = st.selectbox("时间范围", ["最近7天", "最近30天", "最近90天"], index=1)
with col2:
    all_shop_ids = get_overseas_shop_ids()
    selected_shops = st.multiselect(
        "仓库筛选（留空=全部）",
        options=all_shop_ids,
        default=[],
        format_func=lambda x: f"仓库{x}",
    )
with col3:
    st.write("")
    if st.button("🔄 刷新数据", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

shop_ids = tuple(selected_shops if selected_shops else all_shop_ids)
days_map = {"最近7天": 7, "最近30天": 30, "最近90天": 90}
days = days_map[date_range]

if is_demo_mode():
    st.info("🔒 演示模式：供应商联系方式和价格已脱敏")

st.divider()

# ── 关键指标卡片 ──────────────────────────────────────────────────────────────
with st.spinner("加载指标..."):
    metrics = _load_metrics(shop_ids)

c1, c2, c3, c4 = st.columns(4)
with c1:
    delta_pct = ""
    if metrics['yesterday_orders'] > 0:
        delta_pct = f"{(metrics['today_orders'] - metrics['yesterday_orders']) / metrics['yesterday_orders'] * 100:+.1f}%"
    st.metric("今日订单", f"{metrics['today_orders']:,}", delta=delta_pct or None, delta_color="normal")
with c2:
    st.metric("近30天销售额", format_currency(metrics['month_revenue']))
with c3:
    color = "normal" if metrics['profit_rate'] >= 10 else "inverse"
    st.metric("近30天利润率", f"{metrics['profit_rate']:.1f}%", delta_color=color)
with c4:
    st.metric("近7天销售额", format_currency(metrics['week_revenue']))

st.divider()

# ── 热销产品 TOP 10 ───────────────────────────────────────────────────────────
st.subheader(f"🔥 热销产品 TOP 10（{date_range}）")

with st.spinner("加载热销产品..."):
    hot_products = _load_hot_products(shop_ids, days)

if not hot_products:
    st.warning("暂无销售数据，请检查数据库连接和仓库筛选条件")
else:
    for idx, product in enumerate(hot_products):
        product = _desensitize(product)
        profit_rate = _load_profit_rate(
            product['products_id'],
            product['products_options_values_id'],
            shop_ids,
        )
        trend_flag = 1 if product['sales_7d'] > product['sales_30d'] / 30 * 7 else 0

        label = (
            f"#{idx+1}  {product['sku']}  |  "
            f"{product['product_title'][:40]}{'...' if len(product['product_title']) > 40 else ''}  |  "
            f"30天销量: {product['sales_30d']:,}  |  "
            f"利润率: {profit_rate*100:.1f}%"
        )
        with st.expander(label):
            left, mid, right = st.columns([1, 2, 2])

            with left:
                st.markdown(f"**SKU:** `{product['sku']}`")
                st.markdown(f"**产品ID:** {product['products_id']}")

            with mid:
                st.markdown("**📈 销售数据**")
                sc1, sc2, sc3 = st.columns(3)
                sc1.metric("3天销量", product['sales_3d'])
                sc2.metric("7天销量", product['sales_7d'])
                sc3.metric("30天销量", product['sales_30d'])
                st.markdown(f"销售额：{format_currency(product['total_revenue'])}")
                st.markdown(f"利润率：**{profit_rate*100:.1f}%**")

            with right:
                st.markdown("**🏭 供应商信息**")
                st.text(f"供应商：{product['supplier_name']}")
                st.text(f"联系人：{product['contact_name']}")
                st.text(f"电话：{product['phone']}")
                st.text(f"邮箱：{product['email']}")
                st.text(f"微信：{product['wechat']}")
                st.text(f"采购价：¥{product['purchase_price']:.2f}")

                contact_text = (
                    f"供应商：{product['supplier_name']}\n"
                    f"联系人：{product['contact_name']}\n"
                    f"电话：{product['phone']}\n"
                    f"邮箱：{product['email']}\n"
                    f"微信：{product['wechat']}"
                )
                st.code(contact_text, language=None)

st.divider()

# ── 趋势图 ────────────────────────────────────────────────────────────────────
with st.spinner("加载趋势数据..."):
    trend_data = _load_trend(shop_ids, days)

col_left, col_right = st.columns(2)
with col_left:
    st.plotly_chart(create_order_trend_chart(trend_data), use_container_width=True, key="order_trend")
with col_right:
    st.plotly_chart(create_revenue_trend_chart(trend_data), use_container_width=True, key="revenue_trend")

st.divider()

# ── 海外仓分布 ────────────────────────────────────────────────────────────────
st.subheader("🌍 海外仓出单分布")

with st.spinner("加载仓库数据..."):
    dist_data = _load_warehouse_dist(shop_ids, days)

tab1, tab2 = st.tabs(["出单量分布", "销售额对比"])
with tab1:
    st.plotly_chart(create_warehouse_distribution_chart(dist_data), use_container_width=True, key="warehouse_dist")
with tab2:
    st.plotly_chart(create_warehouse_revenue_chart(dist_data), use_container_width=True, key="warehouse_revenue")
