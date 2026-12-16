# Interview Prep

A full-stack web app that prepares you for a specific job interview. Upload your CV and paste a job post: an AI agent researches the company, writes questions for that role, runs a mock interview, and scores and explains every answer.

**Stack:** React 19 + TypeScript (Vite) · Django 5 + Django REST Framework · PostgreSQL · LangGraph + Gemini · Docker Compose · nginx · GitHub Actions

It is free to run: each user saves **their own** AI key, so AI usage is billed to the user's account (Gemini has a free tier). Without a key, a clearly labelled demo mode simulates the AI so anyone can try the whole flow.

## Architecture

```mermaid
flowchart LR
    Browser -->|HTTP| Nginx
    subgraph Docker Compose
      Nginx[nginx: React build + reverse proxy] -->|/api /admin| Django[Django + DRF + gunicorn]
      Django --> DB[(PostgreSQL)]
    end
    Django -->|user's own API key| LLM[Gemini]
```

The browser only talks to nginx (one origin), which serves the React app and forwards `/api` to Django. That is why cookies and CSRF protection work without any CORS setup.

The AI part is a LangGraph state graph (`backend/prep/services/graph.py`):

```mermaid
flowchart LR
    S([Start]) --> R[research_company: Gemini + Google Search]
    R -->|interviewer given| I[research_interviewer]
    R -->|otherwise| Q[generate_questions]
    I --> Q --> E([Questions saved])
```

Research is best-effort: if it fails, the interview still works. Questions are generated from the job post, your CV and the research. The interview loop itself is one HTTP request per answer.

## Run it locally (Docker)

You need Docker Desktop. From this folder:

```bash
cp .env.example .env          # Windows (cmd/PowerShell): copy .env.example .env
docker compose up --build
```

Open **http://localhost:3000**, create an account and start. Settings is where you add your AI key (https://aistudio.google.com/apikey for a free Gemini key) and press *Test connection*.

**Admin user.** There is no default admin (that would be a security hole). Create one yourself:

```bash
docker compose exec backend python manage.py createsuperuser
```

Then open http://localhost:3000/admin/.

Other commands:

```bash
docker compose exec backend python manage.py test     # backend tests
docker compose logs -f backend                        # logs
docker compose down                                   # stop (add -v to also delete the database)
```

## Develop without Docker

Backend (uses SQLite when `DB_HOST` is not set):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DEBUG=1                                        # Windows PowerShell: $env:DEBUG=1
python manage.py migrate && python manage.py createcachetable
python manage.py runserver                            # http://localhost:8000
```

Frontend (in another terminal):

```bash
cd frontend
npm install
npm run dev                                           # http://localhost:5173, proxies /api to port 8000
```

## Tests

| What | Command | Count |
|---|---|---|
| Backend (API, auth, CSRF, throttling, encryption, agent graph, CV parsing) | `cd backend && python manage.py test` | 59 |
| Frontend (API client, pages, XSS safety) | `cd frontend && npm test` | 18 |
| Type check + production build | `cd frontend && npm run build` | |

GitHub Actions (`.github/workflows/ci.yml`) runs all of this on every push, against a real PostgreSQL, and builds both Docker images.

## Security design

- **Sessions, not tokens in JavaScript.** Login uses an HttpOnly, SameSite=Lax session cookie (also `Secure` behind HTTPS). Nothing sensitive is kept in localStorage.
- **CSRF protection on every write**, including login and register (prevents login CSRF). The React client sends `X-CSRFToken` and recovers if it expired.
- **API keys are encrypted at rest** (Fernet), never returned by the API, redacted from error logs, and rotatable (`ENCRYPTION_KEY=new,old`). Production refuses to start without a strong secret key and an encryption key.
- **Brute-force protection:** login/register are rate limited per IP and per username; AI-spending endpoints are limited per user (`LLM_RATE`), plus a daily cap on interviews. Rate limits use a shared database cache, so they hold across workers.
- **No account enumeration on login** (same message for unknown user and wrong password). Passwords are hashed (PBKDF2) and must be 10+ characters, not common, not numeric-only.
- **Authorization:** every interview query is filtered by the logged-in user, so other people's data returns 404. Future interview questions are never sent to the browser.
- **XSS:** React escapes all content; nothing uses `dangerouslySetInnerHTML`. nginx adds a strict Content-Security-Policy (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, a referrer policy, and HSTS over HTTPS.
- **Uploads:** type, size (5 MB) and PDF signature are checked; files are read in memory, never written to disk; only the extracted text is stored.
- **Prompt injection:** CV, job post, web results and answers are wrapped in tags and declared untrusted to the model. The model has no tools that can act on the system.
- **Race conditions:** answering the same question from two tabs is detected under a row lock (409).
- **Containers:** backend and frontend run as non-root; the database is not published to the host; images contain no secrets (`.env` is ignored by Git and Docker).
- **Privacy:** users can delete an interview or their whole account (password required), which removes the key, CV text and all answers.

No software can honestly be called "unhackable", and this project has not had a third-party security audit. The measures above cover the common web risks (OWASP Top 10). Before a wide public launch, keep dependencies updated, back up the database and `.env`, and review the "Production checklist".

## Production checklist

1. `python scripts/generate_env.py --production`, then set `DOMAIN`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS=https://<domain>`, `BEHIND_HTTPS_PROXY=1`, `NUM_PROXIES=2`.
2. `docker compose -f docker-compose.prod.yml up -d --build` (Caddy obtains the HTTPS certificate automatically; ports 80 and 443 must be open).
3. Back up `.env` (especially `ENCRYPTION_KEY`) and the database: `docker compose exec db pg_dump -U interviewprep interviewprep > backup.sql`.
4. Create the admin user with `createsuperuser` and use a long password. Optionally block `/admin/` at your firewall or proxy except from your own IP.
5. Run `docker compose pull && docker compose up -d --build` regularly to get security updates, and keep `requirements.txt` / `package-lock.json` updated.

