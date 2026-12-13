def process_payment(order_id: str, amount: float):
    # Buggy demo: uses float, misses idempotency_key lock, and uses raw f-string SQL
    row = db.execute(f"SELECT * FROM payments WHERE order_id = '{order_id}'").first()
    return {"order_id": order_id, "amount": amount, "row": row}
