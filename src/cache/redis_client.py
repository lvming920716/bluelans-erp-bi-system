import json
import logging
import os
import pickle
from typing import Any, Optional

import redis

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis 缓存客户端封装"""

    def __init__(self):
        self._client: Optional[redis.Redis] = None
        self._available = False
        self._connect()

    def _connect(self):
        try:
            self._client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                password=os.getenv('REDIS_PASSWORD') or None,
                db=0,
                decode_responses=False,
                socket_connect_timeout=3,
                socket_timeout=3,
            )
            self._client.ping()
            self._available = True
            logger.info("Redis 连接成功")
        except Exception as e:
            self._available = False
            logger.warning(f"Redis 不可用，将跳过缓存: {e}")

    @property
    def available(self) -> bool:
        return self._available

    def get(self, key: str) -> Optional[Any]:
        if not self._available:
            return None
        try:
            data = self._client.get(key)
            if data is None:
                return None
            return pickle.loads(data)
        except Exception as e:
            logger.warning(f"Redis get 失败 [{key}]: {e}")
            return None

    def set(self, key: str, value: Any, ex: int = 3600) -> bool:
        if not self._available:
            return False
        try:
            self._client.set(key, pickle.dumps(value), ex=ex)
            return True
        except Exception as e:
            logger.warning(f"Redis set 失败 [{key}]: {e}")
            return False

    def delete(self, key: str) -> bool:
        if not self._available:
            return False
        try:
            self._client.delete(key)
            return True
        except Exception as e:
            logger.warning(f"Redis delete 失败 [{key}]: {e}")
            return False

    def delete_pattern(self, pattern: str) -> int:
        """删除匹配 pattern 的所有 key"""
        if not self._available:
            return 0
        try:
            keys = self._client.keys(pattern)
            if keys:
                return self._client.delete(*keys)
            return 0
        except Exception as e:
            logger.warning(f"Redis delete_pattern 失败 [{pattern}]: {e}")
            return 0

    def flush_all(self):
        """清空所有缓存（谨慎使用）"""
        if not self._available:
            return
        try:
            self._client.flushdb()
            logger.info("Redis 缓存已清空")
        except Exception as e:
            logger.warning(f"Redis flush 失败: {e}")


# 缓存键常量
class CacheKeys:
    # 核心看板
    DASHBOARD_METRICS = "dashboard:metrics:{date_range}"
    HOT_PRODUCTS = "dashboard:hot_products:{date_range}:{shop_ids}"
    ORDER_TREND = "dashboard:order_trend:{date_range}"
    WAREHOUSE_DIST = "dashboard:warehouse_dist:{date_range}"

    # 流程图
    WORKFLOW_DATA = "workflow:process_data"
    WORKFLOW_NODE = "workflow:node:{node_id}"

    # 供应商
    SUPPLIER_EVAL = "supplier:evaluation:{supplier_id}"
    SUPPLIER_COMPARE = "supplier:compare:{product_id}:{povid}"

    # 库存
    INVENTORY_OPT = "inventory:optimization:{shop_id}"
    SLOW_MOVING = "inventory:slow_moving:{shop_id}"

    # 选品
    PRODUCT_SELECTION = "product:selection:{filter_hash}"

    @staticmethod
    def format(template: str, **kwargs) -> str:
        return template.format(**kwargs)


# TTL 常量（秒）
class CacheTTL:
    METRICS = int(os.getenv('CACHE_TTL_METRICS', 3600))        # 1小时
    HOT_PRODUCTS = int(os.getenv('CACHE_TTL_HOT_PRODUCTS', 3600))
    WORKFLOW = int(os.getenv('CACHE_TTL_WORKFLOW', 1800))       # 30分钟
    SUPPLIER = int(os.getenv('CACHE_TTL_SUPPLIER', 21600))      # 6小时
    INVENTORY = 7200                                             # 2小时
    TRENDS = 86400                                               # 24小时


_redis_client: Optional[RedisClient] = None


def get_redis_client() -> RedisClient:
    global _redis_client
    if _redis_client is None:
        _redis_client = RedisClient()
    return _redis_client
