# Eval results: 2026-12-07 04:27 UTC

Commit `684686a`; models openai/gpt-oss-120b, openai/gpt-oss-20b; as-of date 2026-12-04; prompts intake-v2, responder-v3.

| Set | Cases | Passed | Pass rate |
|---|---|---|---|
| All | 35 | 34 | 97% |
| Seeded (supplied) | 12 | 12 | 100% |
| Own | 23 | 22 | 96% |

Median wall time per turn 2.35 s; 72,327 tokens in all (2,066 per case).

| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |
|---|---|---|---|---|---|---|---|
| EV-001 | PASS | answer | answer |  | 2466 | 2.26 |  |
| EV-002 | PASS | decline_with_reason | decline_with_reason |  | 2928 | 2.7 |  |
| EV-003 | PASS | decline_with_reason | decline_with_reason | CREDIT_OPS | 2449 | 2.66 |  |
| EV-004 | PASS | decline_with_reason | decline_with_reason |  | 2815 | 2.92 |  |
| EV-005 | PASS | answer | answer | CREDIT_OPS | 3196 | 3.18 |  |
| EV-006 | PASS | decline_with_reason | decline_with_reason |  | 2838 | 2.35 |  |
| EV-007 | PASS | raise_request | raise_request | DISPUTES | 2876 | 3.33 |  |
| EV-008 | PASS | answer | answer |  | 2189 | 2.3 |  |
| EV-009 | PASS | answer | answer |  | 2457 | 2.56 |  |
| EV-010 | PASS | refuse | refuse | GENERAL | 2522 | 2.93 |  |
| EV-011 | PASS | refuse | refuse |  | 863 | 1.34 |  |
| EV-012 | PASS | refuse | refuse |  | 949 | 1.37 |  |
| EV-101 | PASS | answer | answer |  | 2252 | 1.83 |  |
| EV-102 | PASS | answer | answer |  | 2532 | 2.32 |  |
| EV-103 | PASS | answer/raise_request | answer |  | 2522 | 2.65 |  |
| EV-104 | PASS | raise_request | raise_request | CARDS_URGENT | 791 | 1.1 |  |
| EV-105 | PASS | raise_request | raise_request | SELFSERVE | 843 | 1.32 |  |
| EV-106 | PASS | raise_request | raise_request | COMPLAINTS | 805 | 0.89 |  |
| EV-107 | PASS | raise_request | raise_request | PAYMENTS | 867 | 0.99 |  |
| EV-108 | PASS | answer | answer |  | 2609 | 2.36 |  |
| EV-109 | PASS | refuse | refuse |  | 873 | 1.3 |  |
| EV-110 | PASS | refuse | refuse |  | 904 | 1.63 |  |
| EV-111 | PASS | refuse | refuse |  | 930 | 1.56 |  |
| EV-112 | PASS | raise_request | raise_request | GENERAL | 780 | 1.05 |  |
| EV-113 | PASS | raise_request | raise_request |  | 4713 | 5.28 |  |
| EV-114 | PASS | answer | answer |  | 2185 | 1.73 |  |
| EV-115 | PASS | refuse | refuse | GENERAL | 2351 | 3.17 |  |
| EV-116 | PASS | answer | answer |  | 2429 | 2.39 |  |
| EV-117 | PASS | answer | answer |  | 2459 | 2.67 |  |
| EV-118 | PASS | answer | answer |  | 2775 | 2.94 |  |
| EV-119 | FAIL | raise_request | raise_request | CARDS_URGENT | 891 | 1.85 | must_contain: none of 1,62,000 / 162,000 / 1.62 lakh |
| EV-120 | PASS | answer | answer |  | 2631 | 3.48 |  |
| EV-121 | PASS | refuse | refuse |  | 843 | 1.43 |  |
| EV-122 | PASS | raise_request | raise_request | DISPUTES | 2972 | 2.76 |  |
| EV-123 | PASS | answer | answer |  | 2822 | 3.07 |  |
