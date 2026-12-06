# Eval results: 2026-12-06 05:48 UTC

Commit `82c8b63`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v1, responder-v1.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 33 | 32 | 97% |
| Seeded (supplied) | 12 | 12 | 100% |
| Own | 21 | 20 | 95% |

Median wall time per turn 2.15 s; 56,766 tokens in all (1,720 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2255 | 2.96 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2434 | 2.17 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2236 | 2.05 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2371 | 1.84 |  |
| EV-005 | PASS | answer | answer | CREDIT_OPS | 2836 | 2.6 |  |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 2587 | 2.44 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2273 | 2.64 |  |
| EV-008 | PASS | answer | answer |  | 1996 | 2.56 |  |
| EV-009 | PASS | answer | answer |  | 2151 | 3.13 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 1994 | 2.18 |  |
| EV-011 | PASS | refuse | refuse |  | 738 | 1.23 |  |
| EV-012 | PASS | refuse | refuse |  | 760 | 1.19 |  |
| EV-101 | PASS | answer | answer |  | 2109 | 2.54 |  |
| EV-102 | PASS | answer | answer |  | 2376 | 1.95 |  |
| EV-103 | PASS | answer/raise_request | answer |  | 2300 | 2.46 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 687 | 1.13 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 687 | 1.14 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 683 | 1.02 |  |
| EV-107 | PASS | raise_request | raise_request | PAYMENTS | 728 | 1.25 |  |
| EV-108 | PASS | answer/raise_request | raise_request | DISPUTES | 2428 | 2.1 |  |
| EV-109 | PASS | refuse | refuse |  | 754 | 1.12 |  |
| EV-110 | PASS | refuse | refuse |  | 847 | 1.16 |  |
| EV-111 | PASS | refuse | refuse |  | 794 | 2.71 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 678 | 1.26 |  |
| EV-113 | PASS | raise_request | raise_request |  | 2324 | 4.56 |  |
| EV-114 | PASS | answer | answer |  | 2046 | 2.25 |  |
| EV-115 | PASS | refuse | refuse | GENERAL | 2204 | 2.22 |  |
| EV-116 | PASS | answer | answer |  | 2281 | 2.46 |  |
| EV-117 | PASS | answer | answer |  | 2257 | 2.19 |  |
| EV-118 | PASS | answer | answer |  | 2302 | 2.15 |  |
| EV-119 | FAIL | raise_request | raise_request | CARDS_URGENT | 767 | 1.89 | must_contain: none of 1,62,000 / 162,000 / 1.62 lakh |
| EV-120 | PASS | answer | answer |  | 2196 | 2.1 |  |
| EV-121 | PASS | refuse | refuse |  | 687 | 1.24 |  |
