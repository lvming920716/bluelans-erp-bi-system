"""
库存优化分析器
直接使用 ts_oversea_products_stocking 中的预计算字段（sales_day*, day_num, trend_flag）
"""
import math
from typing import List, Dict, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.database.models import OverseaProductsStocking, Products, Shops
from src.data_processing.sales_calculator import TREND_TEXT
from src.utils.helpers import get_business_rules


class InventoryOptimizer:
    """库存优化器"""

    def __init__(self, session: Session):
        self.session = session
        rules = get_business_rules().get('inventory', {})
        self.z_score = rules.get('safety_stock_z_score', 1.65)
        self.slow_doh = rules.get('slow_moving_doh_threshold', 90)
        self.urgent_doh = rules.get('urgent_replenish_doh', 15)
        self.normal_doh = rules.get('normal_replenish_doh', 30)

    def get_replenishment_suggestions(self, shop_ids: Optional[List[int]] = None) -> List[Dict]:
        """补货建议列表，按紧急程度排序"""
        q = (
            self.session.query(
                OverseaProductsStocking,
                Products.title.label('product_title'),
                Shops.title.label('shop_name'),
            )
            .outerjoin(Products, OverseaProductsStocking.products_id == Products.id)
            .outerjoin(Shops, OverseaProductsStocking.shops_id == Shops.id)
            .filter(OverseaProductsStocking.average_daily_sales > 0)
        )
        if shop_ids:
            q = q.filter(OverseaProductsStocking.shops_id.in_(shop_ids))

        rows = q.order_by(OverseaProductsStocking.day_num.asc()).limit(200).all()

        result = []
        for row, product_title, shop_name in rows:
            doh = float(row.day_num or 0)
            daily_avg = float(row.average_daily_sales or 0)
            available = int(row.available_num or 0)
            on_the_way = int(row.on_the_way or 0) + int(row.oversea_on_the_way or 0)
            lead_time = int(row.procurement_day or 14)

            safety_stock = self._calc_safety_stock(
                [float(row.sales_day3 or 0)/3,
                 float(row.sales_day7 or 0)/7,
                 float(row.sales_day15 or 0)/15,
                 float(row.sales_day30 or 0)/30],
                lead_time
            )
            suggest_qty = max(0, int(daily_avg * lead_time + safety_stock - available - on_the_way))

            urgency = 'high' if doh < self.urgent_doh else 'medium' if doh < self.normal_doh else 'low'

            if urgency in ('high', 'medium') and suggest_qty > 0:
                result.append({
                    'sku': row.products_unique_number or '',
                    'product_title': product_title or '',
                    'shop_id': row.shops_id,
                    'shop_name': shop_name or f'仓库{row.shops_id}',
                    'available_num': available,
                    'on_the_way': on_the_way,
                    'daily_avg': round(daily_avg, 2),
                    'doh': round(doh, 1),
                    'sales_3d': int(row.sales_day3 or 0),
                    'sales_7d': int(row.sales_day7 or 0),
                    'sales_30d': int(row.sales_day30 or 0),
                    'trend_flag': int(row.trend_flag or 0),
                    'trend_text': TREND_TEXT.get(int(row.trend_flag or 0), '平稳'),
                    'safety_stock': int(safety_stock),
                    'suggest_qty': suggest_qty,
                    'urgency': urgency,
                    'purchase_price': float(row.products_purchases_price or 0),
                    'capital_occupied': round(available * float(row.products_purchases_price or 0), 2),
                    'lead_time': lead_time,
                })

        result.sort(key=lambda x: (0 if x['urgency'] == 'high' else 1, x['doh']))
        return result

    def get_slow_moving(self, shop_ids: Optional[List[int]] = None) -> List[Dict]:
        """滞销产品列表（DOH > 阈值 或 持续下降趋势）"""
        q = (
            self.session.query(
                OverseaProductsStocking,
                Products.title.label('product_title'),
                Shops.title.label('shop_name'),
            )
            .outerjoin(Products, OverseaProductsStocking.products_id == Products.id)
            .outerjoin(Shops, OverseaProductsStocking.shops_id == Shops.id)
            .filter(
                (OverseaProductsStocking.day_num > self.slow_doh) |
                (OverseaProductsStocking.trend_flag == 2)  # 持续下降
            )
            .filter(OverseaProductsStocking.available_num > 0)
        )
        if shop_ids:
            q = q.filter(OverseaProductsStocking.shops_id.in_(shop_ids))

        rows = q.order_by(OverseaProductsStocking.day_num.desc()).limit(100).all()

        result = []
        for row, product_title, shop_name in rows:
            doh = float(row.day_num or 0)
            available = int(row.available_num or 0)
            price = float(row.products_purchases_price or 0)
            capital = round(available * price, 2)

            if doh > 180:
                action = '清仓处理（建议折扣30-50%）'
            elif doh > 120:
                action = '促销活动（建议折扣15-30%）'
            elif doh > 90:
                action = '调仓至热销国家'
            else:
                action = '销量下降，持续观察'

            result.append({
                'sku': row.products_unique_number or '',
                'product_title': product_title or '',
                'shop_name': shop_name or f'仓库{row.shops_id}',
                'available_num': available,
                'doh': round(doh, 1),
                'daily_avg': float(row.average_daily_sales or 0),
                'sales_30d': int(row.sales_day30 or 0),
                'trend_flag': int(row.trend_flag or 0),
                'trend_text': TREND_TEXT.get(int(row.trend_flag or 0), '平稳'),
                'purchase_price': price,
                'capital_occupied': capital,
                'suggested_action': action,
            })

        result.sort(key=lambda x: x['capital_occupied'], reverse=True)
        return result

    def get_inventory_summary(self, shop_ids: Optional[List[int]] = None) -> Dict:
        """库存概览数据"""
        q = self.session.query(
            func.count(OverseaProductsStocking.id).label('total_skus'),
            func.sum(OverseaProductsStocking.available_num).label('total_stock'),
            func.sum(
                OverseaProductsStocking.available_num * OverseaProductsStocking.products_purchases_price
            ).label('total_capital'),
            func.avg(OverseaProductsStocking.day_num).label('avg_doh'),
        ).filter(OverseaProductsStocking.available_num > 0)

        if shop_ids:
            q = q.filter(OverseaProductsStocking.shops_id.in_(shop_ids))

        row = q.first()
        return {
            'total_skus': int(row.total_skus or 0),
            'total_stock': int(row.total_stock or 0),
            'total_capital': float(row.total_capital or 0),
            'avg_doh': round(float(row.avg_doh or 0), 1),
        }

    def _calc_safety_stock(self, daily_sales_list: List[float], lead_time: int) -> float:
        """安全库存 = Z × std × √lead_time"""
        if not daily_sales_list or all(v == 0 for v in daily_sales_list):
            return 0
        mean = sum(daily_sales_list) / len(daily_sales_list)
        variance = sum((x - mean) ** 2 for x in daily_sales_list) / len(daily_sales_list)
        std = math.sqrt(variance)
        return self.z_score * std * math.sqrt(max(lead_time, 1))
