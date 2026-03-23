from __future__ import annotations

"""
Fact extraction with PII masking (Phase 4 minimal).

Phase 4 goal is to integrate Vault for long-term memory retrieval.
This module provides a conservative masking pass to avoid storing obvious PII.
"""

import re
from dataclasses import dataclass
from typing import List


EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
PHONE_RE = re.compile(r"\b(\+?\d[\d\- ]{7,}\d)\b")
ID_RE = re.compile(r"\b\d{15,18}[0-9Xx]\b")  # very rough CN ID-like


def mask_pii(text: str) -> str:
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = PHONE_RE.sub("[PHONE]", text)
    text = ID_RE.sub("[ID]", text)
    return text


@dataclass
class ExtractedFact:
    tag: str
    value: str


def extract_facts(message: str) -> List[ExtractedFact]:
    """
    Minimal heuristic: extract simple 'my X is Y' style facts.
    Real extraction (LLM) will be added later.
    """
    msg = message.strip()
    facts: List[ExtractedFact] = []

    # English patterns
    m = re.search(r"\bmy\s+(name)\s+is\s+(.+)$", msg, re.IGNORECASE)
    if m:
        facts.append(ExtractedFact(tag="profile.name", value=mask_pii(m.group(2).strip())))

    m = re.search(r"\bmy\s+(email)\s+is\s+(.+)$", msg, re.IGNORECASE)
    if m:
        facts.append(ExtractedFact(tag="profile.email", value=mask_pii(m.group(2).strip())))

    # Chinese-ish patterns
    m = re.search(r"\b我(叫|的名字是)(.+)$", msg)
    if m:
        facts.append(ExtractedFact(tag="profile.name", value=mask_pii(m.group(2).strip())))

    return facts

