"""Excel import / eksport."""

import io

from httpx import AsyncClient
from openpyxl import Workbook, load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.organization.models import Branch


def _xlsx(rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


async def _upload(client: AsyncClient, headers, content: bytes, dry_run: bool = False, lang="uz"):
    return await client.post(
        "/employees/import",
        files={"file": ("x.xlsx", content, "application/octet-stream")},
        data={"dry_run": str(dry_run).lower()},
        headers={**headers, "Accept-Language": lang},
    )


async def test_template_downloads(client: AsyncClient, admin_headers):
    response = await client.get("/employees/import/template", headers=admin_headers)
    assert response.status_code == 200
    wb = load_workbook(io.BytesIO(response.content))
    header = [c.value for c in wb.worksheets[0][1]]
    assert header[1] == "Familiya *"


async def test_import_creates_updates_and_reports_errors(
    client: AsyncClient, admin_headers, session: AsyncSession
):
    session.add(Branch(name_uz="Bosh ofis"))
    await session.commit()
    content = _xlsx(
        [
            [
                "Familiya",
                "Ism",
                "Tabel raqami",
                "Jinsi",
                "Tug'ilgan sana",
                "JSHSHIR",
                "Filial",
                "Bo'lim",
                "Lavozim",
                "Maosh",
            ],
            [
                "Karimov",
                "Aziz",
                "100",
                "Erkak",
                "15.03.1990",
                31503901234567,
                "Bosh ofis",
                "IT",
                "Dasturchi",
                "12 000 000",
            ],
            ["Saidova", "Malika", "101", "ayol", "1992-01-20", None, None, "IT", "Dasturchi", None],
            ["Xato", "Sana", None, None, "32.13.2000", None, None, None, None, None],
            ["Noma'lum", "Filial", None, None, None, None, "Yo'q filial", None, None, None],
            [None, "Familiyasiz", None, None, None, None, None, "Xato bo'lim", None, None],
            ["Bo'sh", "Bo'lim", None, None, None, None, None, "Yangi bo'lim", None, None],
        ]
    )

    dry = (await _upload(client, admin_headers, content, dry_run=True)).json()
    assert dry["dry_run"] is True and dry["created"] == 3 and dry["failed"] == 3
    assert (await client.get("/employees", headers=admin_headers)).json()["total"] == 0
    assert (await client.get("/departments", headers=admin_headers)).json() == []

    report = (await _upload(client, admin_headers, content)).json()
    assert report["created"] == 3 and report["failed"] == 3
    assert [e["row"] for e in report["errors"]] == [4, 5, 6]
    assert "sana noto'g'ri" in report["errors"][0]["message"]

    departments = {
        d["name_uz"] for d in (await client.get("/departments", headers=admin_headers)).json()
    }
    assert departments == {"IT", "Yangi bo'lim"}  # xato qatordagi bo'lim yaratilmagan

    employees = (await client.get("/employees?q=karimov", headers=admin_headers)).json()["items"]
    assert employees[0]["pinfl"] == "31503901234567"
    assert employees[0]["salary"] == "12000000.00"
    assert employees[0]["position"]["title_uz"] == "Dasturchi"

    # Qayta import: tabel raqami bo'yicha yangilanadi, bo'sh katakcha ma'lumotni o'chirmaydi
    update = _xlsx(
        [
            ["Tabel raqami", "Familiya", "Ism", "Telefon"],
            ["100", "Karimov", "Aziz", "+998001112233"],
        ]
    )
    second = (await _upload(client, admin_headers, update, lang="ru")).json()
    assert second["updated"] == 1 and second["created"] == 0
    refreshed = (await client.get(f"/employees/{employees[0]['id']}", headers=admin_headers)).json()
    assert refreshed["phone"] == "+998001112233"
    assert refreshed["pinfl"] == "31503901234567"


async def test_import_rejects_bad_file(client: AsyncClient, admin_headers):
    response = await _upload(client, admin_headers, b"not an excel file")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "import.invalid_file"

    no_required = await _upload(client, admin_headers, _xlsx([["Telefon"], ["123"]]))
    assert no_required.json()["detail"]["code"] == "import.missing_columns"


async def test_export_roundtrip(client: AsyncClient, admin_headers):
    await client.post(
        "/employees",
        json={
            "last_name": "Karimov",
            "first_name": "Aziz",
            "gender": "male",
            "birth_date": "1990-03-15",
        },
        headers=admin_headers,
    )
    response = await client.get(
        "/employees/export", headers={**admin_headers, "Accept-Language": "ru"}
    )
    assert response.status_code == 200
    ws = load_workbook(io.BytesIO(response.content)).worksheets[0]
    header = [c.value for c in ws[1]]
    row = dict(zip(header, [c.value for c in ws[2]], strict=False))
    assert row["Фамилия *"] == "Karimov"
    assert row["Пол"] == "Мужской"

    again = await _upload(client, admin_headers, response.content)
    assert again.json()["updated"] == 1 and again.json()["failed"] == 0
