import os
import re
import yaml
from typing import Any, Dict
from dotenv import load_dotenv

load_dotenv()


class ConfigLoader:
    """配置文件加载器，支持环境变量替换"""

    @staticmethod
    def load_yaml(file_path: str) -> Dict[str, Any]:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        # 替换 ${VAR} 格式的环境变量
        def replace_env(match):
            key = match.group(1)
            return os.environ.get(key, match.group(0))
        content = re.sub(r'\$\{(\w+)\}', replace_env, content)
        return yaml.safe_load(content)

    @staticmethod
    def get_env(key: str, default: Any = None) -> Any:
        return os.getenv(key, default)
