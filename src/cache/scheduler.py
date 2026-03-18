import logging
from typing import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


class CacheScheduler:
    """定时缓存更新调度器"""

    def __init__(self):
        self._scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
        self._started = False

    def add_interval_job(self, func: Callable, hours: int = 0, minutes: int = 0, job_id: str = None):
        self._scheduler.add_job(
            func,
            trigger=IntervalTrigger(hours=hours, minutes=minutes),
            id=job_id,
            replace_existing=True,
            misfire_grace_time=60,
        )

    def add_cron_job(self, func: Callable, hour: int, minute: int = 0, job_id: str = None):
        self._scheduler.add_job(
            func,
            trigger=CronTrigger(hour=hour, minute=minute),
            id=job_id,
            replace_existing=True,
            misfire_grace_time=300,
        )

    def start(self):
        if not self._started:
            self._scheduler.start()
            self._started = True
            logger.info("定时任务调度器已启动")

    def stop(self):
        if self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False
            logger.info("定时任务调度器已停止")

    def register_default_jobs(self, etl_processor):
        """注册默认的缓存更新任务"""
        # 每小时更新核心指标
        self.add_interval_job(
            etl_processor.update_dashboard_metrics,
            hours=1,
            job_id='update_metrics'
        )
        # 每30分钟更新流程图数据
        self.add_interval_job(
            etl_processor.update_workflow_data,
            minutes=30,
            job_id='update_workflow'
        )
        # 每天凌晨2点更新历史趋势
        self.add_cron_job(
            etl_processor.update_historical_trends,
            hour=2,
            minute=0,
            job_id='update_trends'
        )
        # 每6小时更新供应商评估
        self.add_interval_job(
            etl_processor.update_supplier_evaluation,
            hours=6,
            job_id='update_suppliers'
        )
        logger.info("默认定时任务已注册")


_scheduler: CacheScheduler = None


def get_scheduler() -> CacheScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = CacheScheduler()
    return _scheduler
