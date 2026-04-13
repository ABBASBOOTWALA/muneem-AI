# Daily Business Report Generator

AI-powered daily business report generator for SME owners in India and the US. Connects to your business data (CSV, XLSX, Google Sheets), analyzes sales, inventory, payments, expenses, and tax compliance, then delivers a plain-English report via WhatsApp, Email, SMS, or Slack.

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- Node.js 22+

### Backend

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # Edit with your API keys
python scripts/seed_demo.py    # Optional: seed demo data
uvicorn app.main:app --reload
```

Backend runs at http://localhost:8000. API docs at http://localhost:8000/docs.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at http://localhost:5173 with API proxy to backend.

### Demo Login
After running `seed_demo.py`:
- Email: `demo@sharma.in`
- Password: `demo1234`

## Architecture

```
backend/
  app/
    api/            # FastAPI route handlers
    models/         # SQLAlchemy ORM models (12 tables)
    schemas/        # Pydantic request/response models
    services/
      analysis/     # 8 analysis modules
      ai/           # Claude API report generator
      delivery/     # Email, WhatsApp, SMS, Slack
      scheduler/    # APScheduler cron jobs
    core/           # Auth, locale, retry, exceptions
frontend/
  src/
    pages/          # 7 pages (Dashboard, Data Sources, Reports, etc.)
    components/     # Layout, UI components
    api/            # Axios client
docker/             # Dockerfiles, compose, nginx
```

## Features

### Data Sources
- CSV/XLSX file upload with auto-parsing
- Google Sheets live connection (OAuth2)
- AI-assisted column mapping with fuzzy matching
- Support for Indian (DD/MM/YYYY, lakhs/crores) and US (MM/DD/YYYY) formats

### Analysis Modules (8)
1. **Sales Summary** - revenue, top products, trends, AOV
2. **Orders & Fulfillment** - order status, fulfillment rate
3. **Inventory Alerts** - zero/low stock, reorder suggestions
4. **Payments & Receivables** - aging buckets, overdue alerts
5. **Expenses & Payables** - category breakdown, spike detection
6. **Cash Flow** - inflows/outflows, 7/14/30-day projections
7. **Tax & Compliance** - India: GST/TDS deadlines; US: quarterly tax, 1099
8. **Custom KPIs** - user-defined formulas

### AI Report Generation
- Claude API with prompt caching for cost efficiency
- Natural language summaries with verdict, highlights, alerts, trends
- Fallback template when API unavailable

### Delivery Channels
- **Email** - SendGrid with responsive HTML template
- **WhatsApp** - Twilio with message formatting
- **SMS** - Twilio with smart truncation
- **Slack** - Block Kit rich formatting

### Scheduling
- Cron-based scheduling (daily, weekly, monthly)
- Timezone-aware (IST, ET, CT, MT, PT)
- Run-now for on-demand reports

## API Keys

Set in `.env`:
- `ANTHROPIC_API_KEY` - Claude AI reports
- `SENDGRID_API_KEY` - Email delivery
- `TWILIO_ACCOUNT_SID` + `TWILIO_AUTH_TOKEN` - WhatsApp/SMS
- `GOOGLE_CLIENT_ID` + `GOOGLE_CLIENT_SECRET` - Google Sheets

All features work without API keys (fallback reports, delivery logged but not sent).

## Testing

```bash
cd backend
source .venv/Scripts/activate
pytest -v
```

## Docker Deployment

```bash
cd docker
docker-compose up --build
```

Runs: backend (8000), frontend (80), PostgreSQL (5432).

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, FastAPI, SQLAlchemy, Alembic |
| Database | SQLite (dev), PostgreSQL (prod) |
| AI | Claude API (Anthropic) |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS |
| Delivery | SendGrid, Twilio, Slack SDK |
| Scheduler | APScheduler (dev), Celery (prod) |
