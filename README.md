# ERP 商业智能与决策支持系统

基于 Bluelans ERP 数据的独立 Python 分析项目，提供选品决策、供应商评估、库存优化等功能。

## 功能模块

- 📊 **核心看板** - 关键指标、热销产品、供应商联系信息
- 🔄 **业务流程图** - 动态可视化 ERP 全流程（订单→采购→仓库→发货）
- 🎯 **选品决策** - 多维度评分推荐高利润低风险产品
- 🏭 **供应商分析** - 供应商评估、对比、联系信息管理
- 📦 **库存优化** - 补货建议、滞销预警、资金占用分析
- 💰 **利润模拟器** - 交互式成本利润计算

## 快速开始

### 方式一：本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入数据库连接信息

# 3. 启动应用
streamlit run src/app.py
```

访问 http://localhost:8501

### 方式二：Docker 部署

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env 填入数据库连接信息

# 2. 启动服务
docker-compose up -d

# 3. 访问应用
open http://localhost:8501
```

## 配置说明

### 数据库配置（.env）

```
DB_HOST=数据库地址
DB_PORT=3306
DB_USER=数据库用户名
DB_PASSWORD=数据库密码
DB_NAME=bluelans_erp
```

### 脱敏模式

设置 `DEMO_MODE=true` 启用演示模式，敏感数据（供应商联系方式、价格）将被脱敏处理，适合面试展示。

### 业务规则配置（config/business_rules.yaml）

- 调整选品评分权重
- 启用/禁用流程节点
- 配置滞销判断标准

## 技术栈

- **Streamlit** - Web 应用框架
- **Plotly** - 交互式图表
- **SQLAlchemy** - ORM（只读连接 ERP 数据库）
- **Redis** - 缓存层（定时更新 + 手动刷新）
- **Docker** - 容器化部署

## 注意事项

- 本项目只读访问 ERP 数据库，不修改任何数据
- 建议使用只读数据库账号
- 生产环境请修改 .env 中的数据库密码
