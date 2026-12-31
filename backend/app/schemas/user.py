"""
用户相关Pydantic模式
"""

from pydantic import BaseModel, EmailStr, validator, field_validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """用户基础模式"""
    username: str
    email: EmailStr
    preferred_language: Optional[str] = "en"
    timezone: Optional[str] = "UTC"


class UserCreate(UserBase):
    """用户创建模式"""
    password: str
    
    @validator('password')
    def validate_password(cls, v):
        if len(v) < 6 or len(v.encode("utf-8")) > 72:
            raise ValueError('Password must be at least 6 characters and at most 72 UTF-8 bytes')
        return v
    
    @validator('username')
    def validate_username(cls, v):
        if len(v) < 3:
            raise ValueError('Username must be at least 3 characters long')
        if not v.isalnum():
            raise ValueError('Username must contain only letters and numbers')
        return v


class UserUpdate(BaseModel):
    """用户更新模式"""
    email: Optional[EmailStr] = None
    preferred_language: Optional[str] = None
    timezone: Optional[str] = None


class UserLogin(BaseModel):
    """用户登录模式"""
    username: str
    password: str


class UserResponse(BaseModel):
    """用户响应模式"""
    id: int
    username: str
    email: str
    preferred_language: str
    timezone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("preferred_language", "timezone", mode="before")
    @classmethod
    def default_nullable_profile_field(cls, value, info):
        # Older database rows may have explicit NULL values. Keep the public
        # response contract string-valued without mutating those rows at login.
        if value is None:
            return "en" if info.field_name == "preferred_language" else "UTC"
        return value

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """令牌响应模式"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse