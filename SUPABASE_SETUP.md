# Storing past searches, accounts and the AI cache in Supabase (PostgreSQL)

The app keeps everything it saves in the Supabase database given by the environment
variable `DATABASE_URL`. There are no local JSON files any more.

Tables `past_searches`, `app_users` and `ai_cache` are created automatically the first
time the app reaches the database.

## Who gets saved
- Only logged-in users' searches are saved, and each user only sees their own.
- Guests can still search, but their searches are never saved.

## When the database cannot be reached
- At start-up the app shows: *Could not connect to the Supabase database (...). Logging in
  and past searches are unavailable until the database can be reached.*
- A logged-in search still shows its result, followed by an error: *This search was not
  saved to your past searches. Could not save the search to the Supabase database (...).*
- Opening past searches, logging in, registering and deleting show an error instead of
  pretending there is nothing saved.
- Nothing is written anywhere else. The app reconnects on its own once the database is back.

## Get the connection string
1. Create a project at supabase.com (note the database password you choose).
2. Click **Connect** at the top of the project, copy the **Transaction pooler** connection string.
3. Replace `[YOUR-PASSWORD]` in it with your database password.

**Direct connection (used for local development):** in the same **Connect** dialog choose **Direct connection**.
The URL looks like `postgresql://postgres:YOUR-PASSWORD@db.<project-ref>.supabase.co:5432/postgres`.
It is IPv6-only, so it works on IPv6 networks but not IPv4-only ones (some home/university Wi-Fi, Vercel).
On an IPv4-only network use the **Session pooler** string instead.

## Run locally (PowerShell)
```
pip install -r requirements.txt
$env:DATABASE_URL="postgresql://postgres:YOUR-PASSWORD@db.xxxx.supabase.co:5432/postgres"
py main.py cli
```
Check the data in Supabase: **Table Editor** > `past_searches` / `app_users`.

## Docker
Pass the URL when starting the container: `docker run -e DATABASE_URL=... homewise:latest`.

## Vercel
Project **Settings > Environment Variables**: add `DATABASE_URL` (and `GEMINI_API_KEY`), then redeploy.
Never commit the URL or password.

## Tests
The tests use an in-memory fake database (`tests/fake_db.py`), so they need no `DATABASE_URL`.
