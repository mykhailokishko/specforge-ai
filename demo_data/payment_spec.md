# Payment Idempotency API Specification

## 1. Idempotency & Concurrency Control
Every POST /api/v1/payments request MUST require an `idempotency_key` header or field.
Before charging a card, the handler MUST acquire a row-level lock (`SELECT FOR UPDATE`) or enforce a
database unique constraint on `idempotency_key` so concurrent duplicate requests never double-charge.

## 2. Monetary Precision & Validation
All monetary amounts MUST use `Decimal` or integer minor units (`cents`). Never use `float` for money.
Amounts MUST be strictly positive (`amount > 0`).

## 3. SQL Safety & Pagination
All database SELECT/INSERT queries MUST use parameterized SQL. Never interpolate user input via f-strings.
List and SELECT endpoints MUST enforce a `LIMIT` clause (max 100 rows).

## 4. Security & Secrets
Hardcoded API keys or credentials are strictly forbidden.
Webhook URLs MUST validate against an SSRF allowlist and block private/loopback IPs.
