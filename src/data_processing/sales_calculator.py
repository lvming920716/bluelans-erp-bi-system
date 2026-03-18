"""
销量计算模块
严格参考 OverseaReplenishService::getSales 逻辑实现
"""
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Union

import pytz
from sqlalchemy.orm import Session

from src.database.models import ProductsSalesStatistics

TREND_TEXT = {
    0: '平稳',
    1: '持续上升',
    2: '持续下降',
    3: '波动上升',
    4: '波动下降',
}

BEIJING_TZ = pytz.timezone('Asia/Shanghai')


def _gmt_days_ago(days: int) -> datetime:
    """
    计算 N 天前的 GMT 时间（与 PHP 逻辑完全一致）
    PHP: date("Y-m-d H:i:s", strtotime(date("Y-m-d", strtotime("-N day"))) - 8*3600)
    即：取北京时间 N 天前的 00:00:00，再减去 8 小时转为 GMT
    """
    beijing_now = datetime.now(BEIJING_TZ)
    beijing_date = (beijing_now - timedelta(days=days)).date()
    beijing_midnight = BEIJING_TZ.localize(datetime(beijing_date.year, beijing_date.month, beijing_date.day, 0, 0, 0))
    gmt_time = beijing_midnight.astimezone(pytz.UTC)
    return gmt_time.replace(tzinfo=None)  # 返回 naive datetime，与数据库存储格式一致


class SalesCalculator:
    """
    SKU 销量计算器
    逻辑与 OverseaReplenishService::getSales 完全一致
    """

    def __init__(self, session: Session):
        self.session = session

    def calculate_sales(
        self,
        products_id: int,
        products_options_values_id: int,
        shop_ids: Union[int, List[int]],
    ) -> Dict:
        """
        计算 SKU 多维度销量和趋势

        返回：
        {
            'sales_3d': int,
            'sales_7d': int,
            'sales_14d': int,
            'sales_15d': int,
            'sales_30d': int,
            'trend_flag': int,   # 0=平稳 1=持续上升 2=持续下降 3=波动上升 4=波动下降
            'trend_text': str,
            'daily_avg': float,  # 日均销量（30天）
        }
        """
        if not products_id and not products_options_values_id:
            return self._empty_result()

        if isinstance(shop_ids, int):
            shop_ids = [shop_ids]

        # 查询最近30天数据（GMT时间）
        time_day30 = _gmt_days_ago(30)

        rows = (
            self.session.query(ProductsSalesStatistics)
            .filter(
                ProductsSalesStatistics.products_id == products_id,
                ProductsSalesStatistics.products_options_values_id == products_options_values_id,
                ProductsSalesStatistics.shop_id.in_(shop_ids),
                ProductsSalesStatistics.hidden == 0,
                ProductsSalesStatistics.paid_time >= time_day30,
            )
            .all()
        )

        # 各时间段的 GMT 边界
        time_day3  = _gmt_days_ago(3)
        time_day7  = _gmt_days_ago(7)
        time_day14 = _gmt_days_ago(14)
        time_day15 = _gmt_days_ago(15)

        number_day3  = 0
        number_day7  = 0
        number_day14 = 0
        number_day15 = 0
        number_day30 = 0

        for row in rows:
            paid_time = row.paid_time
            qty = row.products_number or 0

            # 与 PHP 逻辑完全一致：按时间段累加
            if paid_time > time_day3:
                number_day3  += qty
                number_day7  += qty
                number_day14 += qty
                number_day30 += qty
            elif paid_time > time_day7:
                number_day7  += qty
                number_day14 += qty
                number_day30 += qty
            elif paid_time > time_day14:
                number_day14 += qty
                number_day30 += qty
            elif paid_time > time_day30:
                number_day30 += qty

            # 15天独立统计
            if paid_time > time_day15:
                number_day15 += qty

        # 趋势判断（与 PHP 完全一致，使用 15 天平均）
        avg3  = number_day3  / 3
        avg7  = number_day7  / 7
        avg15 = number_day15 / 15
        avg30 = number_day30 / 30

        trend_flag = 0
        if avg3 > avg7 > avg15 > avg30:
            trend_flag = 1  # 持续上升
        elif avg3 < avg7 < avg15 < avg30:
            trend_flag = 2  # 持续下降
        elif (avg3 + avg7) > (avg15 + avg30):
            trend_flag = 3  # 波动上升
        elif (avg3 + avg7) < (avg15 + avg30):
            trend_flag = 4  # 波动下降

        return {
            'sales_3d':   number_day3,
            'sales_7d':   number_day7,
            'sales_14d':  number_day14,
            'sales_15d':  number_day15,
            'sales_30d':  number_day30,
            'trend_flag': trend_flag,
            'trend_text': TREND_TEXT[trend_flag],
            'daily_avg':  round(number_day30 / 30, 2),
        }

    def _empty_result(self) -> Dict:
        return {
            'sales_3d': 0, 'sales_7d': 0, 'sales_14d': 0,
            'sales_15d': 0, 'sales_30d': 0,
            'trend_flag': 0, 'trend_text': '平稳', 'daily_avg': 0.0,
        }
