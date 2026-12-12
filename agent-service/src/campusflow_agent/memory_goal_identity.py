"""Evidence-preserving goal identity, without model calls or topic dictionaries.

Canonicalization is deliberately weaker than paraphrasing.  It only removes
explicit assertion wrappers and an exact repeated instruction for arranging
study.  Related goals are a review hint, never authorization to merge them.
"""

from __future__ import annotations

import re
from typing import Literal

_EDGES = " \t\r\n。，,；;！!"
_ASSERTION = re.compile(
    r"^(?:我的?(?:长期|学习)?目标(?:是|为)|(?:长期|学习)?目标(?:是|为)|"
    r"我(?:已经)?(?:确定|决定|确认)(?:了)?(?:要)?)"
)
_REPEATED_STUDY = re.compile(
    r"^(?P<core>.+?)[，,；;](?:以后|今后|后续)(?:就|都)?"
    r"(?:按照|按|围绕)(?P<repeat>.+?)(?:来)?安排学习$"
)


def canonical_goal_value(value: str, evidence: str) -> str:
    """Return a continuous source span; reject unsupported values *before* edits.

    Callers still enforce stability, safe sources, and expiry independently.
    ``ValueError`` is intentional: normalization must never make an invented
    candidate appear supported by the original user evidence.
    """
    if not isinstance(value, str) or not isinstance(evidence, str):
        raise ValueError("goal value requires verbatim evidence")
    supported = value.strip()
    if not supported or supported not in evidence:
        raise ValueError("goal value requires verbatim evidence")
    result = supported.strip(_EDGES)
    unwrapped = _ASSERTION.sub("", result, count=1).strip(_EDGES)
    if unwrapped:
        result = unwrapped
    repeated = _REPEATED_STUDY.fullmatch(result)
    if repeated:
        core = repeated["core"].strip(_EDGES)
        repeat = repeated["repeat"]
        # "备考" is an arrangement verb here, not a goal topic whitelist.
        repeats = (repeat, repeat[:-2] if repeat.endswith("备考") else repeat)
        if any(part and (part == core or core.endswith(part)) for part in repeats):
            result = core
    # Every successful result remains one uninterrupted part of the evidence.
    return result or supported


def goal_relation(left: str, right: str) -> Literal["same", "possible", "different"]:
    """Prove identity only through the narrow, lossless canonicalization above."""
    if (not isinstance(left, str) or not isinstance(right, str)
            or not left.strip() or not right.strip()):
        return "different"
    left = canonical_goal_value(left, left)
    right = canonical_goal_value(right, right)
    if left == right:
        return "same"
    # Containment and shared phrases only request review.  In particular, a
    # year, school, deadline, or additional goal can never disappear into same.
    if left in right or right in left:
        return "possible"
    # Overlapping pairs catch related text independently of word segmentation.
    left_parts = {left[i:i + 2] for i in range(len(left) - 1)
                  if re.fullmatch(r"[\u3400-\u9fff]{2}", left[i:i + 2])}
    if any(part in right for part in left_parts):
        return "possible"
    words = set(re.findall(r"[a-zA-Z]{3,}", left.casefold()))
    if words.intersection(re.findall(r"[a-zA-Z]{3,}", right.casefold())):
        return "possible"
    return "different"
