# TableTrust: Restaurant Reputation Analyzer

A Flask web app that helps restaurant owners track their Google ratings over time. Search for a restaurant, start tracking it, and the app shows:

- Average rating and total review count
- Review counts by star rating (1 to 5)
- A sample positive and a sample negative review
- A **Declining / Stable / Improving** flag based on recent ratings
- Monthly rating changes
- CSV export of saved reviews

**Business problem:** Owners often notice a rating slide only after it has cost them customers. TableTrust gives an early warning.

## Important note about the data
The Google Places API returns the overall rating, the total review count, and **up to 5 reviews per request**. It does not provide a full star breakdown or rating history. TableTrust therefore saves a snapshot and the newest reviews to SQLite every time you press **Refresh**. Star counts, trends, and monthly changes grow more accurate the longer a restaurant is tracked.

## Tech stack
Python 3.10+, Flask, Jinja2, HTML, CSS, JavaScript, SQLite, Google Places API (New).

## Setup (Visual Studio Code)
1. Open this folder in VS Code and open a terminal (Terminal > New Terminal).
2. Create and activate a virtual environment:
   - Windows: `python -m venv .venv` then `.venv\Scripts\activate`
   - Mac/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
3. Install dependencies: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and fill in your values (see below).
5. Run: `python app.py`, then open http://127.0.0.1:5000

## Getting a Google Places API key
1. Go to https://console.cloud.google.com and create a project.
2. Enable **Places API (New)**. Billing must be enabled, but there is a free monthly usage allowance.
3. Create an API key under Credentials and restrict it to Places API (New).

## Environment variables
| Variable | Purpose |
|---|---|
| `GOOGLE_PLACES_API_KEY` | Your Google Places API key |
| `FLASK_SECRET_KEY` | Long random string used to sign sessions and CSRF tokens |
| `DATABASE_PATH` | Optional. SQLite file location (default `reputation.db`) |

Generate a secret key with: `python -c "import secrets; print(secrets.token_hex(32))"`

## Project structure
```
app.py            Flask routes, validation, CSRF (application tier)
analytics.py      Business logic: star counts, trend detection, monthly changes
places_client.py  Google Places integration (server-side only)
db.py             SQLite schema and queries (data tier)
templates/        Jinja pages with shared base.html (presentation tier)
static/           CSS and JavaScript
```

## Architecture
```mermaid
flowchart LR
    B[Browser: HTML, CSS, JS] -->|HTTP POST/GET| F[Flask routes in app.py]
    F --> A[analytics.py]
    F --> D[(SQLite via db.py)]
    F --> P[places_client.py]
    P -->|HTTPS + API key from env| G[Google Places API]
    G --> P
    D --> A
    A --> F
    F -->|Rendered Jinja page| B
```

## Requirements checklist
**Presentation tier**
- [x] Jinja templates with shared `base.html`
- [x] Custom CSS with consistent colors and typography
- [x] JavaScript: client-side search validation, confirm dialogs, loading states
- [x] Responsive on phone and computer

**Application tier**
- [x] Flask app with more than 3 routes, several accept POST
- [x] Business logic in Python (`analytics.py`)
- [x] Input validation and friendly error handling

**Data tier**
- [x] SQLite (create, read, update, delete) **(bonus)**

**Configuration and security**
- [x] Secrets loaded from environment variables
- [x] `.env` in `.gitignore`, never committed
- [x] `.env.example` provided
- [x] No external calls from JavaScript

**Integration**
- [x] Google Places API **(bonus)**; also CSV export

**Repository and docs**
- [x] New repository, README included

## Before you push to GitHub
Run `git status` and confirm `.env` and `reputation.db` are not listed. If a key was ever committed, delete it in Google Cloud and create a new one.
