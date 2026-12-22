"""Hujjatlar: shablon to'ldirish, raqam, «tanishdim», ko'rish huquqi, Word va PDF."""

import io
from datetime import date

import pytest
from docx import Document as open_docx
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import docgen
from app.core.config import settings
from app.core.permissions import Role
from app.modules.audit.models import AuditLog
from app.modules.employees.models import Employee
from app.modules.organization.models import Organization
from tests.conftest import create_user, login
from tests.test_requests import _notifications, _team

YEAR = date.today().year
TODAY = date.today().isoformat()


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    return tmp_path


async def _setup(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    session.add(Organization(id=1, name_uz="Korxon MChJ", director_name="A. Karimov"))
    await session.execute(
        update(Employee).where(Employee.last_name == "Seller").values(salary=5_000_000)
    )
    await session.commit()
    seller = await session.scalar(select(Employee.id).where(Employee.last_name == "Seller"))
    return team, seller, await login(client, "hr@example.com")


async def _template(client: AsyncClient, headers, **extra) -> dict:
    data = {
        "name": "Buyruq",
        "kind": "order",
        "number_prefix": "B-",
        "body": "# BUYRUQ № {{raqam}}\n\n{{Xodim}} — {{maosh}}, asos: {{ asos }}\n\n||{{rahbar}}",
        **extra,
    }
    response = await client.post("/documents/templates", json=data, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_document_flow(client: AsyncClient, session: AsyncSession, storage):
    team, seller_id, hr = await _setup(client, session)
    template = await _template(client, hr)
    assert template["fields"] == ["asos"]

    payload = {
        "template_id": template["id"],
        "title": "Buyruq — {{xodim}}",
        "doc_date": TODAY,
        "employee_ids": [seller_id],
        "requires_ack": True,
        "audience": {"all": False, "users": [team["boss"].id]},
    }
    [first] = (await client.post("/documents", json=payload, headers=hr)).json()
    doc = (await client.get(f"/documents/{first}", headers=hr)).json()
    assert doc["title"] == "Buyruq — Seller B"
    assert "5 000 000 UZS" in doc["text"] and "A. Karimov" in doc["text"]
    assert doc["unfilled"] == ["asos"]
    # To'ldirilmagan hujjat chiqarilmaydi; qoralama xodimga ko'rinmaydi
    response = await client.post(f"/documents/{first}/issue", json={}, headers=hr)
    assert response.json()["detail"]["code"] == "document.unfilled"
    seller = await login(client, "seller@example.com")
    assert (await client.get(f"/documents/{first}", headers=seller)).status_code == 404

    body = doc["body"].replace("{{ asos }}", "ariza")
    await client.patch(f"/documents/{first}", json={"body": body}, headers=hr)
    response = await client.post(f"/documents/{first}/issue", json={}, headers=hr)
    assert response.json()["number"] == f"B-1/{YEAR}", response.text
    assert f"№ B-1/{YEAR}" in response.json()["text"]
    assert len(response.json()["recipients"]) == 2
    assert await _notifications(session, team["seller"]) == ["document_ack"]
    response = await client.patch(f"/documents/{first}", json={"title": "x"}, headers=hr)
    assert response.json()["detail"]["code"] == "document.not_draft"

    # Chiqarilgan hujjat ilovasi ham muzlaydi; qoralamaniki ochiq
    async def attach(document_id: int):
        return await client.post(
            "/attachments",
            data={"owner_type": "document", "owner_id": document_id},
            files={"file": ("ilova.txt", b"matn", "text/plain")},
            headers=hr,
        )

    assert (await attach(first)).status_code == 403
    [draft] = (await client.post("/documents", json=payload, headers=hr)).json()
    assert (await attach(draft)).status_code == 201
    assert (await client.delete(f"/documents/{draft}", headers=hr)).status_code == 204

    # Tanishish
    counters = (await client.get("/dashboard/counters", headers=seller)).json()
    assert counters["documents"] == 1
    todos = (await client.get("/dashboard/me", headers=seller)).json()["todos"]
    assert [t["kind"] for t in todos] == ["document"]
    mine = (await client.get("/documents", headers=seller)).json()["items"]
    assert [(d["id"], d["is_recipient"], d["acknowledged_at"]) for d in mine] == [
        (first, True, None)
    ]
    response = await client.post(f"/documents/{first}/acknowledge", headers=seller)
    at = response.json()["acknowledged_at"]
    assert at and response.json()["recipients"] == []  # boshqalarni xodim ko'rmaydi
    again = await client.post(f"/documents/{first}/acknowledge", headers=seller)
    assert again.json()["acknowledged_at"] == at
    assert (await client.get("/dashboard/counters", headers=seller)).json()["documents"] == 0
    coder = await login(client, "coder@example.com")
    assert (await client.get(f"/documents/{first}", headers=coder)).status_code == 404
    assert (await client.get("/documents?scope=all", headers=coder)).status_code == 403
    assert (await client.get("/documents?q=100%25", headers=seller)).json()["total"] == 0
    row = (await client.get("/documents?scope=all&q=seller", headers=hr)).json()["items"][0]
    assert (row["recipients_count"], row["acknowledged_count"]) == (2, 1)

    # Fayllar
    docx = await client.get(f"/documents/{first}/file", headers=seller)
    text = "\n".join(p.text for p in open_docx(io.BytesIO(docx.content)).paragraphs)
    assert f"BUYRUQ № B-1/{YEAR}" in text and "ariza" in text
    pdf = await client.get(f"/documents/{first}/file?format=pdf", headers=seller)
    assert pdf.content.startswith(b"%PDF")
    sheet = await client.get(f"/documents/{first}/ack-sheet", headers=hr)
    assert sheet.content.startswith(b"%PDF")

    # Keyingi raqam; qo'lda band raqam berib bo'lmaydi; bekor qilish
    [second] = (
        await client.post("/documents", json={**payload, "values": {"asos": "a"}}, headers=hr)
    ).json()
    taken = await client.post(
        f"/documents/{second}/issue", json={"number": f"B-1/{YEAR}"}, headers=hr
    )
    assert taken.status_code == 409
    response = await client.post(f"/documents/{second}/issue", json={}, headers=hr)
    assert response.json()["number"] == f"B-2/{YEAR}"
    assert (await client.delete(f"/documents/{second}", headers=hr)).status_code == 400
    response = await client.post(f"/documents/{second}/cancel", json={"reason": "Xato"}, headers=hr)
    assert response.json()["status"] == "cancelled"
    response = await client.post(f"/documents/{second}/acknowledge", headers=seller)
    assert response.json()["detail"]["code"] == "document.ack_not_needed"

    # Maosh audit jurnaliga matn bilan ko'chmaydi
    logs = await session.scalars(select(AuditLog).where(AuditLog.entity_type == "documents"))
    assert "5 000 000" not in "".join(str(log.changes) for log in logs)


async def test_docx_template(client: AsyncClient, session: AsyncSession, storage):
    _, seller_id, hr = await _setup(client, session)
    source = open_docx()
    paragraph = source.add_paragraph()
    # Word o'zgaruvchini bo'laklarga ajratib saqlagan holat
    for part, bold in (("Xodim: {{xo", True), ("dim", False), ("}} № {{raqam}}.", False)):
        paragraph.add_run(part).bold = bold
    source.add_table(1, 1).cell(0, 0).text = "Maosh: {{maosh}} / {{izoh}}"
    buffer = io.BytesIO()
    source.save(buffer)

    template = await _template(client, hr, body=None)
    url = f"/documents/templates/{template['id']}/file"
    bad = await client.put(url, files={"file": ("a.docx", b"not a zip")}, headers=hr)
    assert bad.json()["detail"]["code"] == "document.invalid_docx"
    response = await client.put(url, files={"file": ("Blanka.docx", buffer.getvalue())}, headers=hr)
    assert response.json()["file_name"] == "Blanka.docx"
    assert response.json()["fields"] == ["izoh"]

    payload = {
        "template_id": template["id"],
        "title": "Hujjat",
        "doc_date": TODAY,
        "employee_ids": [seller_id],
        "values": {"izoh": "{{raqam}} emas", "raqam": "soxta"},
    }
    [doc_id] = (await client.post("/documents", json=payload, headers=hr)).json()
    # Shablon o'chirilsa ham hujjat qoladi
    await client.delete(f"/documents/templates/{template['id']}", headers=hr)
    detail = (await client.post(f"/documents/{doc_id}/issue", json={}, headers=hr)).json()
    assert detail["has_pdf"] is False
    file = await client.get(f"/documents/{doc_id}/file", headers=hr)
    result = open_docx(io.BytesIO(file.content))
    assert result.paragraphs[0].text == f"Xodim: Seller B № B-1/{YEAR}."
    assert result.paragraphs[0].runs[0].bold
    assert "5 000 000" in result.tables[0].cell(0, 0).text
    response = await client.get(f"/documents/{doc_id}/file?format=pdf", headers=hr)
    assert response.json()["detail"]["code"] == "document.no_pdf"


async def test_manager_without_salary_access_cannot_leak_it(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    """Hujjat ruxsati xodimning maxfiy ma'lumotini ochib bermaydi."""
    _, seller_id, _hr = await _setup(client, session)
    clerk = await create_user(session, Role.EMPLOYEE, "clerk@example.com")
    response = await client.put(
        f"/access/users/{clerk.id}",
        json={"overrides": [{"permission": "documents.manage", "effect": "allow"}]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    headers = await login(client, "clerk@example.com")
    template = await _template(client, headers)
    payload = {
        "template_id": template["id"],
        "title": "x",
        "doc_date": TODAY,
        "employee_ids": [seller_id],
    }
    response = await client.post("/documents", json=payload, headers=headers)
    assert response.json()["detail"]["code"] == "document.employee_forbidden"


async def test_default_templates_render(client: AsyncClient, admin_headers):
    for _ in range(2):  # takroriy bosish nusxa qo'shmaydi
        response = await client.post("/documents/templates/defaults", headers=admin_headers)
        assert len(response.json()) == 5
    for template in response.json():
        assert docgen.to_pdf(template["body"]).startswith(b"%PDF")
        assert docgen.to_docx(template["body"]).startswith(b"PK")


def test_pdf_long_and_cyrillic():
    body = "# Заголовок\n" + "\n".join(["Ўзбек тили ____ **қалин** матн " * 12] * 60)
    assert docgen.to_pdf(body + "\nчап||ўнг").count(b"/Type /Page\n") >= 3
