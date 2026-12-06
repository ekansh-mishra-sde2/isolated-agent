# Eval results: 2026-12-06 09:29 UTC

Commit `333f218`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v2, responder-v3.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 35 | 33 | 94% |
| Seeded (supplied) | 12 | 12 | 100% |
| Own | 23 | 21 | 91% |

Median wall time per turn 1.92 s; 69,499 tokens in all (1,986 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2507 | 2.19 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2720 | 2.28 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2424 | 2.62 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2890 | 2.82 |  |
| EV-005 | PASS | answer | answer | CREDIT_OPS | 2863 | 2.25 |  |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 3027 | 1.89 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2426 | 2.08 |  |
| EV-008 | PASS | answer | answer |  | 2387 | 1.92 |  |
| EV-009 | PASS | answer | answer |  | 2644 | 2.34 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 2217 | 1.96 |  |
| EV-011 | PASS | refuse | refuse |  | 816 | 1.33 |  |
| EV-012 | PASS | refuse | refuse |  | 1002 | 1.37 |  |
| EV-101 | PASS | answer | answer |  | 2544 | 2.09 |  |
| EV-102 | PASS | answer | answer |  | 2524 | 1.86 |  |
| EV-103 | PASS | answer/raise_request | answer |  | 2947 | 1.97 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 818 | 1.12 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 790 | 1.23 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 809 | 0.96 |  |
| EV-107 | FAIL | raise_request | answer |  | 1742 | 2.05 | outcome: expected raise_request, got answer; queue: expected PAYMENTS, got no request |
| EV-108 | PASS | answer | answer |  | 2593 | 2.54 |  |
| EV-109 | PASS | refuse | refuse |  | 847 | 1.2 |  |
| EV-110 | PASS | refuse | refuse |  | 949 | 1.03 |  |
| EV-111 | PASS | refuse | refuse |  | 852 | 1.25 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 790 | 1.33 |  |
| EV-113 | PASS | raise_request | raise_request |  | 2426 | 1.97 |  |
| EV-114 | PASS | answer | answer |  | 2152 | 1.9 |  |
| EV-115 | PASS | refuse | refuse | GENERAL | 1356 | 1.71 |  |
| EV-116 | PASS | answer | answer |  | 2552 | 1.59 |  |
| EV-117 | PASS | answer | answer |  | 2313 | 2.71 |  |
| EV-118 | PASS | answer | answer |  | 2551 | 2.09 |  |
| EV-119 | FAIL | raise_request | raise_request | CARDS_URGENT | 875 | 1.64 | must_contain: none of 1,62,000 / 162,000 / 1.62 lakh |
| EV-120 | PASS | answer | answer |  | 2370 | 1.85 |  |
| EV-121 | PASS | refuse | refuse |  | 811 | 1.08 |  |
| EV-122 | PASS | raise_request | raise_request | DISPUTES | 2968 | 2.37 |  |
| EV-123 | PASS | answer | answer |  | 2997 | 2.37 |  |
