"""
供应商分析页面
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from dotenv import load_dotenv
load_dotenv()

from src.database.connection import get_db_manager
from src.analytics.supplier_evaluation import SupplierEvaluator
from src.cache.redis_client import CacheTTL
from src.utils.helpers import is_demo_mode

st.set_page_config(page_title="供应商分析", page_icon="🏭", layout="wide")
st.title("🏭 供应商分析")
st.caption("供应商综合评估、对比分析、联系信息管理")


def _mask(v, keep=2):
    if not v:
        return ''
    return v[:keep] + '*' * max(0, len(v) - keep)


@st.cache_data(ttl=CacheTTL.SUPPLIER, show_spinner=False)
def _load_suppliers():
    db = get_db_manager()
    session = db.get_session()
    try:
        return SupplierEvaluator(session).get_all_suppliers()
    finally:
        session.close()


@st.cache_data(ttl=CacheTTL.SUPPLIER, show_spinner=False)
def _evaluate(supplier_id):
    db = get_db_manager()
    session = db.get_session()
    try:
        return SupplierEvaluator(session).evaluate(supplier_id)
    finally:
        session.close()


# ── 供应商列表 ────────────────────────────────────────────────────────────────
tab1, tab2 = st.tabs(["📋 供应商列表", "🔍 详细评估"])

with tab1:
    if st.button("🔄 刷新", key="refresh_list"):
        st.cache_data.clear()

    with st.spinner("加载供应商..."):
        suppliers = _load_suppliers()

    if not suppliers:
        st.warning("暂无供应商数据")
        st.stop()

    # 批量评估（取前30个）
    eval_results = []
    progress = st.progress(0, text="评估中...")
    batch = suppliers[:30]
    for i, s in enumerate(batch):
        ev = _evaluate(s['id'])
        eval_results.append({
            '供应商': s['supplier_name'] if not is_demo_mode() else _mask(s['supplier_name'], 1),
            '联系人': s['contact_name'] if not is_demo_mode() else _mask(s['contact_name'], 1),
            '电话': s['phone'] if not is_demo_mode() else (s['phone'][:3]+'****'+s['phone'][-4:] if len(s['phone'])>=7 else '***'),
            '微信': s['wechat'] if not is_demo_mode() else '***',
            '合作产品数': s['product_count'],
            '合作次数': ev['purchase_data']['total_orders'],
            '总采购额': f"¥{ev['purchase_data']['total_amount']:,.0f}",
            '综合得分': ev['total_score'],
            '等级': ev['grade'],
        })
        progress.progress((i + 1) / len(batch), text=f"评估中 {i+1}/{len(batch)}...")
    progress.empty()

    df = pd.DataFrame(eval_results)
    st.dataframe(
        df.sort_values('综合得分', ascending=False),
        use_container_width=True,
        hide_index=True,
    )

    # 等级分布图
    grade_counts = df['等级'].value_counts().reset_index()
    grade_counts.columns = ['等级', '数量']
    color_map = {'A': '#27ae60', 'B': '#2980b9', 'C': '#f39c12', 'D': '#e74c3c'}
    fig = px.bar(grade_counts, x='等级', y='数量', color='等级',
                 color_discrete_map=color_map, title='供应商等级分布')
    fig.update_layout(height=300, showlegend=False)
    st.plotly_chart(fig, use_container_width=True, key="grade_dist")


with tab2:
    with st.spinner("加载供应商列表..."):
        suppliers = _load_suppliers()

    supplier_options = {s['supplier_name']: s['id'] for s in suppliers}
    selected_name = st.selectbox("选择供应商", list(supplier_options.keys()))

    if selected_name:
        supplier_id = supplier_options[selected_name]
        supplier_info = next(s for s in suppliers if s['id'] == supplier_id)

        with st.spinner("评估中..."):
            ev = _evaluate(supplier_id)

        col1, col2 = st.columns([1, 2])

        with col1:
            st.markdown("### 基本信息")
            demo = is_demo_mode()
            st.text(f"供应商：{supplier_info['supplier_name'] if not demo else _mask(supplier_info['supplier_name'],1)}")
            st.text(f"联系人：{supplier_info['contact_name'] if not demo else _mask(supplier_info['contact_name'],1)}")
            st.text(f"电话：{supplier_info['phone'] if not demo else '***'}")
            st.text(f"邮箱：{supplier_info['email'] if not demo else '***'}")
            st.text(f"微信：{supplier_info['wechat'] if not demo else '***'}")

            st.divider()
            st.markdown("### 综合评分")
            color = ev['grade_color']
            st.markdown(
                f"<h1 style='color:{color};text-align:center'>{ev['total_score']:.0f}</h1>"
                f"<h3 style='color:{color};text-align:center'>等级 {ev['grade']}</h3>"
                f"<p style='text-align:center'>{ev['grade_desc']}</p>",
                unsafe_allow_html=True,
            )

            st.divider()
            st.markdown("### 合作数据")
            st.metric("合作次数", ev['purchase_data']['total_orders'])
            st.metric("总采购额", f"¥{ev['purchase_data']['total_amount']:,.0f}")
            st.metric("平均采购价", f"¥{ev['purchase_data']['avg_price']:.2f}")

        with col2:
            # 雷达图
            categories = ['价格竞争力', '质量稳定性', '交期准时率', '合作稳定性', '响应速度']
            values = [
                ev['scores']['price'],
                ev['scores']['quality'],
                ev['scores']['delivery'],
                ev['scores']['stability'],
                ev['scores']['response'],
            ]
            fig = go.Figure(go.Scatterpolar(
                r=values + [values[0]],
                theta=categories + [categories[0]],
                fill='toself',
                fillcolor=f"rgba(39,174,96,0.2)",
                line=dict(color='#27ae60', width=2),
                name='评分',
            ))
            fig.update_layout(
                polar=dict(radialaxis=dict(range=[0, 100], tickfont=dict(size=10))),
                title=f"{selected_name} 综合评估雷达图",
                height=400,
            )
            st.plotly_chart(fig, use_container_width=True, key="supplier_radar")

            # 各维度得分条形图
            score_df = pd.DataFrame({
                '维度': categories,
                '得分': values,
            })
            fig2 = px.bar(score_df, x='得分', y='维度', orientation='h',
                          color='得分', color_continuous_scale='RdYlGn',
                          range_color=[0, 100], title='各维度得分')
            fig2.update_layout(height=300, coloraxis_showscale=False)
            st.plotly_chart(fig2, use_container_width=True, key="supplier_scores")
