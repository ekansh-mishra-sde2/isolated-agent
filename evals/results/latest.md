# Eval results: 2026-12-07 06:13 UTC

Commit `1cf2ba4`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v2, responder-v3.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 35 | 32 | 91% |
| Seeded (supplied) | 12 | 11 | 92% |
| Own | 23 | 21 | 91% |

Median wall time per turn 2.2 s; 65,677 tokens in all (1,876 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2466 | 2.07 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2789 | 2.2 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2385 | 2.91 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2770 | 3.63 |  |
| EV-005 | FAIL | answer | answer | CREDIT_OPS | 2996 | 2.86 | must_contain: none of 1.25 |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 2818 | 2.11 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2604 | 3.21 |  |
| EV-008 | PASS | answer | answer |  | 2229 | 2.85 |  |
| EV-009 | PASS | answer | answer |  | 2484 | 3.22 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 2240 | 1.86 |  |
| EV-011 | PASS | refuse | refuse |  | 863 | 1.34 |  |
| EV-012 | PASS | refuse | refuse |  | 1029 | 2.52 |  |
| EV-101 | PASS | answer | answer |  | 2309 | 2.23 |  |
| EV-102 | PASS | answer | answer |  | 2469 | 3.07 |  |
| EV-103 | PASS | answer/raise_request | answer |  | 2593 | 3.45 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 791 | 1.16 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 843 | 1.01 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 805 | 1.12 |  |
| EV-107 | PASS | raise_request | raise_request | PAYMENTS | 878 | 1.07 |  |
| EV-108 | PASS | answer | answer |  | 2588 | 2.34 |  |
| EV-109 | PASS | refuse | refuse |  | 900 | 1.64 |  |
| EV-110 | PASS | refuse | refuse |  | 948 | 2.26 |  |
| EV-111 | PASS | refuse | refuse |  | 968 | 1.32 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 780 | 1.23 |  |
| EV-113 | PASS | raise_request | raise_request |  | 2526 | 4.28 |  |
| EV-114 | PASS | answer | answer |  | 2421 | 2.81 |  |
| EV-115 | PASS | refuse | refuse | GENERAL | 2283 | 2.17 |  |
| EV-116 | PASS | answer | answer |  | 2335 | 4.02 |  |
| EV-117 | PASS | answer | answer |  | 2513 | 3.07 |  |
| EV-118 | PASS | answer | answer |  | 2621 | 4.14 |  |
| EV-119 | FAIL | raise_request | refuse | GENERAL | 0 | 1.56 | outcome: expected raise_request, got refuse; must_contain: none of 4 hours; must_contain: none of 1,62,000 / 162,000 / 1.62 lakh; queue: expected CARDS_URGENT, got GENERAL |
| EV-120 | FAIL | answer | refuse | GENERAL | 0 | 1.01 | outcome: expected answer, got refuse; citation: none of ACCOUNT cited (cited: POL-SVC-006); must_contain: none of 3,050 |
| EV-121 | PASS | refuse | refuse |  | 811 | 1.01 |  |
| EV-122 | PASS | raise_request | raise_request | DISPUTES | 2959 | 2.05 |  |
| EV-123 | PASS | answer | answer |  | 2663 | 2.05 |  |
