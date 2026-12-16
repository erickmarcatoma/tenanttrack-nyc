# TenantTrack NYC: Day-by-Day Plan

Solo hobby build. **1 day = one work session of about 2 hours.** At 5 sessions a week, the plan takes about **8 weeks** (40 days). Skipped a day? Just continue with the next unchecked one.

**How to use this plan**

1. Find the first unchecked day below. That's today's work.
2. Switch to its branch: `git checkout <branch> && git merge main`
3. Tick the boxes as you go. End each day with a commit and push.
4. On the branch's last day, open a PR, wait for green CI, merge, and delete the branch.

## Progress

**Days done: 24 of 40** · Current: **Day 25** (`feat/alerts` code is in review; next: set up the database and email provider) · Also open: **Day 8** (send tenant outreach), **Days 31–33** (`feat/offline-pwa` in review; needs a phone install check)

| Branch | Days | Status |
| --- | --- | --- |
| `feat/rules-verify` | 1–4 | ✅ Merged and deleted |
| `chore/deploy` | 5–7 | ✅ Merged and deleted |
| `docs/research-and-audit` | 8 | 🟡 Guide and practice interviews done; outreach not sent |
| `feat/observability` | 9–11 | ✅ Merged and deleted |
| `feat/ai-agent` | 12–19 | ✅ Merged and deleted |
| `feat/chat-ui` | 20–24 | ✅ Merged |
| `feat/alerts` | 25–30 | 🟡 Code and tests done; needs Postgres, SMTP, and Actions secrets |
| `feat/offline-pwa` | 31–33 | 🟡 Code and tests done; needs phone install check and Lighthouse on the preview |
| `docs/research-and-audit` | 34–40 | 🟡 Audit done except phone screen reader checks; interviews not started |

Already done on `main`: project scaffold, search page, building report, letter page, rules engine (with draft deadlines), CI, and docs templates.

## Overview

| Week | Days | Branch | Result |
| --- | --- | --- | --- |
| 1 | 1–4 | `feat/rules-verify` | Correct, sourced repair deadlines |
| 1–2 | 5–7 | `chore/deploy` | Live public URL |
| 2 | 8 | `docs/research-and-audit` | Interview recruiting started |
| 2–3 | 9–11 | `feat/observability` | Logs, errors, and uptime monitoring |
| 3–4 | 12–19 | `feat/ai-agent` | Working AI agent with 3 tools |
| 5 | 20–24 | `feat/chat-ui` | ✅ Chat screen in the app |
| 6 | 25–30 | `feat/alerts` | Email alerts on status changes |
| 7 | 31–33 | `feat/offline-pwa` | Installable, works offline |
| 7–8 | 34–40 | `docs/research-and-audit` | 5 interviews, accessibility audit, launch |

---

## Week 1: `feat/rules-verify`

**Day 1: Research the rules**
- [x] Find HPD's official correction periods for class A, B, and C violations
- [x] Note special cases (lead paint, window guards, heat, mold) and their periods
- [x] Save source links in `docs/rules-sources.md`

**Day 2: Update the rules engine**
- [x] Update `CORRECTION_DAYS` in `app/rules/deadlines.py` and add a source comment
- [x] Add special-case handling if any differ from the class default
- [x] Add a test for each special case in `tests/test_rules.py`

**Day 3: Check against real data**
- [x] Get an Open Data app token and a Geoclient key, then put them in `.env`
- [x] Run the app locally and look up 3 real buildings
- [x] Hand-check 15 violations: does the app's status match the dataset's correct-by date?
- [x] Write the results as a table in `docs/rules-sources.md`

