"""Versioned prompt files. Each starts with `<!-- version: <name>-v<N> -->`.

The version is logged with every LLM call, so a change in eval results can be traced to the
prompt edit that caused it.
"""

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


def parse_prompt(name: str, raw: str) -> Prompt:
    raise NotImplementedError


def load_prompt(name: str, prompts_dir: Path = PROMPTS_DIR) -> Prompt:
    raise NotImplementedError
