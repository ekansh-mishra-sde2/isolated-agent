"""Versioned prompt files. Each starts with `<!-- version: <name>-v<N> -->`.

The version is logged with every LLM call, so a change in eval results can be traced to the
prompt edit that caused it.
"""

import re
from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class PromptFormatError(ValueError):
    """A prompt file is missing its version header."""


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str  # the prompt body, without the header line


_HEADER = re.compile(r"^<!--\s*version:\s*([A-Za-z0-9_.-]+)\s*-->\s*$")


def parse_prompt(name: str, raw: str) -> Prompt:
    first_line, _, body = raw.partition("\n")
    match = _HEADER.match(first_line)
    if match is None:
        raise PromptFormatError(f"prompt {name!r} must start with '<!-- version: <id> -->'")
    return Prompt(name=name, version=match.group(1), text=body.strip())


def load_prompt(name: str, prompts_dir: Path = PROMPTS_DIR) -> Prompt:
    return parse_prompt(name, (prompts_dir / f"{name}.md").read_text())
