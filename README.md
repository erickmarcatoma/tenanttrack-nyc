# TenantTrack NYC

**Live app:** [tenanttrack-nyc.vercel.app](https://tenanttrack-nyc.vercel.app/)

A bilingual, mobile-first web app that shows NYC tenants the open HPD violations and 311 complaints in their building, flags repairs the landlord is legally late on, and helps them write a letter or ask an AI assistant what to do next. Built on NYC Open Data. No login.

![Home page: enter an NYC address to check your building](docs/screenshots/home.png)

## Screenshots

**Building report.** Overdue repairs come first, with the legal deadline and how many days late.

![Building report with one overdue repair, status counts, and open HPD violations](docs/screenshots/report.png)

**Letter to the landlord.** Overdue violations are pre-selected, and the letter can be edited, copied, downloaded, or printed.

![Letter page with the drafted letter and a form for the tenant's details](docs/screenshots/letter.png)

**Ask about your building.** An AI assistant that answers from the building's real records.

![Ask page with the assistant, example questions, and tips](docs/screenshots/ask.png)

**On a phone, in English and Spanish.** Installable as an app and readable offline.

![Building report in English and Spanish, and the Ask page, on a phone](docs/screenshots/phone.png)

_Screenshots use sample test data, not a real building._

## The problem

NYC renters living with unrepaired housing violations can't easily see what is open in their building, whether the landlord is past the legal repair deadline, or what to do next. The data is public, but it is split across 311 and HPD datasets, written in code-level language, and English-only in practice.

## What it does

1. **Look up a building.** Enter any NYC address, with no login required.
2. **See the report.** Open HPD violations, recent 311 complaints, and the landlord's record, in plain English or Spanish.
3. **Spot overdue repairs.** A rules engine flags every violation past its legal correction deadline, based on its class (A, B, C).
4. **Take action.** Write a letter to the landlord, or ask the AI assistant to explain a violation and what to do next, in English or Spanish.
5. **Stay updated.** Optional email alerts when a violation opens, closes, or becomes overdue, checked daily.
6. **Use it anywhere.** Installs to the home screen and shows recently viewed reports offline.

## Architecture

```
PWA frontend (HTMX, offline cache)
        │
        ▼
FastAPI backend
 ├── Data pipeline ──► NYC Open Data (311, HPD) + Geoclient
 ├── Rules engine      (deadlines by violation class)
 ├── AI agent ───────► LLM API (explain + draft, EN/ES)
 └── Alert job ──────► Email (daily GitHub Actions run)
        │
        ▼
Postgres (cache, alert subscriptions)
```

- **One AI agent, three tools:** `lookup_violations`, `check_deadlines`, `draft_letter`. Deadlines come from tested Python code, not from the LLM.
- **No accounts.** The only personal data kept is a contact for alerts, and users can delete it with one tap.

## Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI |
| Frontend | HTMX, server-rendered templates, PWA (service worker) |
| Database | Postgres (Neon), SQLAlchemy, Alembic |
| AI | Google Gemini with function calling |
| CI/CD | GitHub Actions: ruff, pytest (119 tests), required axe accessibility scan of 9 pages |
| Monitoring | JSON logs, Sentry, UptimeRobot on `/healthz` |
| Hosting | Vercel |

## Data sources

| Dataset | ID | Use |
| --- | --- | --- |
| [311 Service Requests](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9) | `erm2-nwe9` | Housing complaints per building |
| [HPD Housing Maintenance Code Violations](https://data.cityofnewyork.us/Housing-Development/Housing-Maintenance-Code-Violations/wvxf-dwi5) | `wvxf-dwi5` | Open violations, class, status |
| NYC Geoclient API | — | Address → BBL / BIN |

## Project structure

```
app/
  api/        routes: search, report, agent, alerts
  data/       NYC Open Data + Geoclient clients, cache, ETL
  rules/      violation deadlines and overdue logic
  agent/      AI agent, tools, prompts (en/es)
  alerts/     daily status diff + notifications
  db/         models and migrations
  templates/  HTMX pages
  static/     css, js, service worker, manifest
  i18n/       en.json, es.json
tests/        unit and integration tests, fixtures
docs/         PRD, architecture, runbook, privacy, accessibility audit, user research
```

## Getting started

```bash
git clone https://github.com/erickmarcatoma/tenanttrack-nyc.git
cd tenanttrack-nyc
cp .env.example .env          # add your keys (see the comments in the file)
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Run tests:

```bash
pytest
```

## Accessibility and privacy

- Targets **WCAG 2.1 AA**. See the [accessibility audit](docs/accessibility-audit.md): axe finds 0 issues on every page, keyboard, zoom, and text-spacing checks pass, and CI blocks any new violation.
- Built for low-end phones and slow connections: lightweight pages, offline support.
- No accounts and no tracking. Alerts store only an email and a building, with a one-click unsubscribe. See [docs/privacy.md](docs/privacy.md).

## What I learned

- **Keep the facts out of the LLM.** Repair deadlines come from tested Python code backed by HPD's rules, and the assistant calls that code as a tool. It explains the result but never calculates a date itself.
- **Check the rules against real data.** I hand-checked 15 real violations against the city's own correct-by dates before trusting the deadline logic ([docs/rules-sources.md](docs/rules-sources.md)).
- **Automated accessibility checks only see what you point them at.** CI was scanning only the home page. Scanning every page with test data, plus manual checks, found a focus outline and form borders that were too faint to see.
- **Write the research plan before the code.** The [user research guide](docs/user-research.md) sets privacy rules for interviews, such as no names or addresses, and keeps practice interviews clearly separate from real tenant feedback.
- **Make production problems easy to see.** The assistant once failed live because one environment variable was missing, while the page only said "unavailable". Now `/healthz` shows the deployed commit and which optional features are configured, and errors go to Sentry.

## Disclaimer

TenantTrack NYC is an independent project and is not affiliated with the City of New York, HPD, or 311. It explains public data and tenant rights, but it does not give legal advice. For legal help, contact a tenant legal-aid organization.

## License

MIT
