# -*- coding: utf-8 -*-
import os
from typing import Optional
from dotenv import load_dotenv

# 加载 .env 文件（优先从 server 目录加载）
dotenv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)
else:
    # 如果 server/.env 不存在，尝试加载项目根目录的 .env
    load_dotenv()

# DeepSeek API配置
DEEPSEEK_API_KEY: Optional[str] = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_API_URL: str = "https://api.deepseek.com/v1/chat/completions"

# 通义千问API配置（用于测试）
QWEN_API_KEY: Optional[str] = os.getenv("QWEN_API_KEY")
QWEN_API_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"

# 默认使用Qwen-Long模型（支持直接处理文件）
DEFAULT_MODEL: str = "qwen-long"

# 临时文件存储目录
TEMP_DIR: str = os.path.join(os.path.dirname(__file__), "temp")
os.makedirs(TEMP_DIR, exist_ok=True)