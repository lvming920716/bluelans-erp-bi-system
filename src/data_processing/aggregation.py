"""
数据聚合模块 - 热销产品、订单趋势、仓库分布等
"""
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import hashlib

import pytz
from sqlalchemy import func, case, text
from sqlalchemy.orm import Session

from src.database.models import (
    ProductsSalesStatistics, Products, ProductsParameters, ProductsSuppliers,
    ProductsStocks, ProductsStocksDistribution,
    Suppliers, OrdersProfitsInfo,
    Shops, Countries,
)
from src.data_processing.sales_calculator import _gmt_days_ago, TREND_TEXT

BEIJING_TZ = pytz.timezone('Asia/Shanghai')


def get_hot_products(
    session: Session,
    shop_ids: List[int],
    days: int = 30,
    limit: int = 10,
) -> List[Dict]:
    """
    获取热销产品 TOP N，含供应商联系信息
    数据源：ts_products_sales_statistics JOIN ts_products_parameters JOIN ts_suppliers
    """
    time_start = _gmt_days_ago(days)
    time_3d = _gmt_days_ago(3)
    time_7d = _gmt_days_ago(7)

    rows = (
        session.query(
            ProductsSalesStatistics.products_id,
            ProductsSalesStatistics.products_options_values_id,
            ProductsParameters.products_unique_number.label('sku'),
            Products.title.label('product_title'),
            # 多维度销量
            func.sum(
                case((ProductsSalesStatistics.paid_time > time_3d, ProductsSalesStatistics.products_number), else_=0)
            ).label('sales_3d'),
            func.sum(
                case((ProductsSalesStatistics.paid_time > time_7d, ProductsSalesStatistics.products_number), else_=0)
            ).label('sales_7d'),
            func.sum(ProductsSalesStatistics.products_number).label('sales_30d'),
            func.sum(ProductsSalesStatistics.products_amount_paid).label('total_revenue'),
            # 供应商（通过 ts_products_suppliers 关联）
            Suppliers.supplier_name,
            Suppliers.id.label('supplier_id'),
            Suppliers.linkman.label('contact_name'),
            Suppliers.phone,
            Suppliers.email,
            Suppliers.contact_type_val.label('wechat'),
            # 采购信息
            ProductsParameters.products_purchases_price,
            ProductsParameters.promotion_cost,
        )
        .join(
            ProductsParameters,
            (ProductsSalesStatistics.products_id == ProductsParameters.products_id) &
            (ProductsSalesStatistics.products_options_values_id == ProductsParameters.products_options_values_id) &
            (ProductsParameters.shops_id == 1),  # 深圳仓主数据
        )
        .join(Products, ProductsSalesStatistics.products_id == Products.id)
        .outerjoin(
            ProductsSuppliers,
            (ProductsSalesStatistics.products_id == ProductsSuppliers.products_id) &
            (ProductsSuppliers.default_flag == 1)
        )
        .outerjoin(Suppliers, ProductsSuppliers.suppliers_id == Suppliers.id)
        .filter(
            ProductsSalesStatistics.paid_time >= time_start,
            ProductsSalesStatistics.hidden == 0,
            ProductsSalesStatistics.shop_id.in_(shop_ids),
        )
        .group_by(
            ProductsSalesStatistics.products_id,
            ProductsSalesStatistics.products_options_values_id,
        )
        .order_by(func.sum(ProductsSalesStatistics.products_number).desc())
        .limit(limit)
        .all()
    )

    result = []
    for row in rows:
        result.append({
            'products_id': row.products_id,
            'products_options_values_id': row.products_options_values_id,
            'sku': row.sku or '',
            'product_title': row.product_title or '',
            'sales_3d': int(row.sales_3d or 0),
            'sales_7d': int(row.sales_7d or 0),
            'sales_30d': int(row.sales_30d or 0),
            'total_revenue': float(row.total_revenue or 0),
            'supplier_name': row.supplier_name or '未知',
            'supplier_id': row.supplier_id,
            'contact_name': row.contact_name or '',
            'phone': row.phone or '',
            'email': row.email or '',
            'wechat': row.wechat or '',
            'purchase_price': float(row.products_purchases_price or 0),
            'promotion_cost': float(row.promotion_cost or 0),
        })
    return result


