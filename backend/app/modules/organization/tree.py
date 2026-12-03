"""Bo'limlar daraxti bo'yicha yordamchi so'rovlar."""

from sqlalchemy import literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.organization.models import Department


async def department_subtree(session: AsyncSession, root_id: int) -> list[int]:
    """Bo'lim va uning barcha ichki bo'limlari ID lari."""
    tree = select(Department.id).where(Department.id == root_id).cte("tree", recursive=True)
    tree = tree.union_all(select(Department.id).where(Department.parent_id == tree.c.id))
    return list(await session.scalars(select(tree.c.id)))


async def department_ancestors(session: AsyncSession, department_id: int) -> list[int]:
    """Bo'lim va uning barcha yuqori bo'limlari ID lari (o'zidan boshlab yuqoriga)."""
    chain = (
        select(Department.id, Department.parent_id, literal(0).label("depth"))
        .where(Department.id == department_id)
        .cte("chain", recursive=True)
    )
    chain = chain.union_all(
        select(Department.id, Department.parent_id, chain.c.depth + 1).where(
            Department.id == chain.c.parent_id, chain.c.depth < 50
        )
    )
    return list(await session.scalars(select(chain.c.id).order_by(chain.c.depth)))


async def department_heads(session: AsyncSession, department_id: int) -> list[int]:
    """Bo'lim va yuqori bo'limlar boshliqlari (xodim ID lari), yaqinidan boshlab."""
    ids = await department_ancestors(session, department_id)
    rows = await session.execute(
        select(Department.id, Department.head_employee_id).where(Department.id.in_(ids))
    )
    heads = {dep_id: head for dep_id, head in rows.all()}
    return [heads[i] for i in ids if heads.get(i)]
