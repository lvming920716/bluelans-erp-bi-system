"""通用工具函数"""
import os
from typing import List
from src.utils.config_loader import ConfigLoader

_rules_config = None


def get_business_rules() -> dict:
    global _rules_config
    if _rules_config is None:
        config_path = os.path.join(os.path.dirname(__file__), '..', '..', 'config', 'business_rules.yaml')
        _rules_config = ConfigLoader.load_yaml(config_path)
    return _rules_config


def get_overseas_shop_ids() -> List[int]:
    return get_business_rules().get('overseas_shop_ids', [2, 356, 355, 10])


def get_domestic_shop_ids() -> List[int]:
    return get_business_rules().get('domestic_shop_ids', [1, 74])


def format_currency(value: float, symbol: str = '¥') -> str:
    if value >= 10000:
        return f"{symbol}{value/10000:.1f}万"
    return f"{symbol}{value:,.2f}"


def format_percent(value: float) -> str:
    return f"{value:.1f}%"


def is_demo_mode() -> bool:
    return os.getenv('DEMO_MODE', 'false').lower() == 'true'
