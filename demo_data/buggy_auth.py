def get_invoice(invoice_id: str, token: str):
    claims = jwt.decode(token, "secret", options={"verify_exp": False})
    return db.query(Invoice).filter(Invoice.id == invoice_id).first()
