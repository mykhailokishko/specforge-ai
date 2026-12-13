# JWT Auth Middleware Specification

## 1. Token Validation
All protected routes MUST validate JWT `exp` (expiration) and `aud` (audience) claims.
Never set `verify_exp=False`.

## 2. Authorization & Ownership (IDOR)
Every resource fetch or mutation MUST verify `resource.owner_id == current_user.id`.
