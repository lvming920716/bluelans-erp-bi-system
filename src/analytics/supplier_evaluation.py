"""
供应商评估分析器
评估维度：价格竞争力(25%) + 质量稳定性(25%) + 交期准时率(20%) + 合作稳定性(15%) + 响应速度(15%)
"""
from typing import List, Dict, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.database.models import (
    Suppliers, ProductsParameters, ProductsSuppliers,
    BatchWarehousingRecord, OrdersProfitsInfo,
)
from src.data_processing.sales_calculator import _gmt_days_ago
from src.utils.helpers import get_business_rules


GRADE_MAP = {
    (90, 101): ('A', '优质供应商，优先合作', '#27ae60'),
    (75, 90):  ('B', '合格供应商，可以合作', '#2980b9'),
    (60, 75):  ('C', '一般供应商，谨慎合作', '#f39c12'),
    (0,  60):  ('D', '不推荐合作',           '#e74c3c'),
}


def _get_grade(score: float):
    for (lo, hi), (grade, desc, color) in GRADE_MAP.items():
        if lo <= score < hi:
            return grade, desc, color
    return 'D', '不推荐合作', '#e74c3c'


class SupplierEvaluator:
    """供应商评估器"""

    def __init__(self, session: Session):
        self.session = session
        rules = get_business_rules()
        self.weights = rules.get('scoring_weights', {}).get('supplier_evaluation', {
            'price_competitiveness': 0.25,
            'quality_stability':     0.25,
            'delivery_on_time':      0.20,
            'cooperation_stability': 0.15,
            'response_speed':        0.15,
        })

    def get_all_suppliers(self) -> List[Dict]:
        """获取所有供应商基础信息"""
        rows = (
            self.session.query(
                Suppliers.id,
                Suppliers.supplier_name,
                Suppliers.linkman.label('contact_name'),
                Suppliers.phone,
                Suppliers.email,
                Suppliers.contact_type_val.label('wechat'),
                func.count(func.distinct(ProductsSuppliers.products_id)).label('product_count'),
            )
            .outerjoin(ProductsSuppliers, Suppliers.id == ProductsSuppliers.suppliers_id)
            .group_by(Suppliers.id)
            .order_by(func.count(func.distinct(ProductsSuppliers.products_id)).desc())
            .all()
        )
        return [
            {
                'id': r.id,
                'supplier_name': r.supplier_name or '未知',
                'contact_name': r.contact_name or '',
                'phone': r.phone or '',
                'email': r.email or '',
                'wechat': r.wechat or '',
                'product_count': int(r.product_count or 0),
            }
            for r in rows
        ]

    def evaluate(self, supplier_id: int) -> Dict:
        """综合评估单个供应商"""
        purchase_data = self._get_purchase_data(supplier_id)

        scores = {
            'price':    self._score_price(supplier_id, purchase_data),
            'quality':  self._score_quality(purchase_data),
            'delivery': self._score_delivery(purchase_data),
            'stability': self._score_stability(purchase_data),
            'response': 60.0,  # 响应速度暂无数据，给中等分
        }
        total = (
            scores['price']    * self.weights.get('price_competitiveness', 0.25) +
            scores['quality']  * self.weights.get('quality_stability', 0.25) +
            scores['delivery'] * self.weights.get('delivery_on_time', 0.20) +
            scores['stability']* self.weights.get('cooperation_stability', 0.15) +
            scores['response'] * self.weights.get('response_speed', 0.15)
        )
        grade, desc, color = _get_grade(total)

        return {
            'total_score': round(total, 1),
            'grade': grade,
            'grade_desc': desc,
            'grade_color': color,
            'scores': scores,
            'purchase_data': purchase_data,
        }

    def compare_suppliers_for_product(
        self, products_id: int, products_options_values_id: int
    ) -> List[Dict]:
        """同一产品的多供应商对比"""
        rows = (
            self.session.query(
                Suppliers.id,
                Suppliers.supplier_name,
                Suppliers.linkman.label('contact_name'),
                Suppliers.phone,
                Suppliers.email,
                Suppliers.contact_type_val.label('wechat'),
                ProductsParameters.products_purchases_price,
                ProductsParameters.promotion_cost,
            )
            .join(ProductsSuppliers, Suppliers.id == ProductsSuppliers.suppliers_id)
            .join(
                ProductsParameters,
                (ProductsSuppliers.products_id == ProductsParameters.products_id) &
                (ProductsParameters.shops_id == 1)
            )
            .filter(
                ProductsParameters.products_id == products_id,
                ProductsParameters.products_options_values_id == products_options_values_id,
            )
            .all()
        )

        result = []
        for r in rows:
            eval_data = self.evaluate(r.id)
            result.append({
                'supplier_id': r.id,
                'supplier_name': r.supplier_name or '未知',
                'contact_name': r.contact_name or '',
                'phone': r.phone or '',
                'email': r.email or '',
                'wechat': r.wechat or '',
                'purchase_price': float(r.products_purchases_price or 0),
                'promotion_cost': float(r.promotion_cost or 0),
                'total_score': eval_data['total_score'],
                'grade': eval_data['grade'],
                'grade_color': eval_data['grade_color'],
                'cooperation_times': eval_data['purchase_data'].get('total_orders', 0),
                'total_amount': eval_data['purchase_data'].get('total_amount', 0),
            })

        result.sort(key=lambda x: x['total_score'], reverse=True)
        return result

    # ── 内部评分方法 ──────────────────────────────────────────────────────────

    def _get_purchase_data(self, supplier_id: int) -> Dict:
        """获取供应商采购历史数据"""
        rows = (
            self.session.query(
                func.count(BatchWarehousingRecord.id).label('total_orders'),
                func.sum(
                    BatchWarehousingRecord.purchases_price * BatchWarehousingRecord.purchases_number
                ).label('total_amount'),
                func.avg(BatchWarehousingRecord.purchases_price).label('avg_price'),
            )
            .join(ProductsSuppliers,
                  ProductsSuppliers.suppliers_id == supplier_id)
            .join(ProductsParameters,
                  (BatchWarehousingRecord.products_id == ProductsParameters.products_id) &
                  (BatchWarehousingRecord.products_options_values_id == ProductsParameters.products_options_values_id) &
                  (ProductsParameters.shops_id == 1) &
                  (ProductsParameters.products_id == ProductsSuppliers.products_id))
            .filter(
                BatchWarehousingRecord.status == 1,
            )
            .first()
        )
        return {
            'total_orders': int(rows.total_orders or 0) if rows else 0,
            'total_amount': float(rows.total_amount or 0) if rows else 0,
            'avg_price':    float(rows.avg_price or 0) if rows else 0,
        }

    def _score_price(self, supplier_id: int, purchase_data: Dict) -> float:
        """价格竞争力：与同类供应商平均价对比"""
        avg_price = purchase_data.get('avg_price', 0)
        if avg_price <= 0:
            return 50.0
        # 查询所有供应商平均价
        overall_avg = self.session.query(
            func.avg(BatchWarehousingRecord.purchases_price)
        ).filter(BatchWarehousingRecord.status == 1).scalar() or avg_price

        if overall_avg <= 0:
            return 50.0
        ratio = avg_price / float(overall_avg)
        # 价格越低得分越高
        if ratio <= 0.8:
            return 100.0
        if ratio >= 1.2:
            return 0.0
        return (1.2 - ratio) / 0.4 * 100

    def _score_quality(self, purchase_data: Dict) -> float:
        """质量稳定性：暂用合作次数作为代理指标"""
        times = purchase_data.get('total_orders', 0)
        return min(times / 20, 1.0) * 100

    def _score_delivery(self, purchase_data: Dict) -> float:
        """交期准时率：暂用合作次数作为代理指标"""
        times = purchase_data.get('total_orders', 0)
        return min(times / 15, 1.0) * 100

    def _score_stability(self, purchase_data: Dict) -> float:
        """合作稳定性：合作次数 + 总金额"""
        times = purchase_data.get('total_orders', 0)
        amount = purchase_data.get('total_amount', 0)
        score_times  = min(times / 10, 1.0) * 60
        score_amount = min(amount / 100000, 1.0) * 40
        return score_times + score_amount
