"""RBAC logikasi: amaldagi ruxsatlarni hisoblash, rollar va guruhlarni boshqarish.

Imtiyozni oshirib bo'lmaydi: super admin bo'lmagan foydalanuvchi faqat o'zida bor ruxsatlarni
boshqalarga (rol, guruh yoki shaxsiy ruxsat orqali) bera oladi.
"""

from collections.abc import Iterable

from sqlalchemy import any_, delete, func, insert, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import (
    DEFAULT_ROLE_PERMISSIONS,
    PERMISSION_GROUPS,
    ROLE_NAMES,
    Role,
    effective_permissions,
)
from app.modules.access.models import AccessRole, Effect, UserGroup, UserPermission, group_members
from app.modules.access.schemas import (
    GroupCreate,
    GroupDetail,
    GroupMini,
    GroupRead,
    GroupUpdate,
    Override,
    PermissionGroup,
    RoleCreate,
    RoleRead,
    RoleUpdate,
    UserAccess,
    UserAccessUpdate,
)
from app.modules.users.models import User
from app.modules.users.schemas import UserMini

# ── Amaldagi ruxsatlar ──


async def _role_permissions(session: AsyncSession, role: str) -> set[str]:
    perms = await session.scalar(select(AccessRole.permissions).where(AccessRole.code == role))
    return set(perms or [])


async def _group_permissions(session: AsyncSession, user_id: int) -> set[str]:
    rows = await session.scalars(
        select(UserGroup.permissions)
        .join(group_members, group_members.c.group_id == UserGroup.id)
        .where(group_members.c.user_id == user_id)
    )
    return {p for perms in rows for p in perms}


async def _overrides(session: AsyncSession, user_id: int) -> list[UserPermission]:
    rows = await session.scalars(
        select(UserPermission)
        .where(UserPermission.user_id == user_id)
        .order_by(UserPermission.permission)
    )
    return list(rows)


async def compute_permissions(session: AsyncSession, user: User) -> frozenset[str]:
    if user.role == Role.SUPER_ADMIN:
        return effective_permissions(user.role, set())
    overrides = await _overrides(session, user.id)
    return effective_permissions(
        user.role,
        await _role_permissions(session, user.role),
        await _group_permissions(session, user.id),
        {o.permission for o in overrides if o.effect == Effect.ALLOW},
        {o.permission for o in overrides if o.effect == Effect.DENY},
    )


async def load_permissions(session: AsyncSession, user: User) -> User:
    """Foydalanuvchining amaldagi ruxsatlarini hisoblab, `user.permissions` ga yozadi."""
    user.permissions = await compute_permissions(session, user)
    return user


async def users_with_permission(session: AsyncSession, perm: str) -> list[User]:
    """Ruxsati bor faol foydalanuvchilar (rol, guruh yoki shaxsiy ruxsat orqali, taqiqsiz).

    `compute_permissions` bilan bir xil qoida, lekin bitta SQL so'rovda — masalan, arizani
    tasdiqlay oladiganlarga bildirishnoma yuborish uchun.
    """
    by_role = select(AccessRole.code).where(literal(perm) == any_(AccessRole.permissions))
    by_group = (
        select(group_members.c.user_id)
        .join(UserGroup, UserGroup.id == group_members.c.group_id)
        .where(literal(perm) == any_(UserGroup.permissions))
    )
    overrides = select(UserPermission.user_id).where(UserPermission.permission == perm)
    allowed = overrides.where(UserPermission.effect == Effect.ALLOW)
    denied = overrides.where(UserPermission.effect == Effect.DENY)
    rows = await session.scalars(
        select(User)
        .where(
            User.is_active.is_(True),
            or_(
                User.role == Role.SUPER_ADMIN.value,
                (
                    or_(User.role.in_(by_role), User.id.in_(by_group), User.id.in_(allowed))
                    & User.id.not_in(denied)
                ),
            ),
        )
        .order_by(User.id)
    )
    return list(rows)


def catalog() -> list[PermissionGroup]:
    return [
        PermissionGroup(module=module, permissions=[p.value for p in perms])
        for module, perms in PERMISSION_GROUPS
    ]


def _guard_grant(actor: User, perms: Iterable[str]) -> None:
    """O'zida yo'q ruxsatni boshqaga berishni taqiqlaydi."""
    if actor.role == Role.SUPER_ADMIN:
        return
    if set(perms) - actor.permissions:
        raise Forbidden("access.cannot_grant")


