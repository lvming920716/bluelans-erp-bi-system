"""
利润计算模块
参考 OverseaReplenishService::getProfit 逻辑
"""
from datetime import datetime, timedelta
from typing import List, Union

import pytz
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.database.models import OrdersProfitsInfo, BatchWarehousingRecord, OverseaShipmentBoxProducts

BEIJING_TZ = pytz.timezone('Asia/Shanghai')


def _gmt_range_30d():
    """获取最近30天的 GMT 时间范围（与 PHP getProfit 一致）"""
    beijing_now = datetime.now(BEIJING_TZ)
    # sdate: 30天前 00:00:00 北京时间 -> GMT
    sdate_bj = BEIJING_TZ.localize(
        datetime((beijing_now - timedelta(days=30)).date().year,
                 (beijing_now - timedelta(days=30)).date().month,
                 (beijing_now - timedelta(days=30)).date().day, 0, 0, 0)
    )
    # edate: 今天 23:59:59 北京时间 -> GMT
    edate_bj = BEIJING_TZ.localize(
        datetime(beijing_now.date().year, beijing_now.date().month, beijing_now.date().day, 23, 59, 59)
    )
    sdate = sdate_bj.astimezone(pytz.UTC).replace(tzinfo=None)
    edate = edate_bj.astimezone(pytz.UTC).replace(tzinfo=None)
    return sdate, edate


class ProfitCalculator:
    """利润计算器"""

    def __init__(self, session: Session):
        self.session = session

    def get_profit_rate(
        self,
        products_id: int,
        products_options_values_id: int,
        shop_ids: Union[int, List[int]],
    ) -> float:
        """
        计算 SKU 近30天利润率
        逻辑与 OverseaReplenishService::getProfit 一致
        返回：利润率（小数，如 0.28 表示 28%）
        """
        if not products_id and not products_options_values_id:
            return 0.0

        if isinstance(shop_ids, int):
            shop_ids = [shop_ids]

        sdate, edate = _gmt_range_30d()

        row = (
            self.session.query(
                func.sum(OrdersProfitsInfo.profits_discount).label('total_profit'),
                func.sum(OrdersProfitsInfo.products_amount_paid).label('total_revenue'),
            )
            .filter(
                OrdersProfitsInfo.products_id == products_id,
                OrdersProfitsInfo.products_options_values_id == products_options_values_id,
                OrdersProfitsInfo.shop_id.in_(shop_ids),
                OrdersProfitsInfo.paid_time >= sdate,
                OrdersProfitsInfo.paid_time <= edate,
            )
            .first()
        )

        if row and row.total_revenue and float(row.total_revenue) > 0:
            return round(float(row.total_profit) / float(row.total_revenue), 4)
        return 0.0

    def get_avg_purchase_price(
        self,
        products_id: int,
        products_options_values_id: int,
        shop_id: int,
    ) -> float:
        """
        计算 SKU 在指定仓库的加权平均采购价
        数据源：ts_batch_warehousing_record
        条件：status=1, source='allocation_transfer_arrived_in', 有剩余库存
        """
        rows = (
            self.session.query(
                BatchWarehousingRecord.purchases_price,
                BatchWarehousingRecord.purchases_number,
                BatchWarehousingRecord.used_number,
            )
            .filter(
                BatchWarehousingRecord.products_id == products_id,
                BatchWarehousingRecord.products_options_values_id == products_options_values_id,
                BatchWarehousingRecord.shops_id == shop_id,
                BatchWarehousingRecord.status == 1,
                BatchWarehousingRecord.source == 'allocation_transfer_arrived_in',
            )
            .all()
        )

        total_cost = 0.0
        total_qty = 0
        for row in rows:
            remaining = (row.purchases_number or 0) - (row.used_number or 0)
            if remaining > 0 and row.purchases_price:
                total_cost += float(row.purchases_price) * remaining
                total_qty += remaining

        if total_qty > 0:
            return round(total_cost / total_qty, 4)
        return 0.0

    def get_first_leg_cost(
        self,
        products_id: int,
        products_options_values_id: int,
        erp_sku: str,
        shop_id: int,
    ) -> float:
        """
        计算头程费用（三级优先级）
        优先级1：ts_oversea_shipment_box_products 入库批次平均价
        优先级2：ts_orders_profits_info 去年该SKU+仓库平均头程
        优先级3：去年该仓库平均头程比例 × SKU采购价
        """
        # 优先级1
        cost = self._first_leg_from_shipment(erp_sku, shop_id)
        if cost > 0:
            return cost

        # 优先级2
        cost = self._first_leg_from_profits(products_id, products_options_values_id, shop_id)
        if cost > 0:
            return cost

        # 优先级3
        purchase_price = self.get_avg_purchase_price(products_id, products_options_values_id, shop_id)
        if purchase_price > 0:
            return self._first_leg_ratio(shop_id, purchase_price)

        return 0.0

    def _first_leg_from_shipment(self, erp_sku: str, shop_id: int) -> float:
        """优先级1：入库批次平均头程费用"""
        row = (
            self.session.query(
                func.avg(
                    func.coalesce(OverseaShipmentBoxProducts.shipment_fee, 0) +
                    func.coalesce(OverseaShipmentBoxProducts.tariff, 0) +
                    func.coalesce(OverseaShipmentBoxProducts.customs_declaration_fee, 0) +
                    func.coalesce(OverseaShipmentBoxProducts.customs_clearance_fee, 0)
                ).label('avg_cost')
            )
            .filter(
                OverseaShipmentBoxProducts.erp_sku == erp_sku,
                OverseaShipmentBoxProducts.shops_id_to == shop_id,
                OverseaShipmentBoxProducts.create_time >= datetime(2024, 1, 1),
            )
            .first()
        )
        if row and row.avg_cost:
            return round(float(row.avg_cost), 4)
        return 0.0

    def _first_leg_from_profits(self, products_id: int, products_options_values_id: int, shop_id: int) -> float:
        """优先级2：去年该SKU+仓库平均头程"""
        last_year = datetime.now().year - 1
        row = (
            self.session.query(func.avg(OrdersProfitsInfo.moving_cost).label('avg_cost'))
            .filter(
                OrdersProfitsInfo.products_id == products_id,
                OrdersProfitsInfo.products_options_values_id == products_options_values_id,
                OrdersProfitsInfo.shop_id == shop_id,
                OrdersProfitsInfo.paid_time >= datetime(last_year, 1, 1),
                OrdersProfitsInfo.paid_time < datetime(last_year + 1, 1, 1),
            )
            .first()
        )
        if row and row.avg_cost:
            return round(float(row.avg_cost), 4)
        return 0.0

    def _first_leg_ratio(self, shop_id: int, purchase_price: float) -> float:
        """优先级3：去年仓库平均头程比例 × 采购价"""
        last_year = datetime.now().year - 1
        row = (
            self.session.query(
                func.sum(OrdersProfitsInfo.moving_cost).label('total_moving'),
                func.sum(OrdersProfitsInfo.purchase_cost).label('total_purchase'),
            )
            .filter(
                OrdersProfitsInfo.shop_id == shop_id,
                OrdersProfitsInfo.paid_time >= datetime(last_year, 1, 1),
                OrdersProfitsInfo.paid_time < datetime(last_year + 1, 1, 1),
            )
            .first()
        )
        if row and row.total_purchase and float(row.total_purchase) > 0:
            ratio = float(row.total_moving) / float(row.total_purchase)
            return round(ratio * purchase_price, 4)
        return 0.0
