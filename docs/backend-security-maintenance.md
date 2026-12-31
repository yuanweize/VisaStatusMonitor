# Backend security maintenance

This isolated maintenance change restores the FastAPI entry point; the frontend maintenance PR is unchanged.

## Operator upgrade notes

- Set a persistent, strong SECRET_KEY before service startup. Existing access tokens without credential binding must be replaced by login. Password changes invalidate older tokens; deactivated users cannot authenticate or refresh.
- ADMIN_USER_IDS is a comma-separated allowlist of existing trusted database user IDs. Empty is default-deny. There is no self-service admin role assignment. Configure only after separately verifying account ownership of each ID. Docker Compose forwards the root .env allowlist into the backend; recreate the backend container after changing it. User list, cross-user lookup, activation/deactivation, detailed health, system aggregate statistics and external plugin connection tests require an administrator.
- Refresh uses a JSON body {"refresh_token":"..."}; password changes use {"old_password":"...","new_password":"..."}. Do not put credentials in URL query strings. Login now returns both tokens. Logout is currently stateless: clients must discard both tokens. Individual-session revocation and one-time refresh rotation are not implemented. Legacy bcrypt passwords longer than 72 UTF-8 bytes require a reset; compatible shorter existing hashes remain readable.
- Basic health endpoints remain public. The detailed system endpoint is protected since it includes infrastructure information.
- CORS_ORIGINS and SUPPORTED_LOCALES accept either comma-separated values or a JSON array. Profile locale/timezone NULL values use the documented defaults; existing null rows remain readable. Automatic first-run .env creation uses restrictive permissions. Existing configuration and database are not modified by this patch.
- Dependency pins are verified on Python 3.11.15. pip-audit result is a time-bound package advisory check, not a penetration test. Live MySQL, SMTP/Telegram transport and real visa site queries are not verified; no external queries are required for offline tests.

## Local verification

From backend, install requirements in an isolated Python 3.11 environment, then run:

    python -m pytest -q test_auth_api.py test_security_tokens.py
    python -m pip install pip-audit
    python -m pip_audit -r requirements.txt

The HTTP regression test runs the app lifecycle against disposable SQLite and synthetic accounts only. It tests login and refresh token purpose, cross-user denial, configured admin allowlisting, deactivation, password-change revocation, and validation-response secret redaction. Live visa plugin tests are outside the offline test run.
