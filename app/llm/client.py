# -*- coding: utf-8 -*-
"""大模型调用：OpenAI 兼容的 /chat/completions 协议。

没有配置 LLM_API_KEY 时不会报错，会自动走本地兜底回答，
保证项目在离线环境也能演示完整链路。
"""
import json
import urllib.error
import urllib.request

from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT

SYSTEM_PROMPT = """你是「会议室预约系统」的业务助手。
只根据提供的【参考资料】回答，不要编造。
回答要具体、可执行：涉及规则时说明触发条件与后果。
如果参考资料里没有答案，直接说「资料里没有写」，并建议联系行政管理员。
回答控制在 200 字以内，必要时用短列表。"""


class LLMClient:
    def __init__(self, api_key: str = None, base_url: str = None,
                 model: str = None, timeout: int = None):
        self.api_key = LLM_API_KEY if api_key is None else api_key
        self.base_url = (LLM_BASE_URL if base_url is None else base_url).rstrip("/")
        self.model = LLM_MODEL if model is None else model
        self.timeout = LLM_TIMEOUT if timeout is None else timeout

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def chat(self, messages: list) -> str:
        """messages: [{"role": "user", "content": "..."}, ...]"""
        if not self.available:
            raise RuntimeError("未配置 LLM_API_KEY")

        payload = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            "temperature": 0.2,
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"大模型接口返回 {exc.code}：{detail}") from exc
        except Exception as exc:
            raise RuntimeError(f"大模型调用失败：{exc}") from exc

        try:
            return body["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError) as exc:
            raise RuntimeError(f"大模型返回结构异常：{body}") from exc


def build_prompt(question: str, contexts: list) -> str:
    if not contexts:
        return f"问题：{question}\n\n【参考资料】无"
    blocks = []
    for i, c in enumerate(contexts, 1):
        blocks.append(f"[{i}] 《{c['doc']} · {c['section']}》\n{c['content']}")
    return "【参考资料】\n" + "\n\n".join(blocks) + f"\n\n【问题】\n{question}"


def fallback_answer(question: str, contexts: list) -> str:
    """没有大模型时的本地回答：直接给出最相关的知识库片段。"""
    if not contexts:
        return (
            f"知识库里没有检索到和「{question}」相关的内容。\n"
            "可以换个说法，比如「预约冲突怎么处理」「多大会议室需要审批」「超时未签到会怎样」。"
        )
    top = contexts[0]
    text = top["content"]
    # 去掉 Markdown 标题符，保持纯文本好读
    for mark in ("### ", "## ", "# "):
        text = text.replace(mark, "")
    text = "\n".join(line for line in text.splitlines() if line.strip())
    return (
        f"（当前未配置大模型，下面是知识库中最相关的原文）\n\n"
        f"**{top['doc']} · {top['section']}**\n\n{text}"
    )
