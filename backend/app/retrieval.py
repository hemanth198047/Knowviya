"""Pick the few passages an AI call needs; never send the whole document."""

import re

from rank_bm25 import BM25Plus
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Block, Highlight

_WORD = re.compile(r"\w+", re.UNICODE)


def squash(text: str) -> str:
    """Whitespace-free, lower-case form, so pdf.js and pdfplumber text can be compared."""
    return re.sub(r"\s+|-\s*", "", text).lower()


def tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if len(w) > 2]


def document_blocks(db: Session, document_id: int) -> list[Block]:
    return list(db.scalars(select(Block).where(Block.document_id == document_id).order_by(Block.idx)))


def locate(blocks: list[Block], quote: str, page: int) -> Block | None:
    needle = squash(quote)
    candidates = [b for b in blocks if b.page == page]
    for block in candidates:
        if needle in squash(block.text):
            return block
    # selection spans blocks: take the block holding its opening words
    head = needle[:40]
    return next((b for b in candidates if head in squash(b.text) or squash(b.text) in needle), None)


def relevant(blocks: list[Block], query: str, limit: int) -> list[Block]:
    query_tokens = tokens(query)
    if not blocks or not query_tokens:
        return []
    corpus = [tokens(b.text) or ["_"] for b in blocks]
    scores = BM25Plus(corpus).get_scores(query_tokens)
    wanted = set(query_tokens)
    ranked = sorted(range(len(blocks)), key=lambda i: scores[i], reverse=True)
    return [blocks[i] for i in ranked if wanted & set(corpus[i])][:limit]


def context_for(db: Session, highlight: Highlight, extra_query: str = "") -> list[Block]:
    """Selected block first, then neighbours, then related passages. Order defines S1, S2, ..."""
    blocks = document_blocks(db, highlight.document_id)
    home = locate(blocks, highlight.quote, highlight.page) if highlight.block_idx is None else None
    anchor = highlight.block_idx if highlight.block_idx is not None else (home.idx if home else None)
    chosen: list[Block] = []
    if anchor is not None:
        by_idx = {b.idx: b for b in blocks}
        chosen = [by_idx[i] for i in (anchor, anchor - 1, anchor + 1) if i in by_idx]
    else:
        chosen = [b for b in blocks if b.page == highlight.page][:3]
    for block in relevant(blocks, f"{highlight.quote} {extra_query}", 8):
        if len(chosen) >= 7:
            break
        if block not in chosen:
            chosen.append(block)
    return chosen
