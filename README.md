# Real-Time Chat

![tests](https://github.com/Shubhamraghav15/chat-app/actions/workflows/tests.yml/badge.svg)

One-to-one real-time messaging built on **Django Channels**, **Redis** and **PostgreSQL**, with a **React** front end. Users sign in with JWT, open a conversation, and messages arrive instantly over WebSockets, with unread notifications for conversations that are not open.

## Architecture

```
React (Vite)                     Django (ASGI, Daphne)
─────────────                    ──────────────────────────────────────────
REST  /api/auth/*        ───────▶ DRF + SimpleJWT: register, login, refresh
REST  /api/chat/*        ───────▶ contacts, last 50 messages of a conversation
WS    /ws/chat/<id>/     ───────▶ JwtAuthMiddleware ─▶ ChatConsumer
WS    /ws/notifications/ ───────▶ JwtAuthMiddleware ─▶ NotificationConsumer
                                         │
                                         ▼
                           Redis channel layer (fan-out between server processes)
                                         │
                                         ▼
                                PostgreSQL (users, messages)
```

**How a message flows**

1. The browser opens `ws/chat/<other_user_id>/?token=<access JWT>`. Browsers cannot send an `Authorization` header on a WebSocket, so `JwtAuthMiddleware` validates the token from the query string and attaches the user. Missing, malformed or expired tokens are refused.
2. `ChatConsumer` puts both users in the same group, `chat_<lowId>_<highId>`, so either side joining lands in one room.
3. On send, the message is saved to PostgreSQL, then broadcast through the Redis channel layer to the room. The sender is not echoed.
4. The receiver's `NotificationConsumer` gets a small event, which the UI uses to mark the conversation unread.

**Security decisions**

- The receiver is always taken from the URL the user is connected to, never from the message payload, so a tampered client cannot write into someone else's conversation (covered by a test).
- Messages are trimmed, empty messages are dropped, and length is capped at 2,000 characters.
- Access tokens are short-lived; the front end refreshes them with `/api/auth/token/refresh/`.
- Secrets and database credentials come from environment variables, never from code.

## Tech stack

**Backend:** Python 3.11, Django 5.2, Django REST Framework, SimpleJWT, Django Channels 4, Daphne, Redis (`channels_redis`), PostgreSQL
**Frontend:** React, Vite, Tailwind CSS, Flowbite, Framer Motion
**Quality:** 15 automated tests (REST + WebSocket) run on every push with GitHub Actions

## Run it locally

Requirements: Python 3.11, Node 18+, PostgreSQL and Redis running locally.

```bash
git clone https://github.com/Shubhamraghav15/chat-app.git
cd chat-app/backend

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # then set DJANGO_SECRET_KEY and your database password
python manage.py migrate
python manage.py runserver        # serves HTTP and WebSockets on :8000
```

In a second terminal:

```bash
cd chat-app/frontend
npm install
npm run dev
```

## Tests

The test settings use SQLite and an in-memory channel layer, so no PostgreSQL or Redis is needed:

```bash
cd backend
python manage.py test --settings=config.settings_test
```

Covered: registration and password hashing, login and token refresh, auth on message history, conversation isolation, WebSocket auth (no token, bad token, unknown user), real-time delivery, the tampered-receiver case, empty messages, and notifications.

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | none | Create an account |
| POST | `/api/auth/login/` | none | Get access and refresh tokens |
| POST | `/api/auth/token/refresh/` | refresh token | Get a new access token |
| GET | `/api/chat/contacts/` | access token | List users |
| GET | `/api/chat/messages/<user_id>/` | access token | Last 50 messages with that user |
| WS | `/ws/chat/<user_id>/?token=` | access token | Send and receive messages |
| WS | `/ws/notifications/?token=` | access token | Unread-message events |

## Roadmap

- Group conversations
- Typing indicators and read receipts
- Cursor pagination for older messages
- Docker Compose for one-command setup
