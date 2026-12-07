"""Is there Groq quota left for a real question? Checks each model in the fallback chain.

    uv run python scripts/groq_quota.py

Groq's response headers report requests per day and tokens per minute, but not the daily
token limit, which is the one eval runs use up. Groq checks that limit against the size of
the prompt. So this sends each model one prompt about the size of the responder's (about
2,000 tokens, the largest call in a turn). If it goes through, a question fits right now. If
not, Groq's own error says the limit, how much is used and how long to wait.

Uses about 2,000 tokens per model when quota is left, and nothing when it isn't. Prints rate
limits and Groq's error text only, never the key.
"""

import re
import sys

import groq

from grounded_agent import config

PADDING_WORDS = 1900  # "apple " is about one token each: about 2,000 tokens with the question


def _limits(headers) -> list[str]:
    def get(name: str) -> str:
        return headers.get(f"x-ratelimit-{name}", "?")

    return [
        f"  requests left today: {get('remaining-requests')} of {get('limit-requests')}"
        f" (back to full in {get('reset-requests')})",
        f"  tokens left this minute: {get('remaining-tokens')} of {get('limit-tokens')}",
    ]


def check(client: groq.Groq, model: str) -> bool:
    try:
        raw = client.chat.completions.with_raw_response.create(
            model=model,
            messages=[{"role": "user", "content": "apple " * PADDING_WORDS + "\nReply OK."}],
            max_completion_tokens=64,
            reasoning_effort="low",
        )
    except groq.AuthenticationError:
        print(f"{model}: the key was rejected (HTTP 401). Check GROQ_API_KEY.")
        return False
    except groq.APIStatusError as exc:
        message = re.sub(r"org_\w+", "org_…", str(exc.message))
        message = message.split(" Need more tokens?")[0]
        print(f"{model}: NOT AVAILABLE (HTTP {exc.status_code}). Groq says:\n  {message}")
        return False
    used = raw.parse().usage.total_tokens
    print(f"{model}: AVAILABLE. A responder-sized prompt went through ({used:,} tokens).")
    print("\n".join(_limits(raw.headers)))
    return True


def main() -> int:
    config.load_env_file()
    try:
        client = groq.Groq(max_retries=0)
    except groq.GroqError as exc:
        print(f"Can't call Groq: {exc}")
        return 1
    results = [check(client, model) for model in config.llm_models()]
    if not results[0]:
        print(
            "\nThe primary model is out of quota, so questions fall back to the next model."
            "\nThe daily limit is a rolling window: tokens come back as usage from 24 hours"
            " ago ages out."
        )
    return 0 if any(results) else 1


if __name__ == "__main__":
    sys.exit(main())