async def sync_system_roles(session: AsyncSession) -> int:
    """Yo'q tizim rollarini standart ruxsatlar bilan yaratadi. Mavjudlariga tegmaydi."""
    existing = set(await session.scalars(select(AccessRole.code)))
    created = 0
    for role, perms in DEFAULT_ROLE_PERMISSIONS.items():
        if role.value in existing:
            continue
        name_uz, name_ru = ROLE_NAMES[role]
        session.add(
            AccessRole(
                code=role.value,
                name_uz=name_uz,
                name_ru=name_ru,
                is_system=True,
                permissions=sorted(p.value for p in perms),
            )
        )
        created += 1
    await session.flush()
    return created


async def guard_manage_user(session: AsyncSession, actor: User, user: User) -> None:
    """O'zidan ko'p ruxsatga ega hisobni (parol, login, rol, faollik) boshqarib bo'lmaydi.

    Aks holda, masalan, faqat `users.manage` ruxsati bor odam admin parolini almashtirib,
    uning nomidan kirib olishi mumkin bo'lardi.
    """
    if actor.role == Role.SUPER_ADMIN or actor.id == user.id:
        return
    if (
        user.role == Role.SUPER_ADMIN
        or await compute_permissions(session, user) - actor.permissions
    ):
        raise Forbidden("user.cannot_manage_higher")


# ── Rollar ──


async def list_roles(session: AsyncSession) -> list[RoleRead]:
    counts = dict(
        (await session.execute(select(User.role, func.count()).group_by(User.role))).all()
    )
    roles = await session.scalars(
        select(AccessRole).order_by(AccessRole.is_system.desc(), AccessRole.id)
    )
    result = []
    for role in roles:
        data = RoleRead.model_validate(role)
        data.users_count = counts.get(role.code, 0)
        result.append(data)
    return result


async def role_exists(session: AsyncSession, code: str) -> bool:
    return bool(await session.scalar(select(AccessRole.id).where(AccessRole.code == code)))


async def _get_role(session: AsyncSession, role_id: int) -> AccessRole:
    role = await session.get(AccessRole, role_id)
    if role is None:
        raise NotFound()
    return role


async def create_role(session: AsyncSession, actor: User, data: RoleCreate) -> AccessRole:
    if await role_exists(session, data.code):
        raise Conflict("code.taken")
    perms = sorted({p.value for p in data.permissions})
    _guard_grant(actor, perms)
    role = AccessRole(
        code=data.code,
        name_uz=data.name_uz,
        name_ru=data.name_ru,
        description=data.description,
        permissions=perms,
    )
    session.add(role)
    await session.flush()
    return role


async def update_role(
    session: AsyncSession, actor: User, role_id: int, data: RoleUpdate
) -> AccessRole:
    role = await _get_role(session, role_id)
    if role.code == Role.SUPER_ADMIN and actor.role != Role.SUPER_ADMIN:
        raise Forbidden("user.cannot_manage_super_admin")
    changes = data.model_dump(exclude_unset=True)
    if changes.get("permissions") is not None:
        if role.code == Role.SUPER_ADMIN:
            raise BadRequest("access.super_admin_fixed")
        perms = sorted({p.value for p in data.permissions or []})
        # Faqat o'zgargan qism tekshiriladi: o'zida yo'q ruxsatni qo'shib ham, olib ham bo'lmaydi
        _guard_grant(actor, set(perms) ^ set(role.permissions))
        role.permissions = perms
    if changes.get("name_uz"):
        role.name_uz = changes["name_uz"]
    for field in ("name_ru", "description"):
        if field in changes:
            setattr(role, field, changes[field])
    return role


async def delete_role(session: AsyncSession, role_id: int) -> None:
    role = await _get_role(session, role_id)
    if role.is_system:
        raise BadRequest("access.system_role")
    if await session.scalar(select(func.count()).select_from(User).where(User.role == role.code)):
        raise BadRequest("access.role_in_use")
    await session.delete(role)


# ── Guruhlar ──


async def list_groups(session: AsyncSession) -> list[GroupRead]:
    counts = dict(
        (
            await session.execute(
                select(group_members.c.group_id, func.count()).group_by(group_members.c.group_id)
            )
        ).all()
    )
    result = []
    for group in await session.scalars(select(UserGroup).order_by(UserGroup.name_uz)):
        data = GroupRead.model_validate(group)
        data.members_count = counts.get(group.id, 0)
        result.append(data)
    return result


async def group_detail(session: AsyncSession, group_id: int) -> GroupDetail:
    group = await session.get(UserGroup, group_id)
    if group is None:
        raise NotFound()
    members = list(
        await session.scalars(
            select(User)
            .join(group_members, group_members.c.user_id == User.id)
            .where(group_members.c.group_id == group_id)
            .order_by(User.full_name)
        )
    )
    return GroupDetail(
        **GroupRead.model_validate(group).model_dump(exclude={"members_count"}),
        members=[UserMini.model_validate(u) for u in members],
        members_count=len(members),
    )


