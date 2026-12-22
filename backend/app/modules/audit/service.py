"""Audit jurnaliga yozish.

O'zgarishlar avtomatik yoziladi: har bir flush'dan keyin (`after_flush`) `AUDITED_TABLES`
dagi yaratilgan, o'zgartirilgan va o'chirilgan obyektlar bir INSERT bilan jurnalga tushadi —
modullarda alohida chaqiruv kerak emas.

Faqat HTTP so'rov ichidagi o'zgarishlar yoziladi (kontekstni `audit_middleware` o'rnatadi,
kim ekanini `get_current_user` qo'shadi). CLI buyruqlari va demo ma'lumot yozilmaydi.
"""

import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy import cast, event, inspect, literal, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import NO_VALUE

from app.modules.audit.models import AuditLog

# Jurnalga tushadigan jadvallar. Shovqinli yoki o'z tarixi bor jadvallar (bildirishnomalar,
# javoblar, refresh tokenlar, aktiv voqealari) bu yerda yo'q.
AUDITED_TABLES = frozenset(
    {
        "organization",
        "branches",
        "departments",
        "positions",
        "employees",
        "users",
        "roles",
        "user_groups",
        "user_permissions",
        "tasks",
        "projects",
        "announcements",
        "assessments",
        "candidates",
        "vacancies",
        "interviews",
        "surveys",
        "employee_requests",
        "approval_delegations",
        "vacation_adjustments",
        "assets",
        "booking_resources",
        "bookings",
        "calendar_days",
        "document_templates",
        "documents",
        "onboarding_templates",
        "onboarding_processes",
        "knowledge_categories",
        "knowledge_articles",
        "helpdesk_categories",
        "helpdesk_tickets",
        "courses",
        "warehouses",
        "warehouse_products",
        "stock_movements",
    }
)
# O'zgargani yoziladi, lekin qiymati emas: maxfiy yoki shaxsiy ma'lumot jurnalga ko'chmasin
MASKED_FIELDS = frozenset(
    {
        "password_hash",
        "token_hash",
        "totp_secret",
        "totp_recovery_hashes",
        "pinfl",
        "inn",
        "passport_series",
        "passport_number",
        "passport_issued_by",
        "passport_issued_date",
        "passport_expiry_date",
        "driver_license_number",
        "address_registered",
        "address_actual",
        "salary",
        "bank_account",
        "emergency_contact_phone",
        # Hujjat matniga maosh va pasport ma'lumotlari tushishi mumkin
        "documents.body",
        "documents.values",
    }
)
MASK = "***"
# Ahamiyatsiz maydonlar: faqat ular o'zgargan bo'lsa, yozuv qilinmaydi
IGNORED_FIELDS = frozenset(
    {"id", "created_at", "updated_at", "last_login_at", "sort_order", "totp_last_step"}
)
LABEL_FIELDS = ("full_name", "name", "title", "name_uz", "inventory_number", "email", "code")
MAX_VALUE_LENGTH = 500


@dataclass
class AuditContext:
    ip: str | None = None
    user_agent: str | None = None
    actor_id: int | None = None
    actor_name: str | None = None
    # Shu so'rovda yaratilgan obyektlar → ularning «create» yozuvi ID si
    created: dict[tuple[str, Any], int] = field(default_factory=dict)


_context: ContextVar[AuditContext | None] = ContextVar("audit_context", default=None)


def start(ip: str | None, user_agent: str | None) -> AuditContext:
    """So'rov boshida chaqiriladi (middleware)."""
    ctx = AuditContext(ip=ip, user_agent=(user_agent or "")[:255] or None)
    _context.set(ctx)
    return ctx


def set_actor(user_id: int, name: str) -> None:
    ctx = _context.get()
    if ctx is not None:
        ctx.actor_id, ctx.actor_name = user_id, name


def _json(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list | tuple | set):
        return [_json(v) for v in value]
    if isinstance(value, dict):
        text = json.dumps(value, ensure_ascii=False, default=str)
    else:
        text = str(value)
    return text if len(text) <= MAX_VALUE_LENGTH else f"{text[:MAX_VALUE_LENGTH]}…"


def _label(obj: Any) -> str | None:
    for name in LABEL_FIELDS:
        try:
            value = getattr(obj, name, None)  # full_name xodimda — property
        except Exception:  # yorliq ixtiyoriy: atribut yuklanmagan bo'lishi mumkin
            continue
        if value:
            return str(value)[:255]
    return None


