# Class Accounting

A web app for the accounts of a teacher's weekly classes. So far it has sign-in, people with their roles, and classes. The terms are defined in [CONTEXT.md](CONTEXT.md).

This repository is public. Never commit real names, payments, spreadsheets, database dumps or passwords.

## Run it on your computer

Install [Node.js 22](https://nodejs.org/), [uv](https://docs.astral.sh/uv/getting-started/installation/) (it also installs Python) and [Docker Desktop](https://www.docker.com/products/docker-desktop/). Then, in the project folder:

```
npm install
npm run db:start
npm run db:migrate
npm run add-accountant "Your Name" you@example.com
npm run dev
```

Open http://localhost:5173 and choose "Sign in with Google". Until Google is set up, this opens a test page where you pick a registered person instead. The page exists only in the local server (`local_api.py`). The published app starts from `lambda_api.py`, and an automatic check fails if that ever imports the local server.

To use another Postgres instead of Docker, such as a Neon test database, set `DATABASE_URL` before the commands and skip `db:start`. In PowerShell:

```
$env:DATABASE_URL = "postgresql://..."
```

Use Neon's direct address for `db:migrate`, not the pooler address.

## Turn on real Google sign-in

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project.
2. Under **Google Auth Platform**, fill in the app name and contact address, and choose **External** as the audience. While the app is in testing, add each person who signs in as a test user.
3. Under **Clients**, create a client of type **Web application** with this authorized redirect URI: `http://localhost:5173/api/auth/callback`
4. Before `npm run dev`, set the client's values in the same terminal:

```
$env:GOOGLE_CLIENT_ID = "..."
$env:GOOGLE_CLIENT_SECRET = "..."
```

With these set, the test page is off. The secret must never be committed.

## How the code is arranged

`backend/src/class_accounting/` has four layers, and each may import only the ones before it:

| Layer | Contents |
| --- | --- |
| `domain` | Rules about people and classes, as immutable dataclasses |
| `application` | What the app can do, and the interfaces it needs |
| `adapters` | Postgres and Google |
| `entrypoints` | The JSON API, AWS Lambda, the local server and the command line |

`frontend/` is a React app that shows data and sends forms. Every rule is checked in Python.

## Change the database

1. Add a file to `backend/migrations/` with `-- migrate:up` and `-- migrate:down` parts.
2. Update the SQL in `backend/src/class_accounting/adapters/db/queries.py`. All SQL of the app lives there.
3. Run `npm run db:check`. It lints the migrations, runs them on a temporary database, rolls the last one back and forward, and checks every query against the result.
4. Run `npm run db:migrate`, which repeats those checks before it changes your database.

The temporary database is empty, so a migration that fails only on existing rows is not caught there. It is rolled back when it fails.

## Check the code

After changing a Python class that the API sends or receives, run `npm run types` to update the TypeScript types.

```
cd backend
uv run ruff format .
uv run ruff check .
uv run mypy
uv run lint-imports
uv run pytest
```

The tests need the local database server, and create their own temporary database on it. GitHub runs all of this on every pull request.