async def _set_members(session: AsyncSession, group_id: int, user_ids: list[int]) -> None:
    ids = set(user_ids)
    if ids:
        found = set(await session.scalars(select(User.id).where(User.id.in_(ids))))
        if found != ids:
            raise BadRequest("common.invalid_reference", field="user_ids")
    await session.execute(delete(group_members).where(group_members.c.group_id == group_id))
    if ids:
        await session.execute(
            insert(group_members), [{"group_id": group_id, "user_id": i} for i in sorted(ids)]
        )


async def create_group(session: AsyncSession, actor: User, data: GroupCreate) -> UserGroup:
    perms = sorted({p.value for p in data.permissions})
    _guard_grant(actor, perms)
    group = UserGroup(
        name_uz=data.name_uz, name_ru=data.name_ru, description=data.description, permissions=perms
    )
    session.add(group)
    await session.flush()
    await _set_members(session, group.id, data.user_ids)
    return group


async def update_group(
    session: AsyncSession, actor: User, group_id: int, data: GroupUpdate
) -> UserGroup:
    group = await session.get(UserGroup, group_id)
    if group is None:
        raise NotFound()
    changes = data.model_dump(exclude_unset=True)
    if data.permissions is not None:
        perms = sorted({p.value for p in data.permissions})
        _guard_grant(actor, set(perms) ^ set(group.permissions))
        group.permissions = perms
    if data.user_ids is not None:
        # A'zo qo'shish ham guruh ruxsatlarini berish demakdir
        _guard_grant(actor, group.permissions)
        await _set_members(session, group.id, data.user_ids)
    if changes.get("name_uz"):
        group.name_uz = changes["name_uz"]
    for field in ("name_ru", "description"):
        if field in changes:
            setattr(group, field, changes[field])
    return group


async def delete_group(session: AsyncSession, actor: User, group_id: int) -> None:
    group = await session.get(UserGroup, group_id)
    if group is None:
        raise NotFound()
    # O'chirish a'zolardan guruh ruxsatlarini olib qo'yadi
    _guard_grant(actor, group.permissions)
    await session.delete(group)


# ── Foydalanuvchi ruxsatlari ──


async def user_access(session: AsyncSession, user_id: int) -> UserAccess:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound()
    groups = list(
        await session.scalars(
            select(UserGroup)
            .join(group_members, group_members.c.group_id == UserGroup.id)
            .where(group_members.c.user_id == user_id)
            .order_by(UserGroup.name_uz)
        )
    )
    overrides = await _overrides(session, user_id)
    role_perms = await _role_permissions(session, user.role)
    return UserAccess(
        user_id=user.id,
        role=user.role,
        role_permissions=sorted(role_perms),
        groups=[GroupMini.model_validate(g) for g in groups],
        overrides=[Override(permission=o.permission, effect=o.effect) for o in overrides],
        effective=sorted(await compute_permissions(session, user)),
    )


async def update_user_access(
    session: AsyncSession, actor: User, user_id: int, data: UserAccessUpdate
) -> None:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound()
    if user.role == Role.SUPER_ADMIN and actor.role != Role.SUPER_ADMIN:
        raise Forbidden("user.cannot_manage_super_admin")

    if data.group_ids is not None:
        ids = set(data.group_ids)
        groups = list(await session.scalars(select(UserGroup).where(UserGroup.id.in_(ids))))
        if len(groups) != len(ids):
            raise BadRequest("common.invalid_reference", field="group_ids")
        current = set(
            await session.scalars(
                select(group_members.c.group_id).where(group_members.c.user_id == user_id)
            )
        )
        # Qo'shilgan va olib tashlangan guruhlar: o'zida yo'q ruxsatni berib ham, olib ham bo'lmaydi
        for group in groups:
            if group.id not in current:
                _guard_grant(actor, group.permissions)
        removed = current - ids
        if removed:
            for perms in await session.scalars(
                select(UserGroup.permissions).where(UserGroup.id.in_(removed))
            ):
                _guard_grant(actor, perms)
        await session.execute(delete(group_members).where(group_members.c.user_id == user_id))
        if ids:
            await session.execute(
                insert(group_members), [{"group_id": g, "user_id": user_id} for g in sorted(ids)]
            )

    if data.overrides is not None:
        wanted = {o.permission.value: o.effect for o in data.overrides}
        current_overrides = {o.permission: o.effect for o in await _overrides(session, user_id)}
        changed = {
            p
            for p in set(wanted) | set(current_overrides)
            if wanted.get(p) != current_overrides.get(p)
        }
        _guard_grant(actor, changed)
        await session.execute(delete(UserPermission).where(UserPermission.user_id == user_id))
        session.add_all(
            UserPermission(user_id=user_id, permission=p, effect=e) for p, e in wanted.items()
        )
    await session.flush()
