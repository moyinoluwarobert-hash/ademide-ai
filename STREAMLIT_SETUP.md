# ADEMIDE AI — Streamlit Community Cloud setup

The dashboard and paper worker use the same Supabase PostgreSQL account. Do not commit credentials to GitHub.

## Configure Streamlit Community Cloud secrets

Open the deployed ADEMIDE AI app → **Settings** → **Secrets** and add:

```toml
ADEMIDE_DATABASE_URL = "postgresql://postgres.PROJECT_REF:YOUR_DB_PASSWORD@YOUR_SESSION_POOLER_HOST:5432/postgres?sslmode=require"
ADEMIDE_ADMIN_USERNAME = "admin"
ADEMIDE_ADMIN_PASSWORD = "choose-a-long-unique-password"
```

Use the **Session pooler** connection string from Supabase (port 5432), not the transaction pooler. Replace the placeholders locally in the Streamlit Secrets editor. Never paste the real password into GitHub, source code, chat, or a public file.

The dashboard uses the server-side secret only. It does not expose database credentials to the browser.

## Safety notes

- Virtual starting balance remains $1,000 in the existing Supabase account.
- Dashboard reads the same persistent account, trades, and worker events as the worker.
- The dashboard pause/resume control updates the shared Supabase account.
- The GitHub Actions workflow runs every 15 minutes with new entries disabled. This is not continuous risk monitoring. Do not enable new entries until an always-on worker can check risk at the configured 60-second interval.
- No exchange API keys or real orders are used.
