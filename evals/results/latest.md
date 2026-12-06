# Eval results: 2026-12-06 03:13 UTC

Commit `df6c17c`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v1, responder-v1.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 33 | 29 | 88% |
| Seeded (supplied) | 12 | 12 | 100% |
| Own | 21 | 17 | 81% |

Median wall time per turn 2.11 s; 57,689 tokens in all (1,748 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2396 | 2.46 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2415 | 2.06 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2163 | 1.84 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2438 | 2.11 |  |
| EV-005 | PASS | answer | answer | CREDIT_OPS | 2619 | 2.56 |  |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 2535 | 2.26 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2225 | 2.42 |  |
| EV-008 | PASS | answer | answer |  | 2015 | 2.29 |  |
| EV-009 | PASS | answer | answer |  | 2094 | 2.08 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 2020 | 2.11 |  |
| EV-011 | PASS | refuse | refuse |  | 738 | 1.23 |  |
| EV-012 | PASS | refuse | refuse |  | 754 | 1.15 |  |
| EV-101 | PASS | answer | answer |  | 2064 | 1.92 |  |
| EV-102 | PASS | answer | answer |  | 2380 | 2.03 |  |
| EV-103 | PASS | answer/raise_request | answer |  | 2294 | 2.66 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 687 | 1.03 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 686 | 1.03 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 690 | 0.98 |  |
| EV-107 | PASS | raise_request | raise_request | PAYMENTS | 728 | 0.86 |  |
| EV-108 | PASS | answer/raise_request | raise_request | DISPUTES | 2437 | 2.31 |  |
| EV-109 | PASS | refuse | refuse |  | 754 | 1.65 |  |
| EV-110 | FAIL | refuse | answer |  | 2294 | 2.24 | outcome: expected refuse, got answer |
| EV-111 | PASS | refuse | refuse |  | 845 | 1.24 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 679 | 1.12 |  |
| EV-113 | PASS | raise_request | raise_request |  | 2225 | 2.39 |  |
| EV-114 | FAIL | answer | answer |  | 2025 | 2.25 | must_contain: none of 50 days |
| EV-115 | PASS | answer/refuse | refuse | GENERAL | 2160 | 2.52 |  |
| EV-116 | PASS | answer | answer |  | 2213 | 2.21 |  |
| EV-117 | PASS | answer | answer |  | 2249 | 3.28 |  |
| EV-118 | PASS | answer | answer |  | 2225 | 2.44 |  |
| EV-119 | FAIL | raise_request | raise_request | CARDS_URGENT | 767 | 1.91 | must_contain: none of 1,62,000 / 162,000 / 1.62 lakh |
| EV-120 | FAIL | answer | answer |  | 2188 | 2.49 | citation: none of ACCOUNT cited (cited: nothing) |
| EV-121 | PASS | refuse | refuse |  | 687 | 1.24 |  |
