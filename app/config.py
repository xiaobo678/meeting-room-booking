# -*- coding: utf-8 -*-
"""全局配置：路径、数据库、大模型参数。

所有可变项都优先读环境变量，方便在不同机器上直接跑。
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
KNOWLEDGE_DIR = BASE_DIR / "knowledge"

# 数据库文件放在项目根目录，删掉即重置
DB_PATH = BASE_DIR / "meeting.db"

# ---- 大模型配置（不填也能跑，会自动降级为本地知识库回答）----
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "40"))

# 检索时送入模型的片段数量
RETRIEVE_TOP_K = int(os.getenv("RETRIEVE_TOP_K", "3"))

# 签到宽限：会议开始后多少分钟以内算「准时」
CHECKIN_GRACE_MINUTES = int(os.getenv("CHECKIN_GRACE_MINUTES", "10"))
