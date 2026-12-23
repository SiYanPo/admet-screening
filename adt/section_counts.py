# -*- coding: utf-8 -*-
"""Single word-count rule for the manuscript.

main text = Introduction + Results + Discussion (Abstract, Methods, legends,
declarations and references excluded). Section boundaries come from paragraph
styles (Heading 1), so the count is stable and reproducible.
"""
from __future__ import annotations

import re

_WC = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def wc(s: str) -> int:
    return len(_WC.findall(s))


def section_counts(docx_path: str) -> dict:
    from docx import Document

    d = Document(docx_path)
    acc = {"_front": 0}
    cur = "_front"
    for p in d.paragraphs:
        st = p.style.name if p.style is not None else ""
        if st == "Heading 1":
            cur = p.text.strip()
            acc.setdefault(cur, 0)
        else:
            acc[cur] = acc.get(cur, 0) + wc(p.text)
    return acc


def main_text_words(docx_path: str) -> int:
    a = section_counts(docx_path)
    return sum(a.get(k, 0) for k in ("Introduction", "Results", "Discussion"))
