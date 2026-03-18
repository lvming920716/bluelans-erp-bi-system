"""图表组件"""
from typing import List, Dict
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd


def create_order_trend_chart(trend_data: List[Dict]) -> go.Figure:
    """订单量趋势图"""
    if not trend_data:
        return go.Figure().add_annotation(text="暂无数据", showarrow=False)

    df = pd.DataFrame(trend_data)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['date'], y=df['order_count'],
        mode='lines+markers', name='订单量',
        line=dict(color='#3498db', width=2),
        marker=dict(size=4),
    ))
    fig.update_layout(
        title='订单量趋势', xaxis_title='日期', yaxis_title='订单量',
        height=300, margin=dict(l=40, r=20, t=40, b=40),
        hovermode='x unified',
    )
    return fig


def create_revenue_trend_chart(trend_data: List[Dict]) -> go.Figure:
    """销售额趋势图"""
    if not trend_data:
        return go.Figure().add_annotation(text="暂无数据", showarrow=False)

    df = pd.DataFrame(trend_data)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['date'], y=df['total_revenue'],
        mode='lines+markers', name='销售额',
        line=dict(color='#2ecc71', width=2),
        fill='tozeroy', fillcolor='rgba(46,204,113,0.1)',
    ))
    fig.update_layout(
        title='销售额趋势', xaxis_title='日期', yaxis_title='销售额(¥)',
        height=300, margin=dict(l=40, r=20, t=40, b=40),
        hovermode='x unified',
    )
    return fig


def create_warehouse_distribution_chart(dist_data: List[Dict]) -> go.Figure:
    """海外仓出单分布饼图"""
    if not dist_data:
        return go.Figure().add_annotation(text="暂无数据", showarrow=False)

    df = pd.DataFrame(dist_data)
    fig = px.pie(
        df, values='total_qty', names='shop_name',
        title='海外仓出单分布',
        color_discrete_sequence=px.colors.qualitative.Set3,
    )
    fig.update_layout(height=350, margin=dict(l=20, r=20, t=40, b=20))
    return fig


def create_warehouse_revenue_chart(dist_data: List[Dict]) -> go.Figure:
    """海外仓销售额对比柱状图"""
    if not dist_data:
        return go.Figure().add_annotation(text="暂无数据", showarrow=False)

    df = pd.DataFrame(dist_data).sort_values('total_revenue', ascending=True)
    fig = go.Figure(go.Bar(
        x=df['total_revenue'], y=df['shop_name'],
        orientation='h',
        marker_color='#3498db',
        text=[f'¥{v:,.0f}' for v in df['total_revenue']],
        textposition='outside',
    ))
    fig.update_layout(
        title='各仓库销售额', xaxis_title='销售额(¥)',
        height=350, margin=dict(l=100, r=60, t=40, b=40),
    )
    return fig


def create_profit_rate_gauge(profit_rate: float) -> go.Figure:
    """利润率仪表盘"""
    color = '#2ecc71' if profit_rate >= 20 else '#f39c12' if profit_rate >= 10 else '#e74c3c'
    fig = go.Figure(go.Indicator(
        mode='gauge+number',
        value=profit_rate,
        number={'suffix': '%', 'font': {'size': 28}},
        title={'text': '平均利润率'},
        gauge={
            'axis': {'range': [0, 50]},
            'bar': {'color': color},
            'steps': [
                {'range': [0, 10], 'color': '#fadbd8'},
                {'range': [10, 20], 'color': '#fdebd0'},
                {'range': [20, 50], 'color': '#d5f5e3'},
            ],
            'threshold': {'line': {'color': 'red', 'width': 2}, 'thickness': 0.75, 'value': 10},
        },
    ))
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
    return fig
