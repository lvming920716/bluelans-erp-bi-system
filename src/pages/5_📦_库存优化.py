"""
库存优化页面
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from dotenv import load_dotenv
load_dotenv()

from src.database.connection import get_db_manager
from src.analytics.inventory_optimizer import InventoryOptimizer
from src.cache.redis_client import CacheTTL
from src.utils.helpers import get_overseas_shop_ids, format_currency

st.set_page_config(page_title="库存优化", page_icon="📦", layout="wide")
st.title("📦 库存优化")
st.caption("补货建议 · 滞销预警 · 资金占用分析")

# 筛选器
c1, c2 = st.columns([3, 1])
with c1:
    all_shops = get_overseas_shop_ids()
    selected = st.multiselect("仓库筛选（留空=全部）", all_shops, format_func=lambda x: f"仓库{x}")
with c2:
    st.write("")
    if st.button("🔄 刷新", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

shop_ids = selected if selected else None


@st.cache_data(ttl=CacheTTL.INVENTORY, show_spinner=False)
def _load(shop_ids_key):
    db = get_db_manager()
    session = db.get_session()
    try:
        opt = InventoryOptimizer(session)
        return {
            'summary': opt.get_inventory_summary(list(shop_ids_key) if shop_ids_key else None),
            'replenish': opt.get_replenishment_suggestions(list(shop_ids_key) if shop_ids_key else None),
            'slow': opt.get_slow_moving(list(shop_ids_key) if shop_ids_key else None),
        }
    finally:
        session.close()


with st.spinner("加载库存数据..."):
    data = _load(tuple(shop_ids) if shop_ids else ())

summary = data['summary']
replenish = data['replenish']
slow = data['slow']

# 概览指标
c1, c2, c3, c4 = st.columns(4)
c1.metric("在库SKU数", f"{summary['total_skus']:,}")
c2.metric("总库存量", f"{summary['total_stock']:,}")
c3.metric("库存资金占用", format_currency(summary['total_capital']))
c4.metric("平均DOH", f"{summary['avg_doh']:.0f} 天")

st.divider()

tab1, tab2, tab3 = st.tabs(["🚨 补货建议", "⚠️ 滞销预警", "💰 资金占用分析"])

# ── Tab1: 补货建议 ─────────────────────────────────────────────────────────────
with tab1:
    high = [r for r in replenish if r['urgency'] == 'high']
    medium = [r for r in replenish if r['urgency'] == 'medium']

    st.markdown(f"**紧急补货（DOH<15天）：{len(high)} 个SKU** | **普通补货（DOH<30天）：{len(medium)} 个SKU**")

    if not replenish:
        st.success("当前无需补货")
    else:
        df = pd.DataFrame([{
            '紧急度': '🔴 紧急' if r['urgency'] == 'high' else '🟡 普通',
            'SKU': r['sku'],
            '产品': r['product_title'][:30] + '...' if len(r['product_title']) > 30 else r['product_title'],
            '仓库': r['shop_name'],
            'DOH': r['doh'],
            '日均销量': r['daily_avg'],
            '可用库存': r['available_num'],
            '在途': r['on_the_way'],
            '建议补货': r['suggest_qty'],
            '采购价(¥)': r['purchase_price'],
            '趋势': r['trend_text'],
        } for r in replenish])

        st.dataframe(df, use_container_width=True, hide_index=True,
                     column_config={
                         'DOH': st.column_config.NumberColumn(format="%.1f 天"),
                         '日均销量': st.column_config.NumberColumn(format="%.1f"),
                     })

        # DOH 分布图
        doh_df = pd.DataFrame([{'SKU': r['sku'][:15], 'DOH': r['doh'], '紧急度': r['urgency']} for r in replenish[:20]])
        fig = px.bar(doh_df, x='SKU', y='DOH', color='紧急度',
                     color_discrete_map={'high': '#e74c3c', 'medium': '#f39c12'},
                     title='TOP20 低库存SKU - DOH分布')
        fig.add_hline(y=15, line_dash='dash', line_color='red', annotation_text='紧急线(15天)')
        fig.add_hline(y=30, line_dash='dash', line_color='orange', annotation_text='预警线(30天)')
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True, key="replenish_doh")

# ── Tab2: 滞销预警 ─────────────────────────────────────────────────────────────
with tab2:
    if not slow:
        st.success("当前无滞销产品")
    else:
        st.warning(f"发现 {len(slow)} 个滞销SKU，资金占用合计：{format_currency(sum(r['capital_occupied'] for r in slow))}")

        df2 = pd.DataFrame([{
            'SKU': r['sku'],
            '产品': r['product_title'][:30],
            '仓库': r['shop_name'],
            'DOH': r['doh'],
            '库存量': r['available_num'],
            '日均销量': r['daily_avg'],
            '30天销量': r['sales_30d'],
            '趋势': r['trend_text'],
            '采购价(¥)': r['purchase_price'],
            '资金占用(¥)': r['capital_occupied'],
            '建议处理': r['suggested_action'],
        } for r in slow])

        st.dataframe(df2, use_container_width=True, hide_index=True)

        # TOP10 资金占用图
        top10 = sorted(slow, key=lambda x: x['capital_occupied'], reverse=True)[:10]
        fig2 = go.Figure(go.Bar(
            x=[r['capital_occupied'] for r in top10],
            y=[r['sku'][:20] for r in top10],
            orientation='h',
            marker_color='#e74c3c',
            text=[f"¥{r['capital_occupied']:,.0f}" for r in top10],
            textposition='outside',
        ))
        fig2.update_layout(title='TOP10 滞销SKU资金占用', height=350, margin=dict(l=150, r=60, t=40, b=40))
        st.plotly_chart(fig2, use_container_width=True, key="slow_capital")

# ── Tab3: 资金占用 ─────────────────────────────────────────────────────────────
with tab3:
    all_items = replenish + slow
    if not all_items:
        st.info("暂无数据")
    else:
        # 按仓库汇总资金占用
        shop_capital = {}
        for r in all_items:
            name = r.get('shop_name', '未知')
            shop_capital[name] = shop_capital.get(name, 0) + r.get('capital_occupied', 0)

        if shop_capital:
            fig3 = px.pie(
                values=list(shop_capital.values()),
                names=list(shop_capital.keys()),
                title='各仓库资金占用分布',
            )
            fig3.update_layout(height=400)
            st.plotly_chart(fig3, use_container_width=True, key="capital_pie")
