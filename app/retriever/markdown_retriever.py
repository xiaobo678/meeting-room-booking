# -*- coding: utf-8 -*-
"""Markdown 资料检索：把 knowledge/ 下的文档切块并做关键词打分。

不依赖向量库，纯标准库实现，保证任何机器上拉下来就能跑。
"""
import math
import re
from pathlib import Path
from typing import List

CJK = re.compile(r"[\u4e00-\u9fff]+")
WORD = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*|\d+")


def tokenize(text: str) -> List[str]:
    """中文按二元组切，英文/数字按单词切。"""
    text = text.lower()
    tokens = []
    for seg in CJK.findall(text):
        if len(seg) == 1:
            tokens.append(seg)
        else:
            tokens.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    tokens.extend(WORD.findall(text))
    return tokens


class MarkdownRetriever:
    def __init__(self, root: Path, max_chars: int = 900):
        self.root = Path(root)
        self.max_chars = max_chars
        self.chunks: List[dict] = []
        self._df: dict = {}
        self._idf: dict = {}
        self.reload()

    # ------------------------------------------------------------------ 加载
    def reload(self) -> int:
        self.chunks = []
        if not self.root.exists():
            return 0
        for path in sorted(self.root.rglob("*.md")):
            self._load_file(path)
        self._build_idf()
        return len(self.chunks)

    def _load_file(self, path: Path) -> None:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        title = path.stem
        buf, buf_title = [], title
        for line in raw.splitlines():
            if line.startswith("#"):
                if buf:
                    self._push(path, title, buf_title, buf)
                    buf = []
                buf_title = line.lstrip("#").strip() or title
                buf.append(line)
            else:
                buf.append(line)
        if buf:
            self._push(path, title, buf_title, buf)

    def _push(self, path: Path, doc_title: str, section: str, lines: List[str]) -> None:
        text = "\n".join(lines).strip()
        if not text:
            return
        for i in range(0, len(text), self.max_chars):
            piece = text[i:i + self.max_chars].strip()
            if not piece:
                continue
            self.chunks.append({
                "id": len(self.chunks),
                "doc": doc_title,
                "section": section,
                "source": str(path.relative_to(self.root)).replace("\\", "/"),
                "content": piece,
                "tokens": tokenize(piece),
            })

    def _build_idf(self) -> None:
        self._df = {}
        for c in self.chunks:
            for t in set(c["tokens"]):
                self._df[t] = self._df.get(t, 0) + 1
        n = max(len(self.chunks), 1)
        self._idf = {t: math.log(1 + n / df) for t, df in self._df.items()}

    # ------------------------------------------------------------------ 检索
    def search(self, query: str, top_k: int = 3) -> List[dict]:
        q_tokens = set(tokenize(query))
        if not q_tokens or not self.chunks:
            return []

        scored = []
        for c in self.chunks:
            c_tokens = set(c["tokens"])
            hit = q_tokens & c_tokens
            if not hit:
                continue
            # IDF 加权命中量，再按命中比例加权，避免长文通吃
            score = sum(self._idf.get(t, 0.0) for t in hit)
            score *= (1 + len(hit) / max(len(q_tokens), 1))
            scored.append((score, c))

        scored.sort(key=lambda x: x[0], reverse=True)
        out = []
        for score, c in scored[:top_k]:
            item = dict(c)
            item.pop("tokens", None)
            item["score"] = round(score, 3)
            out.append(item)
        return out
