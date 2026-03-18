import logging
import os
from typing import Optional

from sqlalchemy import create_engine, pool, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.declarative import declarative_base

from src.utils.config_loader import ConfigLoader

logger = logging.getLogger(__name__)

Base = declarative_base()

# 配置文件路径（相对于项目根目录）
_CONFIG_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'config', 'database.yaml')


class DatabaseManager:
    """数据库连接管理器，支持多数据库连接池"""

    def __init__(self, config_path: str = None):
        config_path = config_path or _CONFIG_PATH
        self.config = ConfigLoader.load_yaml(config_path)
        self._engines = {}
        self._session_makers = {}
        self._init_engines()

    def _init_engines(self):
        for db_name, db_config in self.config['databases'].items():
            url = (
                f"mysql+pymysql://{db_config['user']}:{db_config['password']}"
                f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
                f"?charset={db_config['charset']}"
            )
            engine = create_engine(
                url,
                poolclass=pool.QueuePool,
                pool_size=db_config.get('pool_size', 5),
                max_overflow=db_config.get('max_overflow', 10),
                pool_recycle=db_config.get('pool_recycle', 3600),
                pool_pre_ping=db_config.get('pool_pre_ping', True),
                echo=False,
            )
            self._engines[db_name] = engine
            self._session_makers[db_name] = sessionmaker(bind=engine, autocommit=False, autoflush=False)
            logger.info(f"数据库引擎初始化: {db_name} -> {db_config['host']}:{db_config['port']}/{db_config['database']}")

    def get_session(self, db_name: str = 'readonly') -> Session:
        if db_name not in self._session_makers:
            raise ValueError(f"未知数据库配置: {db_name}")
        return self._session_makers[db_name]()

    def get_engine(self, db_name: str = 'readonly'):
        if db_name not in self._engines:
            raise ValueError(f"未知数据库配置: {db_name}")
        return self._engines[db_name]

    def test_connection(self, db_name: str = 'readonly') -> bool:
        try:
            with self._engines[db_name].connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info(f"数据库连接测试成功: {db_name}")
            return True
        except Exception as e:
            logger.error(f"数据库连接测试失败: {db_name} - {e}")
            return False

    def close_all(self):
        for engine in self._engines.values():
            engine.dispose()
        logger.info("所有数据库连接已关闭")


_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager
