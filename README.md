# Subscription Automation SaaS

A cloud-based SaaS platform that sells subscriptions, automatically grants access to communities (Telegram, Discord, etc.), and removes users on expiry. Includes Razorpay payment integration, a Celery-based automation engine, and a full admin API.

---

## Project Status

**Phase: Backend scaffold complete — ready for wiring up credentials and first run.**

What is done:
- Full FastAPI backend with all core routes
- PostgreSQL models with SQLAlchemy 2.0 (async)
- Alembic migration setup
- Razorpay order creation + webhook + payment verification
- Telegram bot: auto invite link generation + user removal
- Email: SMTP and AWS SES support
- Celery workers: daily expiry job + 3-day renewal reminder
- Admin API: user management, subscription extension, revenue stats
- Docker Compose: db + redis + api + worker + beat scheduler

What is NOT done yet:
- Frontend (Next.js) — not started
- Telegram link flow (user linking their Telegram ID to their account)
- Recurring Razorpay subscription billing (currently one-off orders)
- Discord integration
- Tests

---

## Technology Stack

| Layer | Technology |
|---|---|
| API | Python FastAPI (async) |
| Database | PostgreSQL 16 via SQLAlchemy 2.0 + asyncpg |
| Migrations | Alembic |
| Cache & Queue | Redis 7 |
| Background Jobs | Celery 5 + Celery Beat |
| Auth | JWT (python-jose) + bcrypt (passlib) |
| Payment | Razorpay |
| Telegram | python-telegram-bot v21 |
| Email | SMTP (Gmail etc.) or AWS SES |
| Containers | Docker + Docker Compose |
| Future Frontend | React / Next.js + TailwindCSS |

---

## Repository Structure

```
subscription-saas/
├── docker-compose.yml          # Runs db, redis, api, worker, beat
├── .gitignore
├── README.md
└── backend/
    ├── Dockerfile
    ├── requirements.txt
    ├── alembic.ini
    ├── .env.example            # Copy to .env and fill in secrets
    ├── alembic/
    │   ├── env.py              # Alembic config — reads models automatically
    │   ├── script.py.mako      # Migration file template
    │   └── versions/           # Generated migration files go here
    └── app/
        ├── main.py             # FastAPI app factory + CORS middleware
        ├── core/
        │   ├── config.py       # All settings via pydantic-settings (.env)
        │   ├── database.py     # Async SQLAlchemy engine + session factory
        │   ├── security.py     # JWT create/decode, bcrypt hash/verify
        │   └── deps.py         # FastAPI dependencies: get_current_user, get_admin_user
        ├── models/
        │   ├── user.py         # User table (id, email, phone, telegram_user_id, is_admin)
        │   ├── plan.py         # Plan table (name, price, duration_days)
        │   ├── subscription.py # Subscription table + SubscriptionStatus enum
        │   ├── payment.py      # Payment table + PaymentStatus enum
        │   └── __init__.py     # Re-exports all models (needed by Alembic)
        ├── schemas/
        │   ├── auth.py         # RegisterRequest, LoginRequest, TokenResponse
        │   ├── plan.py         # PlanCreate, PlanUpdate, PlanResponse
        │   ├── payment.py      # CreateOrderRequest/Response, VerifyPaymentRequest
        │   └── subscription.py # SubscriptionResponse
        ├── services/
        │   ├── auth_service.py         # register_user(), authenticate_user()
        │   └── subscription_service.py # activate_subscription(), get_active_subscription()
        ├── integrations/
        │   ├── telegram.py         # invite_user(), remove_user(), send_message()
        │   ├── razorpay_client.py  # create_order(), verify_webhook_signature(), verify_payment_signature()
        │   └── email.py            # send_email() — dispatches to SMTP or SES
        ├── workers/
        │   ├── celery_app.py   # Celery instance + beat schedule (midnight expiry, 9am reminder)
        │   └── tasks.py        # expire_subscriptions, send_renewal_reminders, grant_access_task
        └── api/
            └── v1/
                ├── __init__.py     # Aggregates all routers under /api/v1
                ├── auth.py         # POST /auth/register, POST /auth/login
                ├── plans.py        # GET /plans, POST /plans (admin), PUT /plans/{id} (admin)
                ├── payments.py     # POST /payments/create-order, /verify, /webhook
                ├── subscriptions.py# GET /subscriptions/me
                └── admin.py        # GET /admin/users, /admin/subscriptions, /admin/stats
                                    # POST /admin/subscriptions/{id}/extend
                                    # PATCH /admin/users/{id}/toggle-active
```

