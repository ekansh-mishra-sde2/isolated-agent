"""What the LLM may see and cite about this customer (docs/DECISIONS.md D19).

The responder sees a customer-safe account summary, never the raw record. Some policy text
is hidden per customer, because citing it would disclose something the customer must not
be told, or quote a product they do not hold.
"""

from grounded_agent.policy.account import Account

ACCOUNT_SOURCE = "ACCOUNT"  # citation id for statements grounded in the account summary
NOT_CITABLE_FOR_CUSTOMER = "not citable for this customer"
VULNERABLE_CUSTOMER_POLICY = "POL-CON-004"


def account_summary(account: Account) -> str:
    """Customer-observable account facts only: no score, utilisation, risk band or flags."""
    raise NotImplementedError


def hidden_sources(account: Account) -> dict[str, str]:
    """Document or chunk ids this customer's reply must not use, with a customer-safe reason."""
    raise NotImplementedError
