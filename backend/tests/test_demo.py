"""Demo ma'lumotlar: seed xatosiz ishlaydi va qayta ishga tushirsa ham buzilmaydi,
akkauntlar kira oladi, doskada vazifalar bor.
"""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.demo import data, seed
from app.modules.tasks.models import Task, TaskStatus


async def test_seed_demo(client: AsyncClient, session: AsyncSession):
    first = await seed.seed(session)
    assert first["users"] == len(data.DEMO_ACCOUNTS)
    # `make demo` har safar bazani tozalab, boshidan yaratadi
    await seed.reset(session)
    assert await seed.seed(session) == first

    tasks = (await session.scalars(select(Task))).all()
    assert len(tasks) == len(data.DEMO_TASKS)
    assert all(t.creator_id and t.department_id for t in tasks)
    assert all(t.completed_at for t in tasks if t.status == TaskStatus.DONE)

    response = await client.post(
        "/auth/login", json={"login": f"xodim@{data.DEMO_DOMAIN}", "password": data.DEMO_PASSWORD}
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    board = await client.get("/tasks", headers={"Authorization": f"Bearer {token}"})
    assert len(board.json()) == sum(1 for t in data.DEMO_TASKS if "xodim" in t[5:])

    # Yangi modullar ham demo kontentga ega va xodimga ko'rinadi
    headers = {"Authorization": f"Bearer {token}"}
    me = (await client.get("/dashboard/me", headers=headers)).json()
    assert me["announcements_unread"] >= 2
    assert [a["title"] for a in me["assessments"]] == ["Axborot xavfsizligi asoslari"]
    assert len(me["surveys"]) == 1
    # Tanishilmagan qoidalar, onboarding bosqichlari va kurs
    assert {t["kind"] for t in me["todos"]} == {"document", "onboarding", "course"}
    manager = await client.post(
        "/auth/login", json={"login": f"manager@{data.DEMO_DOMAIN}", "password": data.DEMO_PASSWORD}
    )
    m = {"Authorization": f"Bearer {manager.json()['access_token']}"}
    # Menejer «Ishga qabul komissiyasi» guruhi orqali nomzodlarni ko'radi
    assert (await client.get("/candidates", headers=m)).json()["total"] == 1
    # Menejer xodimning ta'til arizasini tasdiqlashi kerak
    assert (await client.get("/dashboard/counters", headers=m)).json()["requests"] == 1
