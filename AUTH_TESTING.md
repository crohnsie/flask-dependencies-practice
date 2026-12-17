# Authentication verification

Manual verification performed on December 13, 2026.
Application code under test: commit 57a977b.

## Password hash storage

Development database: instance/env-check-3.db
Existing test account: user 13.

Commands run in the development Flask shell:

```python
from flask_dependencies_practice.extensions import db
from sqlalchemy import text

print(db.engine.url.render_as_string(hide_password=True))

row = db.session.execute(
    text("SELECT id, password_hash FROM users WHERE id = :id"),
    {"id": 13},
).mappings().one()

print(dict(row))
```

Observed result:
- The engine URL identified instance/env-check-3.db.
- User 13's password_hash contained a value beginning with
  scrypt:32768:8:1$, followed by a salt and derived hash.
- The inspected field contained a password hash, not plaintext.

The full stored hash is intentionally omitted from this repository document.
This observation covers the inspected field, not all possible storage or logs.

## Incorrect-password login

The email was confirmed from the database for user 13 before testing.

PowerShell request used:

```powershell
$email = "user-test-f50729ca7c3744aaacc6c47987d890b9@example.com"
$body = @{
    email = $email
    password = "DeliberatelyWrong-Password-For-Test-Only!"
} | ConvertTo-Json -Compress

$body | curl.exe -i -sS -X POST "http://127.0.0.1:5000/auth/login" -H "Content-Type: application/json" --data-binary "@-"
```

Observed response:

```http
HTTP/1.1 401 UNAUTHORIZED
Server: Werkzeug/3.1.9 Python/3.14.8
Date: Sun, 13 Dec 2026 20:10:55 GMT
Content-Type: application/json
Content-Length: 37
Connection: close

{
  "error": "Invalid credentials"
}
```

The endpoint rejected a deliberately incorrect password for an existing
user and did not issue an access token.

## Scope

These are recorded manual observations, not automated regression tests.
No authentication code or database values were changed during these checks.