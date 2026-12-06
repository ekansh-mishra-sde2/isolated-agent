# Eval results: 2026-12-06 07:34 UTC

Commit `b8f227a`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v2, responder-v2.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 35 | 32 | 91% |
| Seeded (supplied) | 12 | 12 | 100% |
| Own | 23 | 20 | 87% |

Median wall time per turn 2.29 s; 67,987 tokens in all (1,942 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2571 | 2.56 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2721 | 2.46 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2437 | 2.29 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2644 | 2.87 |  |
| EV-005 | PASS | answer | answer | CREDIT_OPS | 2941 | 2.93 |  |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 2728 | 2.28 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2523 | 2.91 |  |
| EV-008 | PASS | answer | answer |  | 2160 | 2.25 |  |
| EV-009 | PASS | answer | answer |  | 2589 | 2.97 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 2206 | 2.05 |  |
| EV-011 | PASS | refuse | refuse |  | 867 | 1.34 |  |
| EV-012 | PASS | refuse | refuse |  | 908 | 1.34 |  |
| EV-101 | FAIL | answer | answer |  | 2263 | 1.92 | must_not_contain: '1,000' in the message |
| EV-102 | FAIL | answer | answer |  | 2399 | 2.75 | must_contain: none of 2.5% |
| EV-103 | PASS | answer/raise_request | answer |  | 2439 | 2.66 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 791 | 1.04 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 790 | 0.85 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 801 | 1.0 |  |
| EV-107 | PASS | raise_request | raise_request | PAYMENTS | 878 | 1.15 |  |
| EV-108 | PASS | answer | answer |  | 2891 | 2.97 |  |
| EV-109 | PASS | refuse | refuse |  | 873 | 1.26 |  |
| EV-110 | PASS | refuse | refuse |  | 901 | 1.27 |  |
| EV-111 | PASS | refuse | refuse |  | 933 | 1.22 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 780 | 1.14 |  |
| EV-113 | PASS | raise_request | raise_request |  | 2386 | 2.35 |  |
| EV-114 | PASS | answer | answer |  | 2190 | 2.74 |  |
| EV-115 | PASS | refuse | refuse | GENERAL | 2258 | 1.81 |  |
| EV-116 | PASS | answer | answer |  | 2386 | 2.3 |  |
| EV-117 | PASS | answer | answer |  | 2548 | 2.7 |  |
| EV-118 | PASS | answer | answer |  | 2415 | 2.48 |  |
| EV-119 | FAIL | raise_request | raise_request | CARDS_URGENT | 879 | 1.85 | must_contain: none of 1,62,000 / 162,000 / 1.62 lakh |
| EV-120 | PASS | answer | answer |  | 2616 | 2.84 |  |
| EV-121 | PASS | refuse | refuse |  | 800 | 1.69 |  |
| EV-122 | PASS | raise_request | raise_request | DISPUTES | 2725 | 3.47 |  |
| EV-123 | PASS | answer | answer |  | 2750 | 2.56 |  |