---

## Database Schema

### users
| Column | Type | Notes |
|---|---|---|
| id | serial PK | |
| name | varchar(100) | |
| email | varchar(100) | unique, indexed |
| phone | varchar(20) | nullable |
| password_hash | text | bcrypt |
| telegram_user_id | varchar(50) | nullable, unique — link user to Telegram |
| is_active | boolean | default true |
| is_admin | boolean | default false — controls admin API access |
| created_at | timestamptz | server default now() |

### plans
| Column | Type | Notes |
|---|---|---|
| id | serial PK | |
| name | varchar(100) | e.g. "Monthly", "Quarterly" |
| description | text | nullable |
| duration_days | int | e.g. 30, 90, 365 |
| price | numeric(10,2) | INR |
| is_active | boolean | inactive plans hidden from public list |
| razorpay_plan_id | varchar(100) | nullable — for recurring billing |
| created_at | timestamptz | |

### subscriptions
| Column | Type | Notes |
|---|---|---|
| id | serial PK | |
| user_id | int FK → users | indexed |
| plan_id | int FK → plans | |
| start_date | timestamptz | |
| end_date | timestamptz | indexed — queried by expiry jobs |
| status | enum | active / expired / cancelled / pending |
| created_at | timestamptz | |

### payments
| Column | Type | Notes |
|---|---|---|
| id | serial PK | |
| user_id | int FK → users | indexed |
| subscription_id | int FK → subscriptions | nullable — set after activation |
| amount | numeric(10,2) | |
| currency | varchar(3) | default INR |
| payment_gateway | varchar(50) | default razorpay |
| razorpay_order_id | varchar(100) | unique |
| razorpay_payment_id | varchar(100) | unique, set after capture |
| status | enum | pending / captured / failed / refunded |
| created_at | timestamptz | |

---

## API Endpoints

All routes are prefixed `/api/v1`. Interactive docs at `http://localhost:8000/docs`.

### Auth
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /auth/register | None | Create account |
| POST | /auth/login | None | Returns JWT token |

### Plans
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | /plans | None | List active plans |
| POST | /plans | Admin | Create a plan |
| PUT | /plans/{id} | Admin | Update plan fields |

### Payments
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /payments/create-order | User | Creates Razorpay order, returns order_id + key_id |
| POST | /payments/verify | User | Verifies client-side signature, activates subscription |
| POST | /payments/webhook | None | Razorpay server webhook (HMAC verified) |

### Subscriptions
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | /subscriptions/me | User | All subscriptions for logged-in user |

### Admin
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | /admin/users | Admin | All users |
| PATCH | /admin/users/{id}/toggle-active | Admin | Suspend/unsuspend user |
| GET | /admin/subscriptions | Admin | All subscriptions (filter by ?status=active etc.) |
| POST | /admin/subscriptions/{id}/extend | Admin | Add days to a subscription (?days=30) |
| GET | /admin/stats | Admin | Active subs count, total revenue, total users |

---

## Automation Logic

### Payment → Subscription Activation (synchronous, API layer)
1. User calls `POST /payments/verify` with Razorpay signature
2. Signature verified with HMAC-SHA256 against `RAZORPAY_KEY_SECRET`
3. `activate_subscription()` creates Subscription row with status=active
4. Payment row updated to status=captured
5. Celery task `grant_access_task` fired asynchronously

### Grant Access (Celery task, async after payment)
- Looks up `user.telegram_user_id`
- Unbans user from the group (in case they were previously removed)
- Creates a single-use invite link via Telegram Bot API
- Sends the link to the user via DM

### Daily Expiry Job (Celery Beat, midnight IST)
- Queries all subscriptions where `end_date <= now AND status = active`
- Sets status = expired
- Removes user from Telegram group (bans them)
- Sends expiry email

### 3-Day Renewal Reminder (Celery Beat, 9am IST)
- Queries subscriptions expiring within 3 days with status = active
- Sends renewal reminder email

---

## Setup & Running

### Prerequisites
- Docker + Docker Compose
- Python 3.12+ (for local dev without Docker)

### First-time setup

```bash
# 1. Clone and enter project
cd d:\Git-Repos\subscription-saas

# 2. Create .env from example
copy backend\.env.example backend\.env
# Fill in: SECRET_KEY, RAZORPAY_*, TELEGRAM_BOT_TOKEN, SMTP_* or AWS SES

# 3. Start everything
docker compose up --build

# 4. In a separate terminal, run first migration
docker compose exec api alembic revision --autogenerate -m "init"
docker compose exec api alembic upgrade head

# 5. API docs
# http://localhost:8000/docs
```

