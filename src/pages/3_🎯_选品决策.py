"""
选品决策页面
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
from dotenv import load_dotenv
load_dotenv()

from src.database.connection import get_db_manager
from src.analytics.product_selection import ProductSelectionAnalyzer
from src.cache.redis_client import CacheTTL
from src.utils.helpers import get_overseas_shop_ids, format_currency, is_demo_mode

st.set_page_config(page_title="选品决策", page_icon="🎯", layout="wide")
st.title("🎯 选品决策")
st.caption("基于多维度评分推荐高潜力产品，支持创业选品决策")

# ── 筛选器 ────────────────────────────────────────────────────────────────────
with st.expander("⚙️ 筛选条件", expanded=True):
    c1, c2, c3 = st.columns(3)
    with c1:
        all_shops = get_overseas_shop_ids()
        selected_shops = st.multiselect("仓库（留空=全部）", all_shops,
                                        format_func=lambda x: f"仓库{x}")
    with c2:
        min_profit = st.slider("最低利润率 (%)", 0, 50, 10)
    with c3:
        limit = st.selectbox("显示数量", [10, 20, 50], index=1)

shop_ids = selected_shops if selected_shops else all_shops

if st.button("🔍 开始分析", type="primary", use_container_width=True):
    st.cache_data.clear()

# ── 加载数据 ──────────────────────────────────────────────────────────────────
@st.cache_data(ttl=CacheTTL.HOT_PRODUCTS, show_spinner=False)
def _load(shop_ids_tuple, limit):
    db = get_db_manager()
    session = db.get_session()
    try:
        analyzer = ProductSelectionAnalyzer(session)
        return analyzer.get_recommendations(list(shop_ids_tuple), limit=limit)
    finally:
        session.close()

with st.spinner("分析中，请稍候..."):
    products = _load(tuple(shop_ids), limit)

# 按利润率过滤
products = [p for p in products if p['profit_rate'] * 100 >= min_profit]

if not products:
    st.warning("暂无符合条件的产品，请调整筛选条件")
    st.stop()

st.success(f"共找到 {len(products)} 个候选产品")

# ── 评分权重说明 ──────────────────────────────────────────────────────────────
with st.expander("📊 评分维度说明"):
    st.markdown("""
    | 维度 | 权重 | 说明 |
    |------|------|------|
    | 利润率 | 30% | >30%=满分，<10%=0分 |
    | 销量趋势 | 25% | 持续上升=满分，持续下降=0分 |
    | 竞争度 | 20% | 供应商数量越少得分越高 |
    | 资金周转率 | 15% | DOH越低得分越高（≤30天=满分） |
    | 供应商稳定性 | 10% | 历史合作次数越多得分越高 |
    """)

# ── 产品列表 ──────────────────────────────────────────────────────────────────
for idx, p in enumerate(products):
    score = p['total_score']
    score_color = "🟢" if score >= 70 else "🟡" if score >= 50 else "🔴"

    header = (
        f"{score_color} #{idx+1}  **{p['sku']}**  |  "
        f"{p['product_title'][:35]}{'...' if len(p['product_title'])>35 else ''}  |  "
        f"综合得分: **{score:.0f}**  |  利润率: **{p['profit_rate']*100:.1f}%**  |  "
        f"趋势: {p['trend_text']}"
    )

    with st.expander(header):
        col1, col2, col3 = st.columns([2, 2, 2])

        with col1:
            st.markdown("**📈 销售数据**")
            m1, m2, m3 = st.columns(3)
            m1.metric("3天", p['sales_3d'])
            m2.metric("7天", p['sales_7d'])
            m3.metric("30天", p['sales_30d'])
            st.metric("日均销量", f"{p['daily_avg']:.1f}")
            st.metric("可用库存", p['available_stock'])
            if p['doh']:
                doh_color = "🟢" if p['doh'] <= 30 else "🟡" if p['doh'] <= 60 else "🔴"
                st.metric("DOH", f"{doh_color} {p['doh']:.0f} 天")

        with col2:
            st.markdown("**💰 成本利润**")
            st.metric("利润率", f"{p['profit_rate']*100:.1f}%")
            st.metric("采购价", f"¥{p['purchase_price']:.2f}")
            st.markdown(f"**推荐理由：** {p['recommendation']}")

            # 雷达图
            categories = ['利润率', '销量趋势', '竞争度', '周转率', '供应商']
            values = [
                p['scores']['profit'],
                p['scores']['trend'],
                p['scores']['competition'],
                p['scores']['turnover'],
                p['scores']['supplier'],
            ]
            fig = go.Figure(go.Scatterpolar(
                r=values + [values[0]],
                theta=categories + [categories[0]],
                fill='toself',
                fillcolor='rgba(52,152,219,0.2)',
                line=dict(color='#3498db'),
            ))
            fig.update_layout(
                polar=dict(radialaxis=dict(range=[0, 100])),
                height=250, margin=dict(l=30, r=30, t=30, b=30),
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True, key=f"radar_{p['products_id']}_{p['products_options_values_id']}")

        with col3:
            st.markdown("**🏭 供应商信息**")
            supplier_name = p['supplier_name']
            contact = p['contact_name']
            phone = p['phone']
            email = p['email']
            wechat = p['wechat']

            if is_demo_mode():
                supplier_name = supplier_name[:1] + '***' if supplier_name else '***'
                phone = phone[:3] + '****' + phone[-4:] if len(phone) >= 7 else '***'
                email = '***@***.com'
                wechat = '***'

            st.text(f"供应商：{supplier_name}")
            st.text(f"联系人：{contact}")
            st.text(f"电话：{phone}")
            st.text(f"邮箱：{email}")
            st.text(f"微信：{wechat}")

            contact_info = f"供应商：{supplier_name}\n联系人：{contact}\n电话：{phone}\n邮箱：{email}\n微信：{wechat}"
            st.code(contact_info, language=None)
