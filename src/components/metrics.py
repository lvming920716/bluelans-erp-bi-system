"""指标卡片组件"""
import streamlit as st


def metric_card(label: str, value: str, delta: str = None, delta_label: str = None):
    """渲染指标卡片"""
    if delta:
        st.metric(label=label, value=value, delta=f"{delta} {delta_label or ''}")
    else:
        st.metric(label=label, value=value)


def trend_badge(trend_flag: int) -> str:
    """返回趋势徽章 HTML"""
    badges = {
        1: ('🔺 持续上升', '#d5f5e3', '#27ae60'),
        2: ('🔻 持续下降', '#fadbd8', '#e74c3c'),
        3: ('📈 波动上升', '#d6eaf8', '#2980b9'),
        4: ('📉 波动下降', '#fdebd0', '#e67e22'),
        0: ('➡️ 平稳', '#f2f3f4', '#7f8c8d'),
    }
    text, bg, color = badges.get(trend_flag, badges[0])
    return f'<span style="background:{bg};color:{color};padding:2px 8px;border-radius:4px;font-size:12px">{text}</span>'