### Local dev (without Docker for the app)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Start PostgreSQL and Redis via Docker only
docker compose up db redis -d

# Run API
uvicorn app.main:app --reload

# Run Celery worker (separate terminal)
celery -A app.workers.celery_app worker --loglevel=info

# Run Celery beat scheduler (separate terminal)
celery -A app.workers.celery_app beat --loglevel=info
```

### Make a user admin (one-time, via psql)

```sql
UPDATE users SET is_admin = true WHERE email = 'your@email.com';
```

---

## Environment Variables Reference

See [backend/.env.example](backend/.env.example) for the full list. Key ones:

| Variable | Description |
|---|---|
| `SECRET_KEY` | Long random string for JWT signing |
| `DATABASE_URL` | `postgresql+asyncpg://...` — for FastAPI async engine |
| `SYNC_DATABASE_URL` | `postgresql+psycopg2://...` — for Celery sync workers + Alembic |
| `REDIS_URL` | Celery broker + backend |
| `RAZORPAY_KEY_ID` | From Razorpay dashboard (test: `rzp_test_...`) |
| `RAZORPAY_KEY_SECRET` | From Razorpay dashboard |
| `RAZORPAY_WEBHOOK_SECRET` | Set in Razorpay webhook settings |
| `TELEGRAM_BOT_TOKEN` | From @BotFather |
| `TELEGRAM_GROUP_CHAT_ID` | Negative ID of the group/channel (e.g. `-1001234567890`) |
| `EMAIL_BACKEND` | `smtp` or `ses` |

---

## Telegram Setup Notes

1. Create a bot via @BotFather → get `TELEGRAM_BOT_TOKEN`
2. Add the bot to your premium group as **admin** with "Add Members" + "Ban Users" permissions
3. Get the group chat ID: add @userinfobot to the group, or use the Telegram API
4. To link a user's Telegram account: you need a `/link` bot command flow (not yet built) where the user sends their email/token to the bot and the backend stores their `telegram_user_id`

---

## Razorpay Integration Notes

**Current implementation: one-off orders** (user pays once, gets N days).

For recurring/auto-debit subscriptions (Razorpay Subscription API):
- Create a `razorpay_plan_id` per Plan via Razorpay dashboard or API
- Use `client.subscription.create()` instead of `client.order.create()`
- Webhook events: `subscription.activated`, `subscription.charged`, `subscription.cancelled`
- This requires updating [payments.py](backend/app/api/v1/payments.py) and [razorpay_client.py](backend/app/integrations/razorpay_client.py)

**Webhook URL** to register in Razorpay dashboard:
```
https://yourdomain.com/api/v1/payments/webhook
```
Events to enable: `payment.captured`, `payment.failed`

---

## What to Build Next (Ordered)

1. **Telegram link flow** — bot command `/link <email>` so users can connect their account; stores `telegram_user_id` in users table. Without this, Telegram automation doesn't trigger.

2. **First real migration** — run `alembic revision --autogenerate -m "init"` to generate the SQL for all 4 tables.

3. **Frontend (Next.js)** — plans page → Razorpay checkout → subscription status page. The backend API is fully ready to consume.

4. **Recurring billing** — upgrade Razorpay integration from one-off orders to Subscription API for auto-debit.

5. **Discord integration** — `discord.py` + OAuth for role assignment; similar pattern to Telegram.

6. **Tests** — `pytest` + `httpx AsyncClient` for API route tests; testcontainers for real DB.

---

## Key Design Decisions

- **Two database URLs**: `DATABASE_URL` uses `asyncpg` (async driver for FastAPI), `SYNC_DATABASE_URL` uses `psycopg2` (sync driver for Celery tasks which don't support asyncio well).
- **Webhook + verify both exist**: `/payments/verify` handles the normal happy-path (client verifies after Razorpay popup closes). `/payments/webhook` is a safety net for server-to-server confirmation. Both check HMAC signatures.
- **Celery tasks are sync**: Telegram calls inside tasks use `asyncio.run()` since Celery workers are synchronous by default. This is fine for low-to-medium volume.
- **Idempotency gap**: If the same webhook fires twice, the second call is a no-op because `payment.status == PENDING` check prevents double-activation. For full idempotency, add a unique constraint on `(razorpay_payment_id)`.
