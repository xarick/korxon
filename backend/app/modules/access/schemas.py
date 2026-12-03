"""RBAC sxemalari."""

from pydantic import BaseModel, Field

from app.core.permissions import Perm
from app.core.schemas import InputSchema, ReadSchema
from app.modules.access.models import Effect
from app.modules.users.schemas import UserMini


class PermissionGroup(BaseModel):
    module: str
    permissions: list[str]


class RoleRead(ReadSchema):
    id: int
    code: str
    name_uz: str
    name_ru: str | None
    description: str | None
    is_system: bool
    permissions: list[str]
    users_count: int = 0


class RoleCreate(InputSchema):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,31}$", description="Lotin harflari, raqam, _")
    name_uz: str = Field(min_length=1, max_length=100)
    name_ru: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=2000)
    permissions: list[Perm] = []


class RoleUpdate(InputSchema):
    name_uz: str | None = Field(None, min_length=1, max_length=100)
    name_ru: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=2000)
    permissions: list[Perm] | None = None


class GroupRead(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None
    description: str | None
    permissions: list[str]
    members_count: int = 0


class GroupDetail(GroupRead):
    members: list[UserMini] = []


class GroupCreate(InputSchema):
    name_uz: str = Field(min_length=1, max_length=100)
    name_ru: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=2000)
    permissions: list[Perm] = []
    user_ids: list[int] = []


class GroupUpdate(InputSchema):
    name_uz: str | None = Field(None, min_length=1, max_length=100)
    name_ru: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=2000)
    permissions: list[Perm] | None = None
    user_ids: list[int] | None = None


class Override(BaseModel):
    permission: Perm
    effect: Effect


class GroupMini(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None
    permissions: list[str]


class UserAccess(BaseModel):
    """Foydalanuvchi ruxsatlari qayerdan kelayotgani va natijasi."""

    user_id: int
    role: str
    role_permissions: list[str]
    groups: list[GroupMini]
    overrides: list[Override]
    effective: list[str]


class UserAccessUpdate(InputSchema):
    group_ids: list[int] | None = None
    overrides: list[Override] | None = None
