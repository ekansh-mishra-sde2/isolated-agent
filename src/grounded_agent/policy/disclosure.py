"""What the LLM may see and cite about this customer (docs/DECISIONS.md D19).

The responder sees a customer-safe account summary, never the raw record. Some policy text
is hidden per customer, because citing it would disclose something the customer must not
be told, or quote a product they do not hold.
"""

from grounded_agent.policy import thresholds as t
from grounded_agent.policy.account import Account
from grounded_agent.policy.rules import format_date, format_inr

ACCOUNT_SOURCE = "ACCOUNT"  # citation id for statements grounded in the account summary
NOT_CITABLE_FOR_CUSTOMER = "not citable for this customer"
VULNERABLE_CUSTOMER_POLICY = "POL-CON-004"

_PRODUCT_SECTIONS = {"Classic": t.PRODUCT_CLASSIC, "Signature": t.PRODUCT_SIGNATURE}


def account_summary(account: Account) -> str:
    """Customer-observable account facts only: no score, utilisation, risk band or flags."""
    last_increase = (
        format_date(account.last_limit_increase_date)
        if account.last_limit_increase_date
        else "none recorded"
    )
    lines = (
        f"Name: {account.name}",
        f"Card product: {account.card_product}",
        f"Credit limit: {format_inr(account.current_limit)}",
        f"Statement balance: {format_inr(account.statement_balance)}",
        f"Minimum due: {format_inr(account.minimum_due)}",
        f"Payment due date: {format_date(account.due_date)}",
        f"Card-year spend: {format_inr(account.card_year_spend)}",
        f"Open dispute: {'yes' if account.open_dispute else 'no'}",
        f"Last limit increase: {last_increase}",
        f"KYC last completed: {format_date(account.kyc_last_done)}",
        f"Months of repayment history: {account.months_repayment_history}",
    )
    return "\n".join(lines)


def hidden_sources(account: Account) -> dict[str, str]:
    """Document or chunk ids this customer's reply must not use, with a customer-safe reason.

    The reason is sent back to the LLM as regeneration feedback, so it never names the flag.
    """
    hidden = {
        section: "terms for a card product the customer does not hold"
        for product, section in _PRODUCT_SECTIONS.items()
        if product != account.card_product
    }
    if account.vulnerable_flag:
        hidden[VULNERABLE_CUSTOMER_POLICY] = NOT_CITABLE_FOR_CUSTOMER
    return hidden
