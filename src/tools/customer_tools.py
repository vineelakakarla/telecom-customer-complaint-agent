"""Customer, account, and service lookup tools."""
from src.tools.data_access import load_data


def get_customer_details(customer_id: str) -> dict | None:
    """Find one customer by ID; None means no match."""
    return next((x for x in load_data("customers.json") if x["customer_id"] == customer_id), None)


def get_account_details(account_id: str) -> dict | None:
    """Find one account by ID."""
    return next((x for x in load_data("accounts.json") if x["account_id"] == account_id), None)


def get_customer_services(customer_id: str) -> list[dict]:
    """Return services linked to the customer's account."""
    customer = get_customer_details(customer_id)
    if customer is None:
        return []
    return [x for x in load_data("services.json") if x["account_id"] == customer["account_id"]]
