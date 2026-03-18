"""
选品决策分析器
多维度评分推荐高潜力产品，支持创业选品决策
"""
from typing import List, Dict, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.database.models import (
    ProductsSalesStatistics, Products, ProductsParameters, ProductsSuppliers,
    ProductsStocks, ProductsStocksDistribution,
    Suppliers, OrdersProfitsInfo,
    BatchWarehousingRecord,
)
from src.data_processing.sales_calculator import _gmt_days_ago, TREND_TEXT
from src.data_processing.profit_calculator import ProfitCalculator
from src.utils.helpers import get_business_rules


class ProductSelectionAnalyzer:
    """
    选品分析器
    评分维度：利润率(30%) + 销量趋势(25%) + 竞争度(20%) + 资金周转率(15%) + 供应商稳定性(10%)
    """

    def __init__(self, session: Session):
        self.session = session
        self.profit_calc = ProfitCalculator(session)
        rules = get_business_rules()
        self.weights = rules.get('scoring_weights', {}).get('product_selection', {
            'profit_rate': 0.30,
            'sales_trend': 0.25,
            'competition': 0.20,
            'turnover': 0.15,
            'supplier_stability': 0.10,
        })

    def get_recommendations(self, shop_ids: List[int], limit: int = 20) -> List[Dict]:
        """获取选品推荐列表，按综合得分排序"""
        candidates = self._fetch_candidates(shop_ids)
        results = []

        for item in candidates:
            profit_rate = self.profit_calc.get_profit_rate(
                item['products_id'], item['products_options_values_id'], shop_ids
            )
            available_stock = self._get_available_stock(
                item['products_id'], item['products_options_values_id'], shop_ids
            )
            daily_avg = item['sales_30d'] / 30 if item['sales_30d'] else 0
            doh = (available_stock / daily_avg) if daily_avg > 0 else 999

            scores = {
                'profit':   self._score_profit(profit_rate),
                'trend':    self._score_trend(item['trend_flag']),
                'competition': self._score_competition(item['supplier_count']),
                'turnover': self._score_turnover(doh),
                'supplier': self._score_supplier(item['cooperation_times']),
            }
            total = (
                scores['profit']      * self.weights.get('profit_rate', 0.30) +
                scores['trend']       * self.weights.get('sales_trend', 0.25) +
                scores['competition'] * self.weights.get('competition', 0.20) +
                scores['turnover']    * self.weights.get('turnover', 0.15) +
                scores['supplier']    * self.weights.get('supplier_stability', 0.10)
            )

            results.append({
                **item,
                'profit_rate':      profit_rate,
                'available_stock':  available_stock,
                'daily_avg':        round(daily_avg, 2),
                'doh':              round(doh, 1) if doh < 999 else None,
                'scores':           scores,
                'total_score':      round(total, 1),
                'recommendation':   self._recommendation(total, profit_rate, item['trend_flag']),
            })

        results.sort(key=lambda x: x['total_score'], reverse=True)
        return results[:limit]

    # ── 评分算法 ──────────────────────────────────────────────────────────────

    def _score_profit(self, profit_rate: float) -> float:
        """>30%=100分，<10%=0分，线性插值"""
        if profit_rate >= 0.30:
            return 100.0
        if profit_rate <= 0.10:
            return 0.0
        return (profit_rate - 0.10) / 0.20 * 100

    def _score_trend(self, trend_flag: int) -> float:
        return {1: 100, 3: 75, 0: 50, 4: 25, 2: 0}.get(trend_flag, 50)

    def _score_competition(self, supplier_count: int) -> float:
        """供应商数量越少竞争度越低，得分越高"""
        if supplier_count <= 1:
            return 100.0
        if supplier_count >= 10:
            return 0.0
        return (10 - supplier_count) / 9 * 100

    def _score_turnover(self, doh: float) -> float:
        """DOH 越低资金周转越快，得分越高"""
        if doh is None or doh >= 999:
            return 0.0
        if doh <= 30:
            return 100.0
        if doh >= 90:
            return 0.0
        return (90 - doh) / 60 * 100

    def _score_supplier(self, cooperation_times: int) -> float:
        """合作次数越多供应商越稳定"""
        return min(cooperation_times / 10, 1.0) * 100

    def _recommendation(self, score: float, profit_rate: float, trend_flag: int) -> str:
        if score >= 75 and profit_rate >= 0.25:
            return "⭐ 强烈推荐 - 高利润高潜力"
        if score >= 60:
            return "✅ 推荐 - 综合表现良好"
        if trend_flag == 1 and profit_rate >= 0.20:
            return "📈 关注 - 上升趋势，利润尚可"
        if score >= 40:
            return "⚠️ 谨慎 - 部分指标偏弱"
        return "❌ 不推荐 - 综合得分偏低"

    # ── 数据查询 ──────────────────────────────────────────────────────────────

    def _fetch_candidates(self, shop_ids: List[int]) -> List[Dict]:
        time_30d = _gmt_days_ago(30)
        time_3d  = _gmt_days_ago(3)
        time_7d  = _gmt_days_ago(7)
        time_15d = _gmt_days_ago(15)

        rows = (
            self.session.query(
                ProductsSalesStatistics.products_id,
                ProductsSalesStatistics.products_options_values_id,
                ProductsParameters.products_unique_number.label('sku'),
                Products.title.label('product_title'),
                func.sum(
                    func.IF(ProductsSalesStatistics.paid_time > time_3d,
                            ProductsSalesStatistics.products_number, 0)
                ).label('sales_3d'),
                func.sum(
                    func.IF(ProductsSalesStatistics.paid_time > time_7d,
                            ProductsSalesStatistics.products_number, 0)
                ).label('sales_7d'),
                func.sum(
                    func.IF(ProductsSalesStatistics.paid_time > time_15d,
                            ProductsSalesStatistics.products_number, 0)
                ).label('sales_15d'),
                func.sum(ProductsSalesStatistics.products_number).label('sales_30d'),
                Suppliers.id.label('supplier_id'),
                Suppliers.supplier_name,
                Suppliers.linkman.label('contact_name'),
                Suppliers.phone,
                Suppliers.email,
                Suppliers.contact_type_val.label('wechat'),
                ProductsParameters.products_purchases_price,
            )
            .join(ProductsParameters,
                  (ProductsSalesStatistics.products_id == ProductsParameters.products_id) &
                  (ProductsSalesStatistics.products_options_values_id == ProductsParameters.products_options_values_id) &
                  (ProductsParameters.shops_id == 1))
            .join(Products, ProductsSalesStatistics.products_id == Products.id)
            .outerjoin(
                ProductsSuppliers,
                (ProductsSalesStatistics.products_id == ProductsSuppliers.products_id) &
                (ProductsSuppliers.default_flag == 1)
            )
            .outerjoin(Suppliers, ProductsSuppliers.suppliers_id == Suppliers.id)
            .filter(
                ProductsSalesStatistics.paid_time >= time_30d,
                ProductsSalesStatistics.hidden == 0,
                ProductsSalesStatistics.shop_id.in_(shop_ids),
            )
            .group_by(
                ProductsSalesStatistics.products_id,
                ProductsSalesStatistics.products_options_values_id,
            )
            .having(func.sum(ProductsSalesStatistics.products_number) > 0)
            .order_by(func.sum(ProductsSalesStatistics.products_number).desc())
            .limit(100)  # 取前100候选，再评分排序
            .all()
        )

        result = []
        for row in rows:
            s3  = int(row.sales_3d or 0)
            s7  = int(row.sales_7d or 0)
            s15 = int(row.sales_15d or 0)
            s30 = int(row.sales_30d or 0)
            trend_flag = self._calc_trend(s3, s7, s15, s30)

            supplier_count = self._get_supplier_count(
                row.products_id, row.products_options_values_id)
            cooperation_times = self._get_cooperation_times(row.supplier_id)

            result.append({
                'products_id': row.products_id,
                'products_options_values_id': row.products_options_values_id,
                'sku': row.sku or '',
                'product_title': row.product_title or '',
                'sales_3d': s3, 'sales_7d': s7, 'sales_30d': s30,
                'trend_flag': trend_flag,
                'trend_text': TREND_TEXT[trend_flag],
                'supplier_id': row.supplier_id,
                'supplier_name': row.supplier_name or '未知',
                'contact_name': row.contact_name or '',
                'phone': row.phone or '',
                'email': row.email or '',
                'wechat': row.wechat or '',
                'purchase_price': float(row.products_purchases_price or 0),
                'supplier_count': supplier_count,
                'cooperation_times': cooperation_times,
            })
        return result

    def _calc_trend(self, s3, s7, s15, s30) -> int:
        avg3  = s3  / 3
        avg7  = s7  / 7
        avg15 = s15 / 15
        avg30 = s30 / 30
        if avg3 > avg7 > avg15 > avg30:
            return 1
        if avg3 < avg7 < avg15 < avg30:
            return 2
        if (avg3 + avg7) > (avg15 + avg30):
            return 3
        if (avg3 + avg7) < (avg15 + avg30):
            return 4
        return 0

    def _get_available_stock(self, products_id, products_options_values_id, shop_ids) -> int:
        stocks = self.session.query(func.sum(ProductsStocks.stocks_number)).filter(
            ProductsStocks.products_id == products_id,
            ProductsStocks.products_options_values_id == products_options_values_id,
            ProductsStocks.shops_id.in_(shop_ids),
        ).scalar() or 0
        dist = self.session.query(func.sum(ProductsStocksDistribution.stocks_distribution_number)).filter(
            ProductsStocksDistribution.products_id == products_id,
            ProductsStocksDistribution.products_options_values_id == products_options_values_id,
            ProductsStocksDistribution.shops_id.in_(shop_ids),
        ).scalar() or 0
        return max(0, int(stocks) - int(dist))

    def _get_supplier_count(self, products_id, products_options_values_id) -> int:
        """获取该产品的供应商数量（从 ts_products_suppliers）"""
        return self.session.query(func.count(func.distinct(ProductsSuppliers.suppliers_id))).filter(
            ProductsSuppliers.products_id == products_id,
            ProductsSuppliers.status == 1,
        ).scalar() or 1

    def _get_cooperation_times(self, supplier_id) -> int:
        if not supplier_id:
            return 0
        return self.session.query(func.count(BatchWarehousingRecord.id)).filter(
            BatchWarehousingRecord.shops_id == 1,
        ).scalar() or 0
