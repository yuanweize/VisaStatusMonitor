"""Password authentication and purpose-separated token issuance."""

import hmac
from datetime import timedelta
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (create_access_token, create_refresh_token,
    verify_refresh_token, verify_password, get_password_hash, credential_version)
from app.models.user import User
from app.schemas.user import UserLogin, TokenResponse


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _denied():
        return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                             detail="Invalid credentials")

    def _tokens(self, user: User) -> TokenResponse:
        version = credential_version(user.password_hash)
        return TokenResponse(
            access_token=create_access_token({"sub": str(user.id), "cv": version}),
            refresh_token=create_refresh_token(user.id, version),
            expires_in=settings.JWT_EXPIRE_MINUTES * 60,
            user=user,
        )

    def login(self, login_data: UserLogin) -> TokenResponse:
        user = self.db.query(User).filter(User.username == login_data.username).first()
        if not user or not user.is_active or not verify_password(login_data.password, user.password_hash):
            raise self._denied()
        return self._tokens(user)

    def refresh_token(self, refresh_token: str) -> TokenResponse:
        from app.core.security import verify_token
        user_id = verify_refresh_token(refresh_token)
        if user_id is None:
            raise self._denied()
        user = self.db.get(User, user_id)
        claims = verify_token(refresh_token) or {}
        version = claims.get("cv")
        if (not user or not user.is_active or not isinstance(version, str)
                or not hmac.compare_digest(version, credential_version(user.password_hash))):
            raise self._denied()
        return self._tokens(user)

    def change_password(self, user: User, old_password: str, new_password: str):
        if not verify_password(old_password, user.password_hash):
            raise self._denied()
        if len(new_password) < 6 or len(new_password.encode("utf-8")) > 72:
            raise ValueError("Invalid password length")
        user.password_hash = get_password_hash(new_password)
        self.db.commit()

    def logout(self, user: User):
        # Stateless tokens: clients discard both tokens. Password changes invalidate
        # outstanding tokens. Server-side individual session revocation is not provided.
        return None
