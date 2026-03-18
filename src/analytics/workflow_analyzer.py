"""
业务流程分析器
基于 config/business_rules.yaml 中的节点配置，查询各节点实时数据
"""
from typing import List, Dict, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.utils.helpers import get_business_rules
from src.data_processing.sales_calculator import _gmt_days_ago


class WorkflowAnalyzer:
    """ERP 业务流程分析器"""

    def __init__(self, session: Session):
        self.session = session
        self.nodes = [
            n for n in get_business_rules().get('workflow_nodes', [])
            if n.get('enabled', True)
        ]

    def get_workflow_data(self) -> Dict:
        """
        获取流程图数据（Plotly Sankey 格式）
        返回节点列表和连接关系，附带实时数量
        """
        node_counts = self._query_node_counts()

        # 构建节点索引
        node_ids   = [n['id'] for n in self.nodes]
        node_index = {nid: i for i, nid in enumerate(node_ids)}

        labels  = []
        colors  = []
        counts  = []
        sources = []
        targets = []
        values  = []

        for node in self.nodes:
            count = node_counts.get(node['id'], 0)
            labels.append(f"{node['name']}\n({count:,})")
            colors.append(node.get('color', '#3498db'))
            counts.append(count)

        # 构建连接
        for node in self.nodes:
            for next_id in node.get('next_nodes', []):
                if next_id in node_index:
                    src_count = node_counts.get(node['id'], 0)
                    tgt_count = node_counts.get(next_id, 0)
                    flow = max(1, min(src_count, tgt_count))  # 至少为1避免Sankey报错
                    sources.append(node_index[node['id']])
                    targets.append(node_index[next_id])
                    values.append(flow)

        return {
            'node_labels': labels,
            'node_colors': colors,
            'node_counts': counts,
            'source': sources,
            'target': targets,
            'values': values,
            'node_ids': node_ids,
        }

    def get_node_detail(self, node_id: str) -> Optional[Dict]:
        """获取单个节点的详细信息"""
        node = next((n for n in self.nodes if n['id'] == node_id), None)
        if not node:
            return None
        count = self._query_single_node(node)
        return {
            'id': node['id'],
            'name': node['name'],
            'count': count,
            'table': node.get('table', ''),
            'color': node.get('color', '#3498db'),
        }

    def get_workflow_table(self) -> List[Dict]:
        """表格形式的流程数据"""
        node_counts = self._query_node_counts()
        result = []
        for node in self.nodes:
            result.append({
                '流程节点': node['name'],
                '数据表': node.get('table', ''),
                '当前数量': node_counts.get(node['id'], 0),
                '颜色标识': node.get('color', ''),
            })
        return result

    # ── 私有方法 ──────────────────────────────────────────────────────────────

    def _query_node_counts(self) -> Dict[str, int]:
        """批量查询所有节点数量"""
        counts = {}
        for node in self.nodes:
            try:
                counts[node['id']] = self._query_single_node(node)
            except Exception:
                counts[node['id']] = 0
        return counts

    def _query_single_node(self, node: Dict) -> int:
        """查询单个节点数量"""
        table = node.get('table')
        if not table:
            return 0

        status_field = node.get('status_field')
        status_value = node.get('status_value')

        try:
            if status_field and status_value is not None:
                sql = f"SELECT COUNT(*) FROM `{table}` WHERE `{status_field}` = :val"
                result = self.session.execute(text(sql), {'val': status_value})
            else:
                # 无状态筛选，取近30天总量
                time_30d = _gmt_days_ago(30)
                if 'paid_time' in table or 'orders' in table:
                    sql = f"SELECT COUNT(*) FROM `{table}`"
                else:
                    sql = f"SELECT COUNT(*) FROM `{table}`"
                result = self.session.execute(text(sql))

            row = result.fetchone()
            return int(row[0]) if row else 0
        except Exception:
            return 0
