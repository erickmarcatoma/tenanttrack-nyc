"""Alerts: subscribe, unsubscribe (deletes the contact), daily job, and emails."""

import asyncio
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.alerts import emails, job, notify
from app.config import get_settings
from app.data import hpd_client, nyc311_client
from app.data.cache import cache
from app.db import session as db_session
from app.db.models import AlertSubscription, Base, BuildingCheck, ViolationSnapshot
from app.main import app

TODAY = date(2026, 11, 2)
BIN = "3000001"


@pytest.fixture
def db(monkeypatch):
    """A fresh in-memory SQLite database wired in as DATABASE_URL."""
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("SMTP_URL", "")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://example.test")
    get_settings.cache_clear()
    db_session.get_engine.cache_clear()
    engine = db_session.get_engine("sqlite://")
    Base.metadata.create_all(engine)
    with db_session.session_factory()() as session:
        yield session
    Base.metadata.drop_all(engine)
    db_session.get_engine.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def sent(monkeypatch):
    """Capture emails instead of sending them."""
    outbox: list[dict] = []

    def fake_send(to, subject, body):
        outbox.append({"to": to, "subject": subject, "body": body})
        return True

    monkeypatch.setattr(notify, "send_email", fake_send)
    return outbox


@pytest.fixture
def client(monkeypatch, hpd_rows, complaint_rows):
    cache.clear()

    async def fake_violations(bin_, limit=500):
        return hpd_client.parse_violations(hpd_rows)

    async def fake_complaints(bbl, days=365, limit=200):
        return nyc311_client.parse_complaints(complaint_rows)

    monkeypatch.setattr(hpd_client, "get_open_violations", fake_violations)
    monkeypatch.setattr(nyc311_client, "get_recent_complaints", fake_complaints)
    return TestClient(app)


def subscribe(client, email="Tenant@Example.com", lang="en", bin_=BIN):
    return client.post(
        "/alerts/subscribe",
        data={"bin": bin_, "email": email, "lang": lang, "report_url": f"/building/{bin_}"},
    )


# Subscribe / unsubscribe


def test_report_shows_signup_form_only_when_alerts_are_enabled(client, db):
    html = client.get(f"/building/{BIN}").text
    assert 'action="/alerts/subscribe"' in html
    assert 'type="email"' in html


