# Devlog — PRB2: /auth/login (Cookie/Token)

Date: 2025-11-20
Author: Claude

## Scope

- Adds `POST /api/v1/auth/login` supporting Cookie and Token modes.
- Keeps existing Bearer flow intact; `/auth/me` prioritizes Bearer → Cookie.
- Fast follow for PRB3; minimal, production-safe defaults.

## Endpoints

- `POST /api/v1/auth/login`
  - Request: `{ "username": string, "password": string, "mode?": "cookie" | "token" }` (default: cookie)
  - Cookie mode → 200 body `{ message, role, email?, name? }` + `Set-Cookie: session=...; HttpOnly; SameSite=lax`
  - Token mode → 200 body `{ message, token, role, email?, name? }` (token = `settings.ADMIN_API_TOKEN`, dev only)
  - 401 → `{ code: 'INVALID_CREDENTIALS', message, detail: null }`

- `/api/v1/auth/me` (existing; unchanged)
  - Auth order: Bearer → Cookie; returns `{ role, email?, name? }`

- `/api/v1/auth/logout` (existing; unchanged)
  - Clears `session` cookie; 204

## Implementation Notes

- File: `app/api/v1/endpoints/auth.py`
  - Validates `username == settings.ADMIN_USERNAME` and `verify_password(password, settings.ADMIN_PASSWORD)`
  - Cookie: `sign_session({ role:'admin', email:'admin@example.com', name:'Admin' })` → `set_cookie()` with `HttpOnly`/`SameSite`
  - Token: returns `{ token: settings.ADMIN_API_TOKEN, ... }`

- File: `app/schemas/auth.py`
  - `LoginRequest { username, password, mode?: 'cookie'|'token'='cookie' }`
  - `LoginResponse { message?, role, email?, name?, token? }`

## Curl Verification

1) Cookie login (default)

```
curl -i -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}'
# Expect: 200 + Set-Cookie: session=<signed>; HttpOnly; SameSite=lax
```

2) Token mode login

```
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123","mode":"token"}' | jq .
# Expect: 200 + token field
```

3) Using Cookie with /auth/me

```
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' -c /tmp/cookies.txt
curl -s http://localhost:8000/api/v1/auth/me -b /tmp/cookies.txt | jq .
```

4) Wrong credentials

```
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"wrong"}' | jq .
# Expect: 401 { code: 'INVALID_CREDENTIALS', ... }
```

## Frontend Notes

- Bearer remains valid. Console can keep `Authorization: Bearer admin_token_default`.
- To try Cookie mode: call `/auth/login` then fetch with `credentials: 'include'`.
- CORS in backend enables `allow_credentials=True`.

## Security Notes (Production)

- Enforce HTTPS and set `SESSION_COOKIE_SECURE=True`.
- Replace plaintext password with bcrypt hash (future PR).
- Consider rate limit and login audit trail.

## Status

- Delivered and verified locally. Ready for PR review against acceptance criteria.

