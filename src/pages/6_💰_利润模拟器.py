"""
利润模拟器页面 - 交互式成本利润计算
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from dotenv import load_dotenv
load_dotenv()

st.set_page_config(page_title="利润模拟器", page_icon="💰", layout="wide")
st.title("💰 利润模拟器")
st.caption("实时计算产品利润，模拟不同场景的盈利情况")

# ── 输入区 ────────────────────────────────────────────────────────────────────
col_input, col_result = st.columns([1, 1])

with col_input:
    st.subheader("📥 参数输入")

    with st.expander("💵 成本参数", expanded=True):
        purchase_price = st.number_input("采购价格 (¥)", min_value=0.0, value=10.0, step=0.5, key="pp")
        first_leg = st.number_input("头程费用 (¥/件)", min_value=0.0, value=3.0, step=0.5, key="fl")
        packaging = st.number_input("包装成本 (¥)", min_value=0.0, value=0.5, step=0.1, key="pkg")

    with st.expander("🛒 销售参数", expanded=True):
        selling_price = st.number_input("销售价格 (¥)", min_value=0.0, value=35.0, step=1.0, key="sp")
        platform_rate = st.slider("平台费率 (%)", 0.0, 25.0, 8.0, 0.5, key="pr")
        logistics_cost = st.number_input("尾程物流费 (¥)", min_value=0.0, value=5.0, step=0.5, key="lc")

    with st.expander("📊 其他费用"):
        payment_rate = st.slider("支付手续费 (%)", 0.0, 5.0, 2.0, 0.1, key="pyr")
        return_rate = st.slider("退货率 (%)", 0.0, 30.0, 5.0, 0.5, key="rr")
        ad_cost = st.number_input("广告成本 (¥/单)", min_value=0.0, value=1.0, step=0.5, key="ac")

# ── 计算逻辑 ──────────────────────────────────────────────────────────────────
total_cost = purchase_price + first_leg + packaging
platform_fee = selling_price * (platform_rate / 100)
payment_fee = selling_price * (payment_rate / 100)
return_cost = (total_cost + logistics_cost) * (return_rate / 100)
total_expense = total_cost + platform_fee + logistics_cost + payment_fee + ad_cost + return_cost
profit = selling_price - total_expense
profit_rate = (profit / selling_price * 100) if selling_price > 0 else 0
roi = (profit / total_cost * 100) if total_cost > 0 else 0

# ── 结果展示 ──────────────────────────────────────────────────────────────────
with col_result:
    st.subheader("📊 计算结果")

    # 关键指标
    r1, r2 = st.columns(2)
    r1.metric("单件利润", f"¥{profit:.2f}",
              delta=f"利润率 {profit_rate:.1f}%",
              delta_color="normal" if profit >= 0 else "inverse")
    r2.metric("投资回报率(ROI)", f"{roi:.1f}%",
              delta_color="normal" if roi >= 0 else "inverse")

    r3, r4 = st.columns(2)
    r3.metric("总成本", f"¥{total_cost:.2f}")
    r4.metric("总费用", f"¥{total_expense:.2f}")

    # 利润率颜色提示
    if profit_rate >= 25:
        st.success(f"优秀 ✅ 利润率 {profit_rate:.1f}% ≥ 25%")
    elif profit_rate >= 15:
        st.info(f"良好 👍 利润率 {profit_rate:.1f}%，在 15-25% 范围内")
    elif profit_rate >= 0:
        st.warning(f"偏低 ⚠️ 利润率 {profit_rate:.1f}%，建议优化成本")
    else:
        st.error(f"亏损 ❌ 利润率 {profit_rate:.1f}%，建议重新定价")

st.divider()

# ── 图表区 ────────────────────────────────────────────────────────────────────
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    # 成本结构饼图
    cost_items = {
        '采购成本': purchase_price,
        '头程费用': first_leg,
        '包装成本': packaging,
        '平台费用': platform_fee,
        '物流费用': logistics_cost,
        '支付手续费': payment_fee,
        '广告成本': ad_cost,
        '退货成本': return_cost,
    }
    if profit > 0:
        cost_items['利润'] = profit

    labels = list(cost_items.keys())
    values = list(cost_items.values())
    colors = ['#3498db','#2ecc71','#f39c12','#e74c3c','#9b59b6',
              '#1abc9c','#e67e22','#95a5a6','#27ae60']

    fig1 = go.Figure(go.Pie(
        labels=labels, values=values,
        hole=0.4,
        marker=dict(colors=colors[:len(labels)]),
        textinfo='label+percent',
    ))
    fig1.update_layout(title='成本与利润结构', height=380, margin=dict(l=20, r=20, t=40, b=20))
    st.plotly_chart(fig1, use_container_width=True, key="cost_pie")

with chart_col2:
    # 售价敏感性分析
    if total_cost > 0:
        price_range = [round(total_cost * 0.8 + i * (selling_price * 1.5 - total_cost * 0.8) / 30, 2)
                       for i in range(31)]
        profits_list = []
        rates_list = []
        for p in price_range:
            pf = p * (platform_rate / 100)
            pyf = p * (payment_rate / 100)
            rc = (total_cost + logistics_cost) * (return_rate / 100)
            exp = total_cost + pf + logistics_cost + pyf + ad_cost + rc
            pr = p - exp
            profits_list.append(round(pr, 2))
            rates_list.append(round(pr / p * 100 if p > 0 else 0, 1))

        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=price_range, y=profits_list, name='利润(¥)',
            line=dict(color='#2ecc71', width=2), mode='lines',
        ))
        fig2.add_trace(go.Scatter(
            x=price_range, y=rates_list, name='利润率(%)',
            line=dict(color='#3498db', width=2, dash='dash'),
            mode='lines', yaxis='y2',
        ))
        # 标记当前售价
        fig2.add_vline(x=selling_price, line_dash='dot', line_color='#e74c3c',
                       annotation_text=f"当前售价¥{selling_price}", annotation_position='top right')
        fig2.add_hline(y=0, line_dash='dash', line_color='grey')

        fig2.update_layout(
            title='售价敏感性分析',
            xaxis_title='售价 (¥)',
            yaxis=dict(title='利润 (¥)', side='left'),
            yaxis2=dict(title='利润率 (%)', side='right', overlaying='y'),
            legend=dict(x=0.01, y=0.99),
            height=380,
        )
        st.plotly_chart(fig2, use_container_width=True, key="sensitivity")

# ── 盈亏平衡分析 ──────────────────────────────────────────────────────────────
st.divider()
st.subheader("📐 盈亏平衡分析")

breakeven = total_cost + logistics_cost + ad_cost + return_cost
if (1 - platform_rate/100 - payment_rate/100) > 0:
    breakeven_price = breakeven / (1 - platform_rate/100 - payment_rate/100)
else:
    breakeven_price = breakeven

margin_of_safety = selling_price - breakeven_price

bc1, bc2, bc3 = st.columns(3)
bc1.metric("盈亏平衡价格", f"¥{breakeven_price:.2f}")
bc2.metric("当前售价安全边际", f"¥{margin_of_safety:.2f}",
           delta_color="normal" if margin_of_safety > 0 else "inverse")
bc3.metric("最低利润率售价(10%)", f"¥{total_expense/0.9:.2f}" if selling_price > 0 else "N/A")

# ── 多场景对比 ────────────────────────────────────────────────────────────────
st.divider()
st.subheader("🔄 多场景对比")
st.caption("调整以下场景参数，与当前方案对比")

sc1, sc2, sc3 = st.columns(3)
scenarios = []
with sc1:
    st.markdown("**方案A（降采购价）**")
    s1_pp = st.number_input("采购价", value=max(0.0, purchase_price * 0.9), key="s1pp", step=0.5)
    s1_profit = selling_price - (s1_pp + first_leg + packaging + platform_fee + logistics_cost + payment_fee + ad_cost + return_cost)
    st.metric("利润", f"¥{s1_profit:.2f}", delta=f"{s1_profit - profit:+.2f}")

with sc2:
    st.markdown("**方案B（提售价）**")
    s2_sp = st.number_input("售价", value=selling_price * 1.1, key="s2sp", step=1.0)
    s2_pf = s2_sp * (platform_rate / 100)
    s2_pyf = s2_sp * (payment_rate / 100)
    s2_profit = s2_sp - (total_cost + s2_pf + logistics_cost + s2_pyf + ad_cost + return_cost)
    st.metric("利润", f"¥{s2_profit:.2f}", delta=f"{s2_profit - profit:+.2f}")

with sc3:
    st.markdown("**方案C（降物流费）**")
    s3_lc = st.number_input("物流费", value=max(0.0, logistics_cost * 0.8), key="s3lc", step=0.5)
    s3_profit = selling_price - (total_cost + platform_fee + s3_lc + payment_fee + ad_cost + return_cost)
    st.metric("利润", f"¥{s3_profit:.2f}", delta=f"{s3_profit - profit:+.2f}")
