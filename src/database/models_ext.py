"""
产品-供应商关联表模型
"""
from sqlalchemy import Column, Integer, String, SmallInteger, DateTime, Text, Float
from src.database.connection import Base


class ProductsSuppliers(Base):
    """产品-供应商关联表"""
    __tablename__ = 'ts_products_suppliers'

    id = Column(Integer, primary_key=True, autoincrement=True)
    products_id = Column(Integer, index=True)
    suppliers_id = Column(Integer, index=True)
    products_url = Column(String(1023))
    default_flag = Column(SmallInteger, default=0)  # 1=默认供应商
    purchase_cost = Column(Float, default=0)
    status = Column(SmallInteger, default=1)
    datetime = Column(DateTime)
    update_time = Column(DateTime)
