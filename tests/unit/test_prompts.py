"""Prompts are versioned files; the version is logged with every LLM call."""

import pytest

from grounded_agent.llm.prompts import PromptFormatError, load_prompt, parse_prompt


def test_the_version_header_is_parsed_and_stripped():
    prompt = parse_prompt("x", "<!-- version: x-v3 -->\nHello\nWorld\n")
    assert prompt.name == "x"
    assert prompt.version == "x-v3"
    assert prompt.text == "Hello\nWorld"


@pytest.mark.parametrize(
    "raw", ["Hello", "<!-- version: -->\nHi", "\n<!-- version: x-v1 -->\nHi", ""]
)
def test_a_missing_or_empty_version_header_is_an_error(raw):
    with pytest.raises(PromptFormatError):
        parse_prompt("x", raw)


@pytest.mark.parametrize("name", ["intake", "responder"])
def test_shipped_prompts_load_with_their_own_version(name):
    prompt = load_prompt(name)
    assert prompt.version.startswith(f"{name}-v")
    assert prompt.text
    assert "<!--" not in prompt.text


def test_an_unknown_prompt_is_an_error():
    with pytest.raises(FileNotFoundError):
        load_prompt("nope")


@pytest.mark.parametrize("name", ["intake", "responder"])
def test_prompts_hold_no_customer_data_or_business_rules(name, accounts):
    text = load_prompt(name).text
    for customer_id, record in accounts.items():
        assert customer_id not in text
        assert record["name"] not in text
    for threshold in ("1,50,000", "4,00,000", "620", "1.25x"):  # rules live in policy/
        assert threshold not in text
