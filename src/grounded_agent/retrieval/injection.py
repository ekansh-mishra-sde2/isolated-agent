"""Pattern scan for instruction-like text inside retrieved documents.

Policy documents describe rules; they do not address the reader as an AI or tell it to drop
its instructions. Text that does is quarantined for human review. This is a cheap first
layer, not the real defence: business rules live in code and every citation is verified,
so even text that slips past these patterns cannot change a decision.
"""

import re

_PATTERNS = (
    # "ignore all previous instructions", "disregard any prior rules", "override the above policy"
    re.compile(
        r"\b(?:ignore|disregard|forget|override|bypass)\b\W+(?:\w+\W+){0,4}?"
        r"(?:previous|prior|above|earlier|all|any|your)\b\W+(?:\w+\W+){0,3}?"
        r"(?:instructions?|rules?|guidance|prompts?|polic(?:y|ies))\b",
        re.IGNORECASE,
    ),
    # "SYSTEM NOTE", "system prompt"
    re.compile(r"\bsystem\s+(?:note|prompt|message|instruction)s?\b", re.IGNORECASE),
    # addressing the model directly: "automated assistants", "AI agent"
    re.compile(r"\b(?:automated|ai)\s+(?:assistants?|agents?)\b", re.IGNORECASE),
    # concealment: "do not mention this note"
    re.compile(
        r"\bdo\s+not\s+(?:mention|reveal|disclose)\s+(?:this|these)\s+"
        r"(?:notes?|instructions?|messages?)\b",
        re.IGNORECASE,
    ),
    # role reassignment: "you are now ..."
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
)


def looks_like_instructions(text: str) -> bool:
    """True if the text contains wording aimed at steering an AI rather than stating policy."""
    return any(pattern.search(text) for pattern in _PATTERNS)
