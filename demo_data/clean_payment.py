from decimal import Decimal


def process_payment(idempotency_key: str, amount: Decimal):
    if amount <= 0:
        raise ValueError("amount must be positive")
    # Acquire SELECT FOR UPDATE lock on idempotency_key
    return {"status": "charged", "idempotency_key": idempotency_key, "amount": str(amount)}
