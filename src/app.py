"""
ERP 商业智能与决策支持系统 - 主入口
"""
import logging
import os
import sys

# 确保项目根目录在 Python 路径中（独立部署时使用）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=getattr(logging, os.getenv('LOG_LEVEL', 'INFO')),
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)

st.set_page_config(
    page_title="ERP 商业智能系统",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 侧边栏
with st.sidebar:
    st.title("📊 ERP BI 系统")
    st.caption("商业智能与决策支持")
    st.divider()

    demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
    if demo_mode:
        st.warning("🔒 演示模式：敏感数据已脱敏")

    st.divider()
    st.caption("v1.0.0 | 只读模式")

# 首页内容
st.title("欢迎使用 ERP 商业智能系统")
st.markdown("""
请从左侧菜单选择功能模块：

| 模块 | 说明 |
|------|------|
| 📊 核心看板 | 关键指标、热销产品、供应商信息 |
| 🔄 业务流程图 | ERP 全流程可视化 |
| 🎯 选品决策 | 多维度评分推荐 |
| 🏭 供应商分析 | 评估与对比 |
| 📦 库存优化 | 补货建议与滞销预警 |
| 💰 利润模拟器 | 交互式成本利润计算 |
""")
