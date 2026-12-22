"""Foydalanuvchilarni boshqarish (admin uchun)."""

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import Role
from app.core.security import hash_password
from app.core.utils import normalize_email, normalize_phone
from app.modules.access.models import AccessRole
from app.modules.access.service import guard_manage_user
from app.modules.auth.service import revoke_all
from app.modules.employees.models import Employee
from app.modules.organization.models import Department, Position
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserUpdate


def list_query(q: str | None, role: str | None, is_active: bool | None) -> Select:
    """Foydalanuvchilar ro'yxati uchun so'rov."""
    stmt = select(User).order_by(User.full_name)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(User.full_name.ilike(like), User.email.ilike(like), User.phone.ilike(like))
        )
    if role:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    return stmt


async def directory(session: AsyncSession, q: str | None, limit: int) -> list[dict]:
    """Faol foydalanuvchilar: ism, lavozim va bo'lim bilan (tanlash ro'yxatlari uchun)."""
    stmt = (
        select(
            User.id,
            User.full_name,
            Employee.id.label("employee_id"),
            Employee.photo_url,
            Position.title_uz.label("position_uz"),
            Position.title_ru.label("position_ru"),
            Department.name_uz.label("department_uz"),
            Department.name_ru.label("department_ru"),
        )
        .outerjoin(Employee, Employee.user_id == User.id)
        .outerjoin(Position, Position.id == Employee.position_id)
        .outerjoin(Department, Department.id == Employee.department_id)
        .where(User.is_active.is_(True))
        .order_by(User.full_name)
        .limit(limit)
    )
    for word in (q or "").split()[:5]:
        stmt = stmt.where(User.full_name.ilike(f"%{word}%"))
    return [dict(row._mapping) for row in await session.execute(stmt)]


async def get_user(session: AsyncSession, user_id: int) -> User:
    """Foydalanuvchini ID bo'yicha oladi (bog'langan xodim bilan, keshdan emas)."""
    user = await session.get(User, user_id, populate_existing=True)
    if user is None:
        raise NotFound()
    return user


def _check_super_admin(actor: User, *roles: str | None) -> None:
    if Role.SUPER_ADMIN in roles and actor.role != Role.SUPER_ADMIN:
        raise Forbidden("user.cannot_manage_super_admin")


async def _check_role(session: AsyncSession, actor: User, code: str) -> None:
    """Rol mavjudligi va uni berishga haqqi borligini tekshiradi (imtiyozni oshirib bo'lmaydi)."""
    role = await session.scalar(select(AccessRole).where(AccessRole.code == code))
    if role is None:
        raise BadRequest("user.invalid_role")
    if actor.role != Role.SUPER_ADMIN and set(role.permissions) - actor.permissions:
        raise Forbidden("access.cannot_grant")


async def _ensure_unique(
    session: AsyncSession, email: str | None, phone: str | None, exclude_id: int | None = None
) -> None:
    for column, value, code in (
        (User.email, email, "user.email_taken"),
        (User.phone, phone, "user.phone_taken"),
    ):
        if not value:
            continue
        stmt = select(User.id).where(column == value)
        if exclude_id:
            stmt = stmt.where(User.id != exclude_id)
        if await session.scalar(stmt):
            raise Conflict(code)


async def _link_employee(session: AsyncSession, user: User, employee_id: int | None) -> None:
    """Foydalanuvchini xodimga bog'laydi (oldingi bog'lanish uziladi)."""
    current = await session.scalar(select(Employee).where(Employee.user_id == user.id))
    if current and current.id != employee_id:
        current.user_id = None
    if employee_id is None:
        return
    employee = await session.get(Employee, employee_id)
    if employee is None or employee.deleted_at is not None:
        raise BadRequest("common.invalid_reference", field="employee_id")
    if employee.user_id and employee.user_id != user.id:
        raise Conflict("employee.has_user")
    employee.user_id = user.id


async def employee_of(session: AsyncSession, user_id: int) -> int | None:
    """Hisobga bog'langan (o'chirilmagan) xodim."""
    return await session.scalar(
        select(Employee.id).where(Employee.user_id == user_id, Employee.deleted_at.is_(None))
    )


async def create_user(session: AsyncSession, actor: User, data: UserCreate) -> User:
    """Yangi hisob yaratadi."""
    _check_super_admin(actor, data.role)
    await _check_role(session, actor, data.role)
    email, phone = normalize_email(data.email), normalize_phone(data.phone)
    if not email and not phone:
        raise BadRequest("user.login_required")
    await _ensure_unique(session, email, phone)

    full_name = data.full_name
    if not full_name and data.employee_id:
        employee = await session.get(Employee, data.employee_id)
        full_name = employee.full_name if employee else None
    if not full_name:
        raise BadRequest("user.name_required")

    user = User(
        email=email,
        phone=phone,
        full_name=full_name,
        password_hash=hash_password(data.password),
        password_changed_at=utcnow(),
        role=data.role,
        language=data.language,
        is_active=data.is_active,
    )
    session.add(user)
    await session.flush()
    await _link_employee(session, user, data.employee_id)
    return user


def clear_totp(user: User) -> None:
    """Ikki bosqichli kirishni o'chiradi."""
    user.totp_secret = None
    user.totp_enabled_at = None
    user.totp_last_step = None
    user.totp_recovery_hashes = []


async def reset_totp(session: AsyncSession, actor: User, user_id: int) -> User:
    """Telefonini yo'qotgan foydalanuvchining 2FA'sini admin o'chiradi."""
    user = await get_user(session, user_id)
    _check_super_admin(actor, user.role)
    if user.id == actor.id:
        # O'zinikini profilda, parol va kod bilan o'chiradi
        raise BadRequest("auth.totp_disable_in_profile")
    await guard_manage_user(session, actor, user)
    clear_totp(user)
    await revoke_all(session, user.id)
    return user


async def update_user(session: AsyncSession, actor: User, user_id: int, data: UserUpdate) -> User:
    """Hisobni tahrirlaydi."""
    user = await get_user(session, user_id)
    changes = data.model_dump(exclude_unset=True)
    _check_super_admin(actor, user.role, changes.get("role"))
    await guard_manage_user(session, actor, user)

    if user.id == actor.id and (
        ("role" in changes and changes["role"] != user.role) or changes.get("is_active") is False
    ):
        raise BadRequest("user.cannot_modify_self")
    if changes.get("role") and changes["role"] != user.role:
        await _check_role(session, actor, changes["role"])

    if "email" in changes or "phone" in changes:
        email = normalize_email(changes["email"]) if "email" in changes else user.email
        phone = normalize_phone(changes["phone"]) if "phone" in changes else user.phone
        if not email and not phone:
            raise BadRequest("user.login_required")
        await _ensure_unique(session, email, phone, exclude_id=user.id)
        user.email, user.phone = email, phone

    if changes.get("full_name"):
        user.full_name = changes["full_name"]
    if changes.get("password"):
        user.password_hash = hash_password(changes["password"])
        user.password_changed_at = utcnow()
    for field in ("role", "language", "is_active"):
        if changes.get(field) is not None:
            setattr(user, field, changes[field])
    # Parol almashtirilsa yoki hisob o'chirilsa — barcha qurilmalardagi sessiyalar yopiladi
    if changes.get("password") or changes.get("is_active") is False:
        await revoke_all(session, user.id)
    if "employee_id" in changes:
        await _link_employee(session, user, changes["employee_id"])
    return user
