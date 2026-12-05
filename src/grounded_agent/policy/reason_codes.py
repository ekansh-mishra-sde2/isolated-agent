"""Approved adverse-action reason codes, verbatim from POL-GOV-009 (checked by a drift test).

A decline or reduced offer may only be explained with one of these. Where no code fits the
real reason, the agent does not invent one: a human gives the reason instead.
"""

REASON_CODE_SOURCE = "POL-GOV-009#1"

REASON_CODES: dict[str, str] = {
    "AA01": "recent missed payments",
    "AA02": "existing obligations relative to income",
    "AA03": "limited credit history with us",
    "AA04": "an open dispute on the account",
    "AA05": "a recent change to your limit",
    "AA06": "information we hold needs to be refreshed",
}
