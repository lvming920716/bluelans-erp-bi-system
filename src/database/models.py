"""
ORM 模型定义
严格按照 ERP 数据库真实表结构定义，所有表名均有 ts_ 前缀
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, Text, SmallInteger
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class ProductsSalesStatistics(Base):
    """产品销售统计表 - 核心销售数据，用于计算销量和趋势"""
    __tablename__ = 'ts_products_sales_statistics'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, nullable=False, index=True)
    products_options_values_id = Column(Integer, nullable=False)
    shop_id = Column(Integer, nullable=False)
    products_number = Column(Integer, default=0)        # 销售数量
    products_amount_paid = Column(Numeric(10, 2))       # 实付金额
    paid_time = Column(DateTime)                        # 支付时间（GMT时间）
    item_index = Column(Integer)                        # 订单明细ID
    hidden = Column(SmallInteger, default=0)            # 0=正常 1=隐藏


class Products(Base):
    """产品主表"""
    __tablename__ = 'ts_products'

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255))
    products_status = Column(SmallInteger, default=1)


class ProductsParameters(Base):
    """产品参数表（SKU维度）"""
    __tablename__ = 'ts_products_parameters'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, nullable=False, index=True)
    products_options_values_id = Column(Integer, nullable=False)
    shops_id = Column(Integer, nullable=False)           # 注意：此表用 shops_id（复数）
    products_unique_number = Column(String(100))         # SKU编码
    products_purchases_price = Column(Numeric(10, 2))    # 采购价格
    promotion_cost = Column(Numeric(10, 2))              # 促销成本
    products_status = Column(SmallInteger, default=1)
    # 注意：此表没有 supplier_id 字段，供应商关联在 ts_products_suppliers 表


class ProductsSuppliers(Base):
    """产品-供应商关联表"""
    __tablename__ = 'ts_products_suppliers'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, index=True)
    suppliers_id = Column(Integer, index=True)
    default_flag = Column(SmallInteger, default=0)  # 1=默认供应商
    purchase_cost = Column(Numeric(10, 2), default=0)
    status = Column(SmallInteger, default=1)


class ProductsStocks(Base):
    """库存表"""
    __tablename__ = 'ts_products_stocks'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, nullable=False, index=True)
    products_options_values_id = Column(Integer, nullable=False)
    shops_id = Column(Integer, nullable=False)
    stocks_number = Column(Integer, default=0)           # 库存数量


class ProductsStocksDistribution(Base):
    """库存分配表"""
    __tablename__ = 'ts_products_stocks_distribution'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, nullable=False, index=True)
    products_options_values_id = Column(Integer, nullable=False)
    shops_id = Column(Integer, nullable=False)
    stocks_distribution_number = Column(Integer, default=0)  # 已分配数量


class Suppliers(Base):
    """供应商表（包含联系信息）"""
    __tablename__ = 'ts_suppliers'

    id = Column(Integer, primary_key=True, autoincrement=True)
    supplier_name = Column(String(255))
    title = Column(String(40))                      # 店名
    name = Column(String(40))
    linkman = Column(String(20))                    # 联系人
    contact_type = Column(SmallInteger, default=0)  # 联系方式类型
    contact_type_val = Column(String(127))          # 联系方式信息
    department_position = Column(String(50))        # 部门职位
    email = Column(String(50))                      # 邮箱
    phone = Column(String(20))                      # 电话
    province = Column(String(50))
    city = Column(String(50))
    county = Column(String(50))
    street = Column(String(50))
    detailed_address = Column(String(127))
    address = Column(String(100))


class OrdersProfitsInfo(Base):
    """订单利润信息表"""
    __tablename__ = 'ts_orders_profits_info'

    id = Column(Integer, primary_key=True, autoincrement=True)
    paid_time = Column(DateTime, index=True)
    shop_id = Column(Integer, index=True)               # 注意：单数 shop_id
    products_id = Column(Integer, index=True)
    products_options_values_id = Column(String(127))
    products_amount_paid = Column(Numeric(10, 2))
    purchases_price = Column(Numeric(10, 2))
    moving_cost = Column(Numeric(10, 2))                # 头程费用
    purchase_cost = Column(Numeric(10, 2))              # 采购成本
    profits_discount = Column(Numeric(10, 2))           # 折后利润


class OverseaProductsStocking(Base):
    """海外仓库存备货表（含预计算销量/DOH字段）"""
    __tablename__ = 'ts_oversea_products_stocking'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shops_id = Column(Integer, index=True)
    products_id = Column(Integer, index=True)
    products_unique_number = Column(String(127))        # SKU
    products_purchases_price = Column(Numeric(10, 2))
    available_num = Column(Integer, default=0)          # 可用库存
    on_the_way = Column(Integer, default=0)             # 采购在途
    oversea_on_the_way = Column(Integer, default=0)     # 海外在途
    actual_num = Column(Integer, default=0)             # 配货数量
    stock_operation_num = Column(Integer, default=0)
    last_warehouse_time = Column(DateTime)
    warehouse_time = Column(DateTime)
    sales_day3 = Column(Numeric(10, 0), default=0)     # 近3天销量（预计算）
    sales_day7 = Column(Numeric(10, 0), default=0)
    sales_day15 = Column(Numeric(10, 0), default=0)
    sales_day30 = Column(Numeric(10, 0), default=0)
    average_daily_sales = Column(Numeric(10, 2), default=0)  # 日均销量
    day_num = Column(Numeric(10, 3), default=0)         # DOH
    trend_flag = Column(Integer, default=0)             # 趋势标志
    procurement_day = Column(Integer, default=0)        # 采购周期（天）
    update_time = Column(DateTime)


class BatchWarehousingRecord(Base):
    """入库批次记录表 - 用于计算平均采购成本"""
    __tablename__ = 'ts_batch_warehousing_record'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, nullable=False, index=True)
    products_options_values_id = Column(Integer, nullable=False)
    shops_id = Column(Integer, nullable=False)
    purchases_price = Column(Numeric(10, 2))             # 入库批次采购价
    purchases_number = Column(Integer, default=0)        # 入库数量
    used_number = Column(Integer, default=0)             # 已出库数量
    status = Column(SmallInteger, default=1)             # 1=正常
    source = Column(String(100))                         # 'allocation_transfer_arrived_in'=调拨入库
    created_datetime = Column(DateTime)


class OverseaShipmentBoxProducts(Base):
    """海外发货产品表 - 用于计算头程费用（第一优先级）"""
    __tablename__ = 'ts_oversea_shipment_box_products'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shipment_id = Column(Integer, index=True)
    products_id = Column(Integer, index=True)
    products_options_values_id = Column(Integer)
    erp_sku = Column(String(100))                        # SKU编码
    products_number = Column(Integer, default=0)         # 发货数量
    shipment_fee = Column(Numeric(10, 2))                # 运费
    tariff = Column(Numeric(10, 2))                      # 关税
    customs_declaration_fee = Column(Numeric(10, 2))     # 报关费
    customs_clearance_fee = Column(Numeric(10, 2))       # 清关费
    create_time = Column(DateTime)
    shops_id_to = Column(Integer)                        # 目标仓库ID


class OverseaOrdersDetailExpress(Base):
    """海外订单物流表"""
    __tablename__ = 'ts_oversea_orders_detail_express'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shipment_id = Column(Integer, index=True)
    shops_id_to = Column(Integer)
    warehouse_status = Column(SmallInteger)
    create_time = Column(DateTime)
    logistics_center_id = Column(String(50))


class Shops(Base):
    """仓库/店铺表"""
    __tablename__ = 'ts_shops'

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255))
    shops_country_code = Column(String(10))


class Countries(Base):
    """国家表"""
    __tablename__ = 'ts_countries'

    id = Column(Integer, primary_key=True, autoincrement=True)
    countries_code = Column(String(10), unique=True)
    chinese_name = Column(String(100))
