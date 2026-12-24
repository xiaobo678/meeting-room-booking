# -*- coding: utf-8 -*-
"""问答接口：Markdown 检索 + 大模型生成（无 Key 自动降级）。"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.config import KNOWLEDGE_DIR, RETRIEVE_TOP_K
from app.llm.client import LLMClient, build_prompt, fallback_answer
from app.retriever import MarkdownRetriever

router = APIRouter(prefix="/api/chat", tags=["问答"])

_retriever = MarkdownRetriever(KNOWLEDGE_DIR)
_llm = LLMClient()


class ChatIn(BaseModel):
    message: str = Field(..., min_length=1, description="用户问题")
    top_k: int = Field(RETRIEVE_TOP_K, ge=1, le=8, description="检索片段数")


@router.post("", summary="基于 knowledge/ 资料回答问题")
def chat(body: ChatIn):
    contexts = _retriever.search(body.message, body.top_k)
    sources = [
        {"doc": c["doc"], "section": c["section"], "source": c["source"], "score": c["score"]}
        for c in contexts
    ]

    engine = "local"
    if _llm.available:
        try:
            answer = _llm.chat([{"role": "user", "content": build_prompt(body.message, contexts)}])
            engine = f"llm:{_llm.model}"
        except Exception as exc:  # 模型挂了也不能让页面白屏
            answer = fallback_answer(body.message, contexts) + f"\n\n（大模型调用失败，已降级：{exc}）"
            engine = "local-fallback"
    else:
        answer = fallback_answer(body.message, contexts)

    return {"ok": True, "data": {"answer": answer, "sources": sources, "engine": engine}}


@router.post("/reload", summary="重新加载知识库（改完 md 不用重启）")
def reload_kb():
    return {"ok": True, "data": {"chunks": _retriever.reload()}}
