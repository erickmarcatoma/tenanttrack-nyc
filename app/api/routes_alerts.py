"""Alert subscribe / unsubscribe (email only for now)."""

import logging
import re
import secrets
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.alerts import emails, notify
from app.api import templates
from app.db.models import AlertSubscription
from app.db.session import alerts_enabled, get_session
from app.i18n import normalize, translator

router = APIRouter(prefix="/alerts")
log = logging.getLogger(__name__)

# Simple sanity check; the welcome email is the real test that the address works.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _db() -> Iterator[Session | None]:
    """Session dependency that yields None when no database is configured."""
    if not alerts_enabled():
        yield None
        return
    yield from get_session()


DB = Annotated[Session | None, Depends(_db)]


def _page(request: Request, lang: str, status_code: int = 200, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "alerts.html",
        {"lang": lang, "t": translator(lang), **ctx},
        status_code=status_code,
    )


def _save_subscription(db: Session, bin_: str, email: str, lang: str) -> str | None:
    """Create the subscription and return its unsubscribe token, or None if it already existed."""
    existing = db.scalar(
        select(AlertSubscription).where(
            AlertSubscription.bin == bin_,
            AlertSubscription.channel == "email",
            AlertSubscription.contact == email,
        )
    )
    if existing:
        existing.lang = lang
        db.commit()
        return None
    sub = AlertSubscription(
        bin=bin_,
        channel="email",
        contact=email,
        lang=lang,
        unsubscribe_token=secrets.token_urlsafe(32),
    )
    db.add(sub)
    db.commit()
    return sub.unsubscribe_token


@router.post("/subscribe", response_class=HTMLResponse)
def subscribe(
    request: Request,
    db: DB,
    bin_: str = Form(..., alias="bin", pattern=r"^\d{7}$"),
    email: str = Form(..., max_length=255),
    lang: str = Form("en"),
    report_url: str = Form("", max_length=500),
):
    lang = normalize(lang)
    email = email.strip().lower()
    # Only link back to our own pages.
    back = report_url if report_url.startswith("/building/") else f"/building/{bin_}?lang={lang}"

    if db is None:
        return _page(request, lang, 503, title_key="alerts_unavailable", back_url=back)
    if not EMAIL_RE.match(email):
        return _page(request, lang, 422, title_key="alerts_invalid_email", back_url=back)

    try:
        token = _save_subscription(db, bin_, email, lang)
    except SQLAlchemyError:
        log.exception("Could not save alert subscription", extra={"bin": bin_})
        return _page(request, lang, 503, title_key="alerts_unavailable", back_url=back)
    if token:
        subject, body = emails.welcome_email(bin_, lang, token)
        try:
            notify.send_email(email, subject, body)
        except Exception:
            log.exception("Welcome email failed", extra={"bin": bin_})
        log.info("Alert subscription created", extra={"event": "alert_subscribed", "bin": bin_})

    text = translator(lang)("alerts_subscribed_text").replace("{email}", email)
    return _page(request, lang, title_key="alerts_subscribed_title", text=text, back_url=back)


@router.get("/unsubscribe/{token}", response_class=HTMLResponse)
def unsubscribe(
    request: Request,
    token: str,
    db: DB,
    lang: str = "en",
):
    lang = normalize(lang)
    if db is None:
        return _page(request, lang, 503, title_key="alerts_unavailable", back_url="/")
    try:
        sub = db.scalar(
            select(AlertSubscription).where(AlertSubscription.unsubscribe_token == token)
        )
        if sub is not None:
            lang, bin_ = normalize(sub.lang), sub.bin
            # Delete the row so the contact is gone, not just deactivated.
            db.delete(sub)
            db.commit()
    except SQLAlchemyError:
        log.exception("Could not delete alert subscription")
        return _page(request, lang, 503, title_key="alerts_unavailable", back_url="/")
    if sub is None:
        return _page(
            request,
            lang,
            404,
            title_key="alerts_unsubscribe_missing_title",
            text_key="alerts_unsubscribe_missing_text",
            back_url=f"/?lang={lang}",
        )
    log.info("Alert subscription deleted", extra={"event": "alert_unsubscribed", "bin": bin_})
    return _page(
        request,
        lang,
        title_key="alerts_unsubscribed_title",
        text_key="alerts_unsubscribed_text",
        back_url=f"/building/{bin_}?lang={lang}",
    )
