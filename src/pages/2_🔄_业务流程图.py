"""
业务流程图页面
动态可视化 ERP 全流程，实时显示各节点数量
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from dotenv import load_dotenv
load_dotenv()

from src.database.connection import get_db_manager
from src.analytics.workflow_analyzer import WorkflowAnalyzer
from src.cache.redis_client import CacheTTL

st.set_page_config(page_title="业务流程图", page_icon="🔄", layout="wide")
st.title("🔄 ERP 业务流程图")
st.caption("从订单下单到客户签收的全链路可视化，实时显示各节点数据")

# ── 刷新控制 ──────────────────────────────────────────────────────────────────
col_r, col_v = st.columns([6, 1])
with col_v:
    if st.button("🔄 刷新", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

view_mode = st.radio(
    "视图模式",
    ["🌊 Sankey 流程图", "📋 数据表格", "🔍 节点详情"],
    horizontal=True,
)

# ── 加载数据 ──────────────────────────────────────────────────────────────────
@st.cache_data(ttl=CacheTTL.WORKFLOW, show_spinner=False)
def _load_workflow():
    db = get_db_manager()
    session = db.get_session()
    try:
        analyzer = WorkflowAnalyzer(session)
        return {
            'data': analyzer.get_workflow_data(),
            'table': analyzer.get_workflow_table(),
            'nodes': analyzer.nodes,
        }
    finally:
        session.close()

with st.spinner("加载流程数据..."):
    wf = _load_workflow()

data  = wf['data']
table = wf['table']
nodes = wf['nodes']

# ── Sankey 流程图 ─────────────────────────────────────────────────────────────
if view_mode == "🌊 Sankey 流程图":

    if not data['source']:
        st.warning("流程节点连接数据为空，请检查 config/business_rules.yaml 中的 next_nodes 配置")
    else:
        fig = go.Figure(data=[go.Sankey(
            arrangement='snap',
            node=dict(
                pad=20,
                thickness=25,
                line=dict(color='#2c3e50', width=0.5),
                label=data['node_labels'],
                color=data['node_colors'],
                hovertemplate='%{label}<extra></extra>',
            ),
            link=dict(
                source=data['source'],
                target=data['target'],
                value=data['values'],
                color='rgba(52,152,219,0.3)',
                hovertemplate='%{source.label} → %{target.label}<br>流量: %{value:,}<extra></extra>',
            ),
        )])
        fig.update_layout(
            title=dict(text='ERP 业务流程全景图', font=dict(size=18)),
            font=dict(size=13, family='Microsoft YaHei, Arial'),
            height=600,
            margin=dict(l=20, r=20, t=60, b=20),
        )
        st.plotly_chart(fig, use_container_width=True, key="workflow_sankey")

    # 节点数量卡片
    st.divider()
    st.subheader("各节点实时数量")
    cols = st.columns(min(len(nodes), 4))
    for i, node in enumerate(nodes):
        count = data['node_counts'][i] if i < len(data['node_counts']) else 0
        with cols[i % 4]:
            color = node.get('color', '#3498db')
            st.markdown(
                f"<div style='border-left:4px solid {color};padding:8px 12px;margin:4px 0;"
                f"background:#f8f9fa;border-radius:4px'>"
                f"<div style='font-size:12px;color:#666'>{node['name']}</div>"
                f"<div style='font-size:24px;font-weight:bold;color:{color}'>{count:,}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

# ── 数据表格 ──────────────────────────────────────────────────────────────────
elif view_mode == "📋 数据表格":
    df = pd.DataFrame(table)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # 水平条形图
    fig = go.Figure(go.Bar(
        x=[row['当前数量'] for row in table],
        y=[row['流程节点'] for row in table],
        orientation='h',
        marker_color=[n.get('color', '#3498db') for n in nodes],
        text=[f"{row['当前数量']:,}" for row in table],
        textposition='outside',
    ))
    fig.update_layout(
        title='各流程节点数量对比',
        xaxis_title='数量',
        height=400,
        margin=dict(l=120, r=60, t=40, b=40),
    )
    st.plotly_chart(fig, use_container_width=True, key="workflow_bar")

# ── 节点详情 ──────────────────────────────────────────────────────────────────
elif view_mode == "🔍 节点详情":
    node_options = {n['name']: n['id'] for n in nodes}
    selected_name = st.selectbox("选择节点", list(node_options.keys()))
    selected_id = node_options[selected_name]

    @st.cache_data(ttl=CacheTTL.WORKFLOW, show_spinner=False)
    def _load_node_detail(node_id):
        db = get_db_manager()
        session = db.get_session()
        try:
            return WorkflowAnalyzer(session).get_node_detail(node_id)
        finally:
            session.close()

    detail = _load_node_detail(selected_id)

    if detail:
        node_cfg = next((n for n in nodes if n['id'] == selected_id), {})
        color = node_cfg.get('color', '#3498db')

        st.markdown(
            f"<div style='border:2px solid {color};border-radius:8px;padding:20px;margin:10px 0'>"
            f"<h2 style='color:{color};margin:0'>{detail['name']}</h2>"
            f"<h1 style='font-size:48px;margin:10px 0'>{detail['count']:,} <span style='font-size:20px;color:#666'>条记录</span></h1>"
            f"<p style='color:#666;margin:0'>数据表：{detail['table']}</p>"
            f"</div>",
            unsafe_allow_html=True,
        )

        if node_cfg.get('status_field'):
            st.info(
                f"筛选条件：`{node_cfg['status_field']}` = `{node_cfg['status_value']}`"
            )

        next_nodes = node_cfg.get('next_nodes', [])
        if next_nodes:
            st.markdown("**下一流程节点：**")
            for nid in next_nodes:
                next_node = next((n for n in nodes if n['id'] == nid), None)
                if next_node:
                    st.markdown(f"→ {next_node['name']}")

# ── 扩展节点说明 ──────────────────────────────────────────────────────────────
st.divider()
with st.expander("📌 预留扩展节点（待启用）"):
    from src.utils.helpers import get_business_rules
    all_nodes = get_business_rules().get('workflow_nodes', [])
    disabled = [n for n in all_nodes if not n.get('enabled', True)]
    if disabled:
        for n in disabled:
            st.markdown(f"- **{n['name']}** (`{n['id']}`) - 在 config/business_rules.yaml 中设置 `enabled: true` 启用")
    else:
        st.info("暂无预留节点")
