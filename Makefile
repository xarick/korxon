# Korxon — asosiy buyruqlar. Ro'yxat: make help

SHELL := /bin/bash
.DEFAULT_GOAL := help

UV      := cd backend && uv run
COMPOSE := docker compose

##@ Boshlash

.PHONY: help
help: ## Buyruqlar ro'yxati
	@awk 'BEGIN {FS = ":.*##"} \
		/^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } \
		/^[a-zA-Z_-]+:.*##/ { printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

.PHONY: env
env: ## .env faylini .env.example'dan yaratish (mavjud bo'lsa tegmaydi)
	@if [ -f .env ]; then echo ".env allaqachon bor"; else cp .env.example .env && echo ".env yaratildi"; fi

.PHONY: install
install: ## Backend va frontend bog'liqliklarini o'rnatish
	cd backend && uv sync
	cd frontend && npm install

.PHONY: setup
setup: env install db-create migrate seed ## Birinchi marta (Docker'siz): .env, paketlar, baza, migratsiya, admin
	@echo -e "\n✔ Tayyor. Demo ma'lumot: make demo   ·   Ishga tushirish: make dev  →  http://localhost:5173"

##@ Ishlab chiqish (lokal, Docker'siz)

.PHONY: db-create
db-create: ## Lokal PostgreSQL'da .env'dagi foydalanuvchi va bazani yaratish (postgres paroli so'raladi)
	$(UV) python -m app.cli db-create

.PHONY: seed
seed: ## Tizim rollari + birinchi super admin (.env: ADMIN_EMAIL, ADMIN_PASSWORD)
	$(UV) python -m app.cli seed

.PHONY: dev
dev: ## Backend + frontend'ni birga ishga tushirish (Ctrl+C ikkalasini to'xtatadi)
	@trap 'kill 0' EXIT; \
	$(MAKE) --no-print-directory backend & \
	$(MAKE) --no-print-directory frontend & \
	wait

.PHONY: backend
backend: ## Faqat backend (http://localhost:8000/api/docs)
	$(UV) uvicorn app.main:app --reload --port 8000

.PHONY: frontend
frontend: ## Faqat frontend (http://localhost:5173)
	cd frontend && npm run dev

.PHONY: bot
bot: ## Telegram botni ishga tushirish (.env'da TELEGRAM_BOT_TOKEN kerak)
	$(UV) python -m app.bot

##@ Ma'lumotlar bazasi

.PHONY: migrate
migrate: ## Migratsiyalarni qo'llash
	$(UV) alembic upgrade head

.PHONY: migration
migration: ## Yangi migratsiya: make migration m="nima o'zgardi"
	@if [ -z "$(m)" ]; then echo 'Izoh kerak: make migration m="..."'; exit 1; fi
	$(UV) alembic revision --autogenerate -m "$(m)"

.PHONY: downgrade
downgrade: ## Oxirgi migratsiyani bekor qilish
	$(UV) alembic downgrade -1

.PHONY: demo
demo: ## Bazani tozalab, demo'ni boshidan yaratish (production'da ishlamaydi)
	$(UV) python -m app.cli seed-demo

.PHONY: superadmin
superadmin: ## Super admin hisobini yaratish
	$(UV) python -m app.cli create-superadmin

.PHONY: backup
backup: ## Baza + biriktirilgan fayllar zaxirasi → backups/korxon-<vaqt>.tar (pg_dump kerak)
	$(UV) python -m app.cli backup --dir ../backups

.PHONY: restore
restore: ## Zaxiradan tiklash: make restore f=backups/korxon-....tar (hozirgi ma'lumot almashtiriladi)
	@if [ -z "$(f)" ]; then echo 'Fayl kerak: make restore f=backups/korxon-....tar'; ls -1t backups/*.tar 2>/dev/null | head -5; exit 1; fi
	$(UV) python -m app.cli restore "$(abspath $(f))"

##@ Sifat

.PHONY: test
test: ## Backend testlari (<baza>_test bazasi avtomatik yaratiladi)
	$(UV) pytest

.PHONY: lint
lint: ## Ruff + ESLint
	$(UV) ruff check .
	$(UV) ruff format --check .
	cd frontend && npm run lint

.PHONY: format
format: ## Python kodini formatlash
	$(UV) ruff check --fix .
	$(UV) ruff format .

.PHONY: typecheck
typecheck: ## TypeScript tekshiruvi
	cd frontend && npm run typecheck

.PHONY: check
check: lint typecheck test ## Hamma tekshiruvlar (PR yuborishdan oldin)

.PHONY: build
build: ## Frontend production build
	cd frontend && npm run build

##@ Production (Docker)

.PHONY: up
up: ## Serverda butun tizimni Docker'da ishga tushirish (migratsiya va seed avtomatik)
	@if [ ! -f .env ]; then echo "Avval .env yarating (cp .env.example .env) va production qiymatlarini kiriting"; exit 1; fi
	$(COMPOSE) up -d --build --wait db backend frontend
	$(COMPOSE) up -d bot backup
	@echo -e "\n✔ Ishga tushdi: http://localhost:$${APP_PORT:-8080}"

.PHONY: down
down: ## Konteynerlarni to'xtatish (ma'lumotlar saqlanadi)
	$(COMPOSE) down

.PHONY: logs
logs: ## Loglarni kuzatish
	$(COMPOSE) logs -f --tail 100

.PHONY: ps
ps: ## Konteynerlar holati
	$(COMPOSE) ps -a

.PHONY: docker-demo
docker-demo: ## Docker ichida demo ma'lumot yaratish
	$(COMPOSE) exec backend python -m app.cli seed-demo

.PHONY: docker-superadmin
docker-superadmin: ## Docker ichida super admin yaratish
	$(COMPOSE) exec backend python -m app.cli create-superadmin

.PHONY: docker-backup
docker-backup: ## Docker: hozir zaxira nusxa olish (kunlik avtomatik ham olinadi) → backups/
	$(COMPOSE) run --rm --no-deps --entrypoint /scripts/backup.sh backup now

.PHONY: docker-restore
docker-restore: ## Docker: zaxiradan tiklash: make docker-restore f=backups/korxon-....tar
	@if [ -z "$(f)" ]; then echo 'Fayl kerak: make docker-restore f=backups/korxon-....tar'; ls -1t backups/*.tar 2>/dev/null | head -5; exit 1; fi
	@if [ ! -f "$(f)" ]; then echo "Fayl topilmadi: $(f)"; exit 1; fi
	@read -p "Serverdagi baza va fayllar $(notdir $(f)) holatiga qaytariladi. Davom etilsinmi? [ha/yo'q] " ans; [ "$$ans" = "ha" ] || { echo "Bekor qilindi."; exit 1; }
	$(COMPOSE) stop backend bot
	$(COMPOSE) run --rm --no-deps --entrypoint /scripts/restore.sh backup /backups/$(notdir $(f))
	$(COMPOSE) up -d backend bot

##@ Tozalash

.PHONY: clean
clean: ## Kesh va build fayllarini o'chirish
	find backend -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -prune -exec rm -r {} +
	rm -rf frontend/dist frontend/dev-dist

.PHONY: nuke
nuke: ## DIQQAT: konteynerlar va bazadagi BARCHA ma'lumotni o'chirish
	@read -p "Docker volume (baza) o'chadi. Davom etasizmi? [y/N] " ans; [ "$$ans" = "y" ]
	$(COMPOSE) down -v