Oracle Cloud Always Free ARM machines work: every image used here has an ARM build.

## API overview

All endpoints are under `/api` and return JSON. Errors look like `{"detail": "...", "fields": {"field": ["..."]}}`.

| Method and path | Purpose |
|---|---|
| `GET /auth/me/` | Current user (or null) and CSRF cookie |
| `POST /auth/register/`, `/auth/login/`, `/auth/logout/` | Accounts |
| `GET, PATCH /auth/settings/` | Provider, model, API key (write-only) |
| `POST /auth/settings/test-key/` | Check that the saved key works |
| `POST /auth/delete-account/` | Delete account and data (password required) |
| `GET, POST /interviews/` | List, or create (multipart: job post + CV file or text) |
| `GET, DELETE /interviews/{id}/` | Read or delete one interview |
| `POST /interviews/{id}/answer/` | Answer the current question, returns feedback |
| `POST /interviews/{id}/finish/` | Generate the final report |
| `GET /health/` | Health check (verifies the database) |

## Project layout

```
backend/    Django project: config/, accounts/ (auth, encrypted keys), prep/ (interviews, services/ with the LangGraph agent)
frontend/   React + TypeScript app (src/pages, src/components, src/api) and the nginx config
docker-compose.yml          local run        docker-compose.prod.yml + Caddyfile   server with HTTPS
.github/workflows/ci.yml    tests and builds
```

## Notes and limits

- **Interview length:** 5, 10, 15, 20, 25, 30, 40 or 50 questions (`QUESTION_COUNTS` in `backend/prep/serializers.py`, and the matching list in `frontend/src/pages/NewInterview.tsx`). Each answer is one AI call, so a 50-question session needs about 52 calls; the default `LLM_RATE` is `120/hour` to allow it.
- **Models:** defaults come from `.env` (`GEMINI_MODEL`). Model names change over time: if a provider says it doesn't know the model, type a current name in Settings.
- **Web research** works with Gemini only (Google Search grounding) and counts against the user's Gemini quota. If it fails, the interview continues without it. Research text is AI-written: verify important facts.
- **No email features** (password reset, verification) on purpose, to keep the project simple. A forgotten password needs an admin to reset it.
- After rebuilding only the backend, run `docker compose restart frontend` so nginx picks up the new container address.

## Troubleshooting

- *Port 3000 already in use*: change `"3000:8080"` in `docker-compose.yml`.

### Sign-up fails with "We couldn't create your account" (or "username already taken" on a new name)

The backend log shows the real reason (`docker compose logs backend`). A common one is a leftover database from an
older version of the project, for example `null value in column "email_verified" ... violates not-null constraint`.
Migration `accounts/0003_drop_stray_email_verified` removes that column automatically when the backend starts, so
`docker compose up --build` is enough. To start completely clean instead (this deletes ALL local data):
`docker compose down -v && docker compose up --build`.
- *"The AI provider rejected your API key"*: check the key and provider in Settings, then press Test connection.
- *CSRF errors or login loops behind HTTPS*: check `CSRF_TRUSTED_ORIGINS` and `BEHIND_HTTPS_PROXY`.
- *Saved API keys stopped working*: `ENCRYPTION_KEY` (or `DJANGO_SECRET_KEY` if it was empty) changed. Users must save their key again.
