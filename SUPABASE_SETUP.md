# Storing saved searches and the AI cache in Supabase (PostgreSQL)

The app keeps past searches and the AI cache in `data/results.json` and `data/ai_cache.json`.
When the environment variable `DATABASE_URL` is set, it stores them in the database instead.
If the database cannot be reached, the app shows a warning and uses the JSON files.

Tables `past_searches` and `ai_cache` are created automatically. The first time the app runs
against empty tables, existing JSON data is copied in.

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
Check the data in Supabase: **Table Editor** > `past_searches`.

## Vercel
Project **Settings > Environment Variables**: add `DATABASE_URL` (and `GEMINI_API_KEY`), then redeploy.
Never commit the URL or password.

## Without a database
Leave `DATABASE_URL` unset and everything works with the JSON files (tests, Docker and CI included).