def _value(table: str, key: str, value: Any) -> Any:
    masked = key in MASKED_FIELDS or f"{table}.{key}" in MASKED_FIELDS
    if masked and value is not None:
        return MASK
    return _json(value)


def _changes(obj: Any, created: bool) -> dict[str, list[Any]]:
    state = inspect(obj)
    table = obj.__tablename__
    changes: dict[str, list[Any]] = {}
    for attr in state.mapper.column_attrs:
        key = attr.key
        if key in IGNORED_FIELDS:
            continue
        history = state.attrs[key].history
        if created:
            value = state.attrs[key].loaded_value
            if value is not NO_VALUE and value is not None:
                changes[key] = [None, _value(table, key, value)]
        elif history.has_changes():
            old = history.deleted[0] if history.deleted else None
            new = history.added[0] if history.added else None
            if old != new:
                changes[key] = [_value(table, key, old), _value(table, key, new)]
    return changes


def _row(ctx: AuditContext, action: str, obj: Any, changes: dict | None) -> dict[str, Any]:
    # after_flush paytida identity hali yozilmagan bo'lishi mumkin — PK'ni obyektdan olamiz
    pk = inspect(obj).mapper.primary_key_from_instance(obj)
    return {
        "actor_id": ctx.actor_id,
        "actor_name": ctx.actor_name,
        "action": action,
        "entity_type": obj.__tablename__,
        "entity_id": pk[0] if pk else None,
        "entity_label": _label(obj),
        "changes": changes or None,
        "ip": ctx.ip,
        "user_agent": ctx.user_agent,
    }


def _audited(obj: Any) -> bool:
    return getattr(obj, "__tablename__", None) in AUDITED_TABLES


@event.listens_for(Session, "after_flush")
def _after_flush(session: Session, _flush_context: Any) -> None:
    ctx = _context.get()
    if ctx is None:
        return
    connection = session.connection()  # session.execute flush ichida yana flush chaqirardi
    table = AuditLog.__table__
    rows: list[dict[str, Any]] = []
    created: list[tuple[str, Any]] = []
    for obj in session.new:
        if _audited(obj):
            row = _row(ctx, "create", obj, _changes(obj, created=True))
            rows.append(row)
            created.append((row["entity_type"], row["entity_id"]))
    for obj in session.dirty:
        if not _audited(obj) or not session.is_modified(obj, include_collections=False):
            continue
        changes = _changes(obj, created=False)
        if not changes:
            continue
        key = (obj.__tablename__, inspect(obj).mapper.primary_key_from_instance(obj)[0])
        if key in ctx.created:
            # Shu so'rovda yaratilgan (keyin, masalan, tabel raqami berilgan) — «create» ga
            merged = {k: [None, new] for k, (_old, new) in changes.items()}
            connection.execute(
                update(table)
                .where(table.c.id == ctx.created[key])
                .values(changes=table.c.changes.op("||")(cast(literal(merged, JSONB), JSONB)))
            )
            continue
        # Yumshoq o'chirish (deleted_at to'ldirildi) — o'chirish deb yoziladi
        soft_deleted = "deleted_at" in changes and changes["deleted_at"][1] is not None
        rows.append(_row(ctx, "delete" if soft_deleted else "update", obj, changes))
    for obj in session.deleted:
        if _audited(obj):
            rows.append(_row(ctx, "delete", obj, None))
    if rows:
        ids = (
            connection.execute(
                table.insert().returning(table.c.id, sort_by_parameter_order=True), rows
            )
            .scalars()
            .all()
        )
        for row, row_id in zip(rows, ids, strict=True):
            if row["action"] == "create":
                ctx.created[(row["entity_type"], row["entity_id"])] = row_id


async def record(
    session: AsyncSession,
    action: str,
    *,
    actor_id: int | None = None,
    actor_name: str | None = None,
    label: str | None = None,
    details: dict[str, Any] | None = None,
    entity_type: str | None = None,
    entity_id: int | None = None,
) -> None:
    """Obyektga bog'lanmagan voqea (kirish, muvaffaqiyatsiz kirish) — commit chaqiruvchida."""
    ctx = _context.get() or AuditContext()
    session.add(
        AuditLog(
            actor_id=actor_id if actor_id is not None else ctx.actor_id,
            actor_name=actor_name or ctx.actor_name,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_label=label,
            changes=details,
            ip=ctx.ip,
            user_agent=ctx.user_agent,
        )
    )
