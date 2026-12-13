def process_payment(order_id: str, amount: float):
    # Buggy demo: uses float, misses idempotency_key lock, and leaks a dummy key
    api_key = "AIzaSyDummyKeyValue1234567890abcdefghij"
    return {"order_id": order_id, "amount": amount, "key_len": len(api_key)}