def get_order_trend(session: Session, shop_ids: List[int], days: int = 30) -> List[Dict]:
    """按天统计订单量和销售额趋势"""
    time_start = _gmt_days_ago(days)

    rows = (
        session.query(
            func.date(ProductsSalesStatistics.paid_time).label('date'),
            func.count(ProductsSalesStatistics.item_index).label('order_count'),
            func.sum(ProductsSalesStatistics.products_number).label('total_qty'),
            func.sum(ProductsSalesStatistics.products_amount_paid).label('total_revenue'),
        )
        .filter(
            ProductsSalesStatistics.paid_time >= time_start,
            ProductsSalesStatistics.hidden == 0,
            ProductsSalesStatistics.shop_id.in_(shop_ids),
        )
        .group_by(func.date(ProductsSalesStatistics.paid_time))
        .order_by(func.date(ProductsSalesStatistics.paid_time))
        .all()
    )

    return [
        {
            'date': str(row.date),
            'order_count': int(row.order_count or 0),
            'total_qty': int(row.total_qty or 0),
            'total_revenue': float(row.total_revenue or 0),
        }
        for row in rows
    ]


def get_warehouse_distribution(session: Session, shop_ids: List[int], days: int = 30) -> List[Dict]:
    """海外仓出单分布"""
    time_start = _gmt_days_ago(days)

    rows = (
        session.query(
            ProductsSalesStatistics.shop_id,
            Shops.title.label('shop_name'),
            Countries.chinese_name.label('country_name'),
            func.sum(ProductsSalesStatistics.products_number).label('total_qty'),
            func.sum(ProductsSalesStatistics.products_amount_paid).label('total_revenue'),
        )
        .outerjoin(Shops, ProductsSalesStatistics.shop_id == Shops.id)
        .outerjoin(Countries, Shops.shops_country_code == Countries.countries_code)
        .filter(
            ProductsSalesStatistics.paid_time >= time_start,
            ProductsSalesStatistics.hidden == 0,
            ProductsSalesStatistics.shop_id.in_(shop_ids),
        )
        .group_by(ProductsSalesStatistics.shop_id)
        .order_by(func.sum(ProductsSalesStatistics.products_number).desc())
        .all()
    )

    return [
        {
            'shop_id': row.shop_id,
            'shop_name': row.shop_name or f'仓库{row.shop_id}',
            'country_name': row.country_name or '',
            'total_qty': int(row.total_qty or 0),
            'total_revenue': float(row.total_revenue or 0),
        }
        for row in rows
    ]


def get_dashboard_metrics(session: Session, shop_ids: List[int]) -> Dict:
    """核心看板关键指标"""
    today_start = _gmt_days_ago(0)
    yesterday_start = _gmt_days_ago(1)
    week_start = _gmt_days_ago(7)
    month_start = _gmt_days_ago(30)

    def _query_range(start, end=None):
        q = session.query(
            func.count(ProductsSalesStatistics.item_index).label('cnt'),
            func.sum(ProductsSalesStatistics.products_number).label('qty'),
            func.sum(ProductsSalesStatistics.products_amount_paid).label('revenue'),
        ).filter(
            ProductsSalesStatistics.hidden == 0,
            ProductsSalesStatistics.shop_id.in_(shop_ids),
            ProductsSalesStatistics.paid_time >= start,
        )
        if end:
            q = q.filter(ProductsSalesStatistics.paid_time < end)
        return q.first()

    today = _query_range(today_start)
    yesterday = _query_range(yesterday_start, today_start)
    week = _query_range(week_start)
    month = _query_range(month_start)

    # 利润率（近30天）
    profit_row = session.query(
        func.sum(OrdersProfitsInfo.profits_discount).label('profit'),
        func.sum(OrdersProfitsInfo.products_amount_paid).label('revenue'),
    ).filter(
        OrdersProfitsInfo.shop_id.in_(shop_ids),
        OrdersProfitsInfo.paid_time >= month_start,
    ).first()

    profit_rate = 0.0
    if profit_row and profit_row.revenue and float(profit_row.revenue) > 0:
        profit_rate = round(float(profit_row.profit) / float(profit_row.revenue) * 100, 1)

    return {
        'today_orders': int(today.cnt or 0),
        'today_revenue': float(today.revenue or 0),
        'yesterday_orders': int(yesterday.cnt or 0),
        'week_revenue': float(week.revenue or 0),
        'month_revenue': float(month.revenue or 0),
        'profit_rate': profit_rate,
    }


def get_available_stock(session: Session, products_id: int, products_options_values_id: int, shop_ids: List[int]) -> int:
    """计算可用库存 = stocks_number - stocks_distribution_number"""
    stocks = session.query(func.sum(ProductsStocks.stocks_number)).filter(
        ProductsStocks.products_id == products_id,
        ProductsStocks.products_options_values_id == products_options_values_id,
        ProductsStocks.shops_id.in_(shop_ids),
    ).scalar() or 0

    distributed = session.query(func.sum(ProductsStocksDistribution.stocks_distribution_number)).filter(
        ProductsStocksDistribution.products_id == products_id,
        ProductsStocksDistribution.products_options_values_id == products_options_values_id,
        ProductsStocksDistribution.shops_id.in_(shop_ids),
    ).scalar() or 0

    return max(0, int(stocks) - int(distributed))
