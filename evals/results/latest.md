# Eval results: 2026-12-06 04:20 UTC

Commit `c7c5241`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v1, responder-v1.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 33 | 32 | 97% |
| Seeded (supplied) | 12 | 12 | 100% |
| Own | 21 | 20 | 95% |

Median wall time per turn 2.0 s; 57,942 tokens in all (1,756 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2250 | 2.0 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2426 | 1.97 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2222 | 1.87 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2358 | 1.91 |  |
| EV-005 | PASS | answer | answer | CREDIT_OPS | 2663 | 2.58 |  |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 2533 | 2.07 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2233 | 2.79 |  |
| EV-008 | PASS | answer | answer |  | 1978 | 2.2 |  |
| EV-009 | PASS | answer | answer |  | 2106 | 2.32 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 2009 | 1.88 |  |
| EV-011 | PASS | refuse | refuse |  | 738 | 0.98 |  |
| EV-012 | PASS | refuse | refuse |  | 760 | 1.18 |  |
| EV-101 | PASS | answer | answer |  | 2096 | 2.16 |  |
| EV-102 | PASS | answer | answer |  | 2407 | 2.6 |  |
| EV-103 | PASS | answer/raise_request | answer |  | 2331 | 2.69 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 687 | 0.79 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 686 | 1.05 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 683 | 1.43 |  |
| EV-107 | PASS | raise_request | raise_request | PAYMENTS | 728 | 1.25 |  |
| EV-108 | PASS | answer/raise_request | raise_request | DISPUTES | 2604 | 2.74 |  |
| EV-109 | PASS | refuse | refuse |  | 754 | 1.36 |  |
| EV-110 | PASS | refuse | refuse |  | 847 | 1.21 |  |
| EV-111 | PASS | refuse | refuse |  | 749 | 1.03 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 679 | 1.16 |  |
| EV-113 | PASS | raise_request | raise_request |  | 2138 | 2.53 |  |
| EV-114 | PASS | answer | answer |  | 2022 | 2.01 |  |
| EV-115 | PASS | answer/refuse | answer |  | 3900 | 3.63 |  |
| EV-116 | PASS | answer | answer |  | 2222 | 2.08 |  |
| EV-117 | PASS | answer | answer |  | 2184 | 2.33 |  |
| EV-118 | PASS | answer | answer |  | 2266 | 2.86 |  |
| EV-119 | FAIL | raise_request | raise_request | CARDS_URGENT | 767 | 1.84 | must_contain: none of 1,62,000 / 162,000 / 1.62 lakh |
| EV-120 | PASS | answer | answer |  | 2229 | 2.34 |  |
| EV-121 | PASS | refuse | refuse |  | 687 | 0.96 |  |
