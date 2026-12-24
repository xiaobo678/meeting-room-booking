# -*- coding: utf-8 -*-
"""大模型调用包。"""
from app.llm.client import LLMClient, build_prompt, fallback_answer

__all__ = ["LLMClient", "build_prompt", "fallback_answer"]