def test_report_hides_signup_form_without_database(client, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    try:
        assert "/alerts/subscribe" not in client.get(f"/building/{BIN}").text
    finally:
        get_settings.cache_clear()


def test_subscribe_saves_contact_and_sends_welcome_email(client, db, sent):
    resp = subscribe(client)
    assert resp.status_code == 200
    assert "You&#39;re signed up" in resp.text
    sub = db.scalar(select(AlertSubscription))
    assert (sub.bin, sub.channel, sub.lang) == (BIN, "email", "en")
    assert sub.contact == "tenant@example.com"
    assert len(sub.unsubscribe_token) >= 32
    assert len(sent) == 1
    assert sent[0]["to"] == "tenant@example.com"
    assert f"https://example.test/alerts/unsubscribe/{sub.unsubscribe_token}" in sent[0]["body"]


def test_subscribe_twice_keeps_one_row(client, db, sent):
    subscribe(client)
    subscribe(client, email="tenant@example.com", lang="es")
    subs = db.scalars(select(AlertSubscription)).all()
    assert len(subs) == 1
    db.refresh(subs[0])
    assert subs[0].lang == "es"
    assert len(sent) == 1  # no second welcome email


def test_subscribe_in_spanish(client, db, sent):
    resp = subscribe(client, lang="es")
    assert "Ya está inscrito" in resp.text
    assert sent[0]["subject"] == "Se inscribió en las alertas del edificio"


def test_subscribe_rejects_bad_email(client, db, sent):
    resp = subscribe(client, email="not-an-email")
    assert resp.status_code == 422
    assert db.scalar(select(func.count()).select_from(AlertSubscription)) == 0
    assert sent == []


def test_subscribe_rejects_bad_bin(client, db):
    assert subscribe(client, bin_="12").status_code == 422


def test_subscribe_without_database_is_unavailable(client, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    try:
        resp = subscribe(client)
        assert resp.status_code == 503
        assert "Alerts aren&#39;t available" in resp.text
    finally:
        get_settings.cache_clear()


def test_subscribe_ignores_offsite_back_link(client, db, sent):
    resp = client.post(
        "/alerts/subscribe",
        data={"bin": BIN, "email": "a@b.co", "report_url": "https://evil.test/"},
    )
    assert "evil.test" not in resp.text
    assert f'href="/building/{BIN}?lang=en"' in resp.text


def test_unsubscribe_deletes_the_contact(client, db, sent):
    subscribe(client)
    token = db.scalar(select(AlertSubscription.unsubscribe_token))
    resp = client.get(f"/alerts/unsubscribe/{token}")
    assert resp.status_code == 200
    assert "We deleted your email address" in resp.text
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(AlertSubscription)) == 0
    # The email address is gone from the database entirely.
    assert db.scalar(select(AlertSubscription).where(AlertSubscription.contact.like("%@%"))) is None


def test_unsubscribe_uses_subscribers_language(client, db, sent):
    subscribe(client, lang="es")
    token = db.scalar(select(AlertSubscription.unsubscribe_token))
    assert "Suscripción cancelada" in client.get(f"/alerts/unsubscribe/{token}").text


def test_unsubscribe_twice_says_already_done(client, db, sent):
    subscribe(client)
    token = db.scalar(select(AlertSubscription.unsubscribe_token))
    client.get(f"/alerts/unsubscribe/{token}")
    resp = client.get(f"/alerts/unsubscribe/{token}")
    assert resp.status_code == 404
    assert "Already unsubscribed" in resp.text


# Daily job


def _violation(vid, cls="B", issued="2026-10-20T00:00:00.000", desc=None):
    return {
        "violationid": vid,
        "bin": BIN,
        "class": cls,
        "novdescription": desc or f"Violation {vid}",
        "violationstatus": "Open",
        "novissueddate": issued,
    }


@pytest.fixture
def hpd(monkeypatch):
    """Mutable list of HPD rows the job will 'fetch'."""
    rows: list[dict] = []

    async def fake_violations(bin_, limit=500):
        return hpd_client.parse_violations(rows)

    monkeypatch.setattr(hpd_client, "get_open_violations", fake_violations)
    return rows


def _add_sub(db, contact="t@example.com", lang="en", token="tok-1"):
    db.add(AlertSubscription(bin=BIN, channel="email", contact=contact, lang=lang,
                             unsubscribe_token=token))
    db.commit()


def run_job(db, today=TODAY):
    return asyncio.run(job.run(db, today=today))


def test_diff_detects_opened_closed_and_overdue():
    changes = job.diff(
        {"1": "on_time", "2": "due_soon", "3": "overdue"},
        {"1": "on_time", "2": "overdue", "3": "overdue", "4": "on_time"},
    )
    assert {(c.violation_id, c.kind) for c in changes} == {("2", "became_overdue"), ("4", "opened")}
    assert [c.kind for c in job.diff({"9": "on_time"}, {})] == ["closed"]


def test_first_run_saves_baseline_without_emailing(db, sent, hpd):
    _add_sub(db)
    hpd.extend([_violation("1"), _violation("2")])
    result = run_job(db)
    assert result.buildings_checked == 1
    assert sent == []
    assert db.scalar(select(func.count()).select_from(ViolationSnapshot)) == 2
    assert db.get(BuildingCheck, BIN) is not None


def test_job_emails_when_a_violation_opens_closes_or_becomes_overdue(db, sent, hpd):
    _add_sub(db)
    _add_sub(db, contact="es@example.com", lang="es", token="tok-2")
    # Class B: 30 days to fix. Issued Oct 20 -> due Nov 19.
    hpd.extend([_violation("1"), _violation("2", desc="Fix the leaky faucet")])
    run_job(db)

    hpd.clear()
    hpd.extend([_violation("1"), _violation("3", desc="Repair broken window")])
    result = run_job(db, today=date(2026, 11, 25))  # violation 1 is now overdue

    kinds = {(c.violation_id, c.kind) for c in result.changes[BIN]}
    assert kinds == {("1", "became_overdue"), ("2", "closed"), ("3", "opened")}
    assert result.emails_sent == 2
    en = next(m for m in sent if m["to"] == "t@example.com")
    assert "New violation: Repair broken window (#3)" in en["body"]
    assert "Closed: Fix the leaky faucet (#2)" in en["body"]  # description kept from snapshot
    assert "Now overdue: Violation 1 (#1)" in en["body"]
    assert "https://example.test/alerts/unsubscribe/tok-1" in en["body"]
    es = next(m for m in sent if m["to"] == "es@example.com")
    assert "Nueva violación: Repair broken window (#3)" in es["body"]
    assert "https://example.test/building/3000001?lang=es" in es["body"]


def test_job_sends_nothing_when_nothing_changed(db, sent, hpd):
    _add_sub(db)
    hpd.append(_violation("1"))
    run_job(db)
    result = run_job(db)
    assert result.changes == {}
    assert sent == []


def test_job_alerts_on_first_violation_after_an_empty_baseline(db, sent, hpd):
    _add_sub(db)
    run_job(db)  # building has no open violations
    hpd.append(_violation("1"))
    run_job(db)
    assert len(sent) == 1
    assert "New violation" in sent[0]["body"]


def test_job_keeps_snapshot_when_open_data_fails(db, sent, hpd, monkeypatch):
    _add_sub(db)
    hpd.append(_violation("1"))
    run_job(db)

    async def broken(bin_, limit=500):
        raise RuntimeError("Open Data down")

    monkeypatch.setattr(hpd_client, "get_open_violations", broken)
    result = run_job(db)
    assert result.buildings_failed == 1
    assert db.scalar(select(ViolationSnapshot.violation_id)) == "1"
    assert sent == []


def test_job_skips_without_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    try:
        assert job.main() == 0
    finally:
        get_settings.cache_clear()


# Email sending


def test_send_email_skips_without_smtp(monkeypatch):
    monkeypatch.setenv("SMTP_URL", "")
    get_settings.cache_clear()
    try:
        assert notify.send_email("a@b.co", "s", "b") is False
    finally:
        get_settings.cache_clear()


def test_send_email_uses_smtp_url(monkeypatch):
    calls = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls["server"] = (host, port)

        def starttls(self):
            calls["tls"] = True

        def login(self, user, password):
            calls["login"] = (user, password)

        def send_message(self, msg):
            calls["msg"] = msg

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setenv("SMTP_URL", "smtp://resend:p%40ss@smtp.example.com:587")
    monkeypatch.setenv("ALERTS_FROM_EMAIL", "alerts@example.com")
    get_settings.cache_clear()
    try:
        assert notify.send_email("t@example.com", "Hello", "Body") is True
    finally:
        get_settings.cache_clear()
    assert calls["server"] == ("smtp.example.com", 587)
    assert calls["tls"] is True
    assert calls["login"] == ("resend", "p@ss")
    assert calls["msg"]["From"] == "alerts@example.com"
    assert calls["msg"]["To"] == "t@example.com"


def test_email_templates_have_unsubscribe_link_in_both_languages(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://example.test/")
    get_settings.cache_clear()
    try:
        for lang, word in (("en", "Stop these emails"), ("es", "Dejar de recibir")):
            subject, body = emails.welcome_email(BIN, lang, "abc")
            assert word in body
            assert "https://example.test/alerts/unsubscribe/abc" in body
    finally:
        get_settings.cache_clear()


def test_postgres_urls_get_the_psycopg_driver():
    assert db_session.normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert db_session.normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert db_session.normalize_url("sqlite://") == "sqlite://"


def test_database_errors_show_unavailable_page(client, db, sent):
    Base.metadata.drop_all(db_session.get_engine("sqlite://"))  # e.g. migrations not run
    assert subscribe(client).status_code == 503
    assert client.get("/alerts/unsubscribe/abc").status_code == 503
    assert sent == []