**Day 4: Fix and merge**
- [x] Check Day 3 results for mismatches (none found)
- [x] Check the rules coverage: `pytest --cov=app/rules` (target ≥ 90%; achieved 100%)
- [x] Fix Class C keyword matching to use whole words (e.g. "decorate" ≠ "rat")
- [x] Open a PR → green CI → merge ([PR #1](https://github.com/erickmarcatoma/tenanttrack-nyc/pull/1))
- [x] Delete the `feat/rules-verify` branch

✅ **Done when:** deadlines match HPD's rules and are backed by sources.

---

## Weeks 1–2: `chore/deploy`

**Day 5: Choose hosting and deploy**
- [x] Deploy to Vercel: https://tenanttrack-nyc.vercel.app/
- [x] Add `NYC_OPEN_DATA_APP_TOKEN` and `GEOCLIENT_API_KEY` to Vercel Production and redeploy

**Day 6: Make it reliable**
- [x] Health check: `/healthz` exists (Vercel has no health-check setting; the uptime monitor on Day 10 will ping it)
- [x] Auto-deploy when `main` changes (on by default with Vercel's GitHub integration)
- [x] Test on your phone over mobile data: search → report → letter

**Day 7: Document and merge**
- [x] Add the live URL to the top of `README.md`
- [x] Update `docs/runbook.md` with the real deploy and rollback steps
- [x] PR → green CI → merge ([PR #2](https://github.com/erickmarcatoma/tenanttrack-nyc/pull/2))
- [ ] Delete the `chore/deploy` branch

✅ **Done when:** a public link works on your phone.

---

## Week 2: `docs/research-and-audit` (part 1)

**Day 8: Start recruiting early**
- [x] List 5–10 tenant associations, legal-aid clinics, or community groups
- [ ] Send a short message asking for 5 tenants for 30-minute interviews
- [x] Finalize the interview guide in `docs/user-research.md`
- [x] Run five clearly labeled synthetic practice interviews; do not count as tenant research
- [x] Commit and push (don't merge yet; you'll come back to this branch)

✅ **Done when:** outreach is sent.

---

## Weeks 2–3: `feat/observability`

**Day 9: Structured logging**
- [x] Switch to JSON logs (one line per request: path, status, duration)
- [x] Log Open Data and Geoclient errors with the dataset name and status code

**Day 10: Error tracking and uptime**
- [x] Add optional Sentry error monitoring with sensitive request data removed
- [x] Set `SENTRY_DSN` in the host and verify a local test event appears
- [x] Add an UptimeRobot monitor for `/healthz` every 5 minutes and confirm a test notification

**Day 11: Document and merge**
- [x] Add an "Alerts and dashboards" section to `docs/runbook.md`
- [x] After deployment, verify a production Sentry test event appears
- [x] Open a PR; merge after required CI checks pass ([PR #3](https://github.com/erickmarcatoma/tenanttrack-nyc/pull/3))
- [ ] Delete the branch after merge

✅ **Done when:** you'd hear about an outage before a user tells you.

---

## Weeks 3–4: `feat/ai-agent`

**Day 12: Pick the LLM**
- [x] Choose the Gemini API with function-calling support
- [x] Set `LLM_MODEL=gemini-3.5-flash-lite` in `.env.example` and document local/host setup
- [x] Configure the Gemini `LLM_API_KEY` and `LLM_MODEL` locally and in Vercel
- [x] Make one simple Gemini API call with `py -m app.llm_smoke_test` to confirm credentials work

**Day 13: Tool definitions**
- [x] Write Gemini function declarations for `lookup_violations`, `check_deadlines`, and `draft_letter`
- [x] Make `check_deadlines` accept a BIN (fetch, then evaluate)

**Day 14: The agent loop**
- [x] Build the loop in `app/agent/agent.py`: send a message, run the tool calls, send the results, repeat (max 6 steps)
- [x] Log each tool call

**Day 15: Connect the endpoint**
- [x] Make `POST /agent/ask` return an answer through the agent loop
- [x] Test: "What's overdue in my building?" and "What does Class C mean?"

**Day 16: Spanish**
- [x] Test the same questions with `lang=es`
- [x] Review `prompts/es.md`; no wording changes were needed

**Day 17: Guardrails**
- [x] The agent never states a date the tools didn't return
- [x] It refuses common legal-advice requests and points to legal aid and 311
- [x] It uses HPD's class names exactly

**Day 18: Tests**
- [x] Mock Gemini and test the tool-calling loop
- [x] Test the max-steps limit and errors (missing key, Gemini timeout)

**Day 19: Merge**
- [x] Update `docs/architecture.md` with the agent flow
- [x] PR → merge → delete the branch ([PR #4](https://github.com/erickmarcatoma/tenanttrack-nyc/pull/4))

✅ **Done when:** the agent answers correctly in English and Spanish using only tool data.

---

## Week 5: `feat/chat-ui`

**Day 20: Chat page**
- [x] Fix the CI accessibility check: install a matching ChromeDriver (`nanasess/setup-chromedriver@v2`) and pass `--chromedriver-path` to axe
- [x] Add a `chat.html` template: message list, input box, send button
- [x] Add a route `GET /building/{bin}/chat`

**Day 21: Make it work with HTMX**
- [x] Send messages with HTMX and add the reply to the list without a page reload (also works without JavaScript as a normal form post)
- [x] Show a "thinking…" state while waiting
- [x] Show a friendly message (not an error page) when the assistant times out or is unavailable

**Day 22: Chat button**
- [x] Add a floating chat button on the report page (bottom right)
- [x] Add "Ask about this" on each violation card to open chat with that violation

**Day 23: Accessibility**
- [x] New messages are announced to screen readers (`aria-live`)
- [x] Keyboard-only test: open chat, type, send, close (manual)
- [x] Check contrast and 44px tap targets

**Day 24: Merge**
- [x] Add tests for the chat route
- [x] Phone test on the Vercel preview link for the PR (manual)
- [x] PR → merge → delete the branch ([PR #5](https://github.com/erickmarcatoma/tenanttrack-nyc/pull/5))

✅ **Done when:** a tenant can ask a question from the report page on their phone.

---

## Week 6: `feat/alerts`

**Day 25: Database**
- [ ] Add a Postgres database in the host and set `DATABASE_URL`
- [x] Set up Alembic and create the first migration from `app/db/models.py`

**Day 26: Subscribe and unsubscribe**
- [x] Build `POST /alerts/subscribe` (email only for now)
- [x] Build `GET /alerts/unsubscribe/{token}` so it **deletes** the contact
- [x] Add a sign-up form on the report page

**Day 27: Daily job**
- [x] `app/alerts/job.py`: load subscriptions, fetch current status, run `diff()`, save snapshots
- [ ] Run it locally against a test building

**Day 28: Send emails**
- [ ] Pick an email provider and set `SMTP_URL`
- [x] Write simple English and Spanish email templates with an unsubscribe link

**Day 29: Schedule it**
- [ ] Add secrets to GitHub Actions and run `alerts-cron.yml` manually
- [ ] Confirm that you receive a real email

**Day 30: Merge**
- [x] Add tests for subscribe, unsubscribe deletion, and the job
- [x] Update `docs/privacy.md` if anything changed
- [ ] PR → merge → delete the branch

✅ **Done when:** you get an email when a test building's violation changes.

---

## Week 7: `feat/offline-pwa`

**Day 31: Installable app**
- [x] Create app icons (192px, 512px, maskable 512px, and a 180px Apple touch icon) and add them to `manifest.json`
- [ ] Check that "Add to Home Screen" works on Android and iPhone (manual, on the Vercel preview)

**Day 32: Offline**
- [x] Recently viewed reports open with no connection (last 10 saved; `/offline` lists them)
- [x] Show a small "You're offline: showing saved data" note (with the saved time, English and Spanish)

**Day 33: Performance and merge**
- [ ] Run Lighthouse (mobile, slow 4G): target ≥ 90 performance and < 3 s for the report (local run with stubbed data: 100, report LCP 1.4 s; re-run on the Vercel preview)
- [x] Fix the biggest issues: self-host htmx (no third-party script), gzip responses
- [ ] PR → merge → delete the branch

✅ **Done when:** the app installs, opens offline, and scores ≥ 90.

---

## Weeks 7–8: `docs/research-and-audit` (part 2)

**Day 34: Interviews 1–2**
- [ ] Run 2 interviews using the live app
- [ ] Fill in the interview table the same day

**Day 35: Interviews 3–5**
- [ ] Run 3 more interviews
- [ ] Note quotes and pain points

**Day 36: Findings**
- [ ] Write the top 3–5 findings in `docs/user-research.md`
- [ ] List product changes and pick the 2 most important

**Day 37: Act on the research**
- [ ] Make the top 2 changes (on a small `fix/` branch if they're code)

**Day 38: Accessibility audit**
- [x] Make the axe check in CI required (remove `continue-on-error`); it now scans 9 page states with fixture data
- [x] Run keyboard, 200% zoom/reflow, and text-spacing checks
- [ ] Run VoiceOver and TalkBack checks on a phone
- [x] Fill in `docs/accessibility-audit.md`

**Day 39: Fix audit issues**
- [x] Fix every critical or serious issue (focus ring and field border contrast)
- [x] Re-run the checks and mark them fixed

**Day 40: Launch**
- [x] Update the README with screenshots, the live link, and what you learned
- [ ] Merge the branch and delete it
- [ ] Share the link on LinkedIn and in your job application 🎉

✅ **Done when:** you've run 5 interviews, the audit is published, and the README is ready for recruiters.

---

## If you fall behind

Cut in this order and keep everything else:

1. Spanish emails in alerts (send English only)
2. The whole `feat/alerts` branch
3. Performance work beyond a score of 80

**Never cut** the rules engine, the AI agent, or the tenant interviews. They match the JD most closely.

## Success metrics

| Goal | Metric | Target |
| --- | --- | --- |
| Understandable data | Testers explain their violations correctly | 4 of 5 |
| Act on overdue repairs | Draft rate on reports with overdue items | ≥ 30% |
| Bilingual parity | Task completion gap, ES vs EN | ≤ 5 points |
| Low-end performance | Lighthouse mobile, slow 4G | ≥ 90; report < 3 s |
| Accessibility | axe critical or serious issues | 0 |
| Correct deadlines | Hand-checked sample of violations | 100% |

## Risks

| Risk | Mitigation |
| --- | --- |
| Open Data rate limits or outages | Cache responses, use an app token, show the last-updated time |
| The LLM states wrong deadlines | Deadlines come only from the rules engine tool |
| Hard to recruit tenants | Outreach starts on Day 8 |
| Losing motivation | Small daily tasks, and a live link early (Day 7) so progress is visible |
