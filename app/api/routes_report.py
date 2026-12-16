"""Building report and landlord letter pages."""

import logging
from collections import Counter
from datetime import date
from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Form, HTTPException, Path, Query, Request
from fastapi.responses import HTMLResponse

from app.agent.agent import Agent
from app.agent.tools import draft_letter
from app.api import templates
from app.data import hpd_client, nyc311_client
from app.db.session import alerts_enabled
from app.i18n import normalize, translator
from app.logging_config import log_upstream_error
from app.rules import overdue as overdue_rules
from app.rules.deadlines import class_label
from app.rules.overdue import RepairStatus, evaluate_violation

router = APIRouter()
log = logging.getLogger(__name__)

BIN = Path(..., pattern=r"^\d{7}$")


async def _violations(bin_: str):
    try:
        return await hpd_client.get_open_violations(bin_)
    except Exception as exc:
        log_upstream_error(
            log, hpd_client.DATASET_NAME, exc, dataset_id=hpd_client.DATASET_ID
        )
        raise HTTPException(status_code=502, detail="NYC Open Data is unavailable") from exc


def report_url(bin_: str, bbl: str | None, address: str, lang: str) -> str:
    params = {k: v for k, v in {"bbl": bbl, "address": address, "lang": lang}.items() if v}
    return f"/building/{bin_}?{urlencode(params)}"


def letter_url(
    bin_: str, bbl: str | None, address: str, lang: str, violation: str | None = None
) -> str:
    params = {k: v for k, v in {"bbl": bbl, "address": address, "lang": lang}.items() if v}
    if violation:
        params["violation"] = violation
    return f"/building/{bin_}/letter?{urlencode(params)}"


REPORT_PAGE_SIZE = 10
VIEW_DEFAULTS = {"status": "all", "sort": "urgent"}
# The first digit of a BBL is the borough code.
BOROUGHS = {"1": "Manhattan", "2": "Bronx", "3": "Brooklyn", "4": "Queens", "5": "Staten Island"}
_STATUS_ORDER = {
    RepairStatus.OVERDUE: 0,
    RepairStatus.DUE_SOON: 1,
    RepairStatus.ON_TIME: 2,
    RepairStatus.UNKNOWN: 3,
    RepairStatus.CLOSED: 4,
}


def _sort_key(row):
    """Most urgent first: overdue (latest first), then by deadline."""
    ev = row["eval"]
    return (_STATUS_ORDER[ev.status], -ev.days_overdue, ev.deadline or date.max)


@router.get("/building/{bin_}", response_class=HTMLResponse)
async def building_report(
    request: Request,
    bin_: str = BIN,
    bbl: str | None = Query(None, pattern=r"^\d{10}$"),
    address: str = Query("", max_length=200),
    lang: str = "en",
    status: str = Query("all", pattern=r"^(all|overdue|due_soon|on_time)$"),
    show: str = Query("", pattern=r"^(all)?$"),
    sort: str = Query("urgent", pattern=r"^(urgent|recent)$"),
):
    lang = normalize(lang)
    t = translator(lang)
    violations = await _violations(bin_)
    complaints = []
    if bbl:
        try:
            complaints = await nyc311_client.get_recent_complaints(bbl)
        except Exception as exc:
            log_upstream_error(
                log, nyc311_client.DATASET_NAME, exc, dataset_id=nyc311_client.DATASET_ID
            )

    rows = []
    for v in violations:
        ev = evaluate_violation(v)
        rows.append(
            {
                "v": v,
                "eval": ev,
                "class_label": class_label(v.violation_class, lang),
                "letter_url": letter_url(bin_, bbl, address, lang, v.violation_id),
                "chat_url": chat_url(bin_, bbl, address, lang, v.violation_id),
            }
        )
    if sort == "recent":
        rows.sort(key=lambda r: r["v"].issued_date or date.min, reverse=True)
    else:
        rows.sort(key=_sort_key)
    counts = Counter(r["eval"].status.value for r in rows)

    # Long lists: filter by status (plain links, no JavaScript) and show the first few.
    shown = rows if status == "all" else [r for r in rows if r["eval"].status == status]
    shown_total = len(shown)
    if show != "all":
        shown = shown[:REPORT_PAGE_SIZE]
    base = report_url(bin_, bbl, address, lang)

    def view_url(**changes) -> str:
        # Keep only non-default view settings, so the plain report URL stays short.
        state = {"status": status, "sort": sort, **changes}
        extra = {k: v for k, v in state.items() if v and v != VIEW_DEFAULTS.get(k)}
        return f"{base}&{urlencode(extra)}" if extra else base

    filters = [
        {
            "key": key,
            "count": len(rows) if key == "all" else counts.get(key, 0),
            "url": view_url(status=key),
        }
        for key in ("all", "overdue", "due_soon", "on_time")
    ]
    show_all_url = view_url(show="all") + "#violations-heading"

    overdue = sum(1 for r in rows if r["eval"].status == RepairStatus.OVERDUE)
    if overdue == 1:
        summary = t("summary_overdue_one")
    else:
        summary = t("summary_overdue_many").replace("{n}", str(overdue))

    return templates.TemplateResponse(
        request,
        "report.html",
        {
            "lang": lang,
            "t": t,
            "bin": bin_,
            "bbl": bbl,
            "address": address,
            "rows": shown,
            "sort": sort,
            "borough": BOROUGHS.get(bbl[0], "") if bbl else "",
            "total": len(rows),
            "shown_total": shown_total,
            "counts": counts,
            "filters": filters,
            "status_filter": status,
            "show_all_url": show_all_url,
            "complaints": complaints,
            "overdue": overdue,
            "summary": summary,
            "letter_url": letter_url(bin_, bbl, address, lang),
            "chat_url": chat_url(bin_, bbl, address, lang),
            "report_url": report_url(bin_, bbl, address, lang),
            "alerts_enabled": alerts_enabled(),
        },
    )


@router.get("/building/{bin_}/letter", response_class=HTMLResponse)
async def letter_page(
    request: Request,
    bin_: str = BIN,
    bbl: str | None = Query(None, pattern=r"^\d{10}$"),
    address: str = Query("", max_length=200),
    apartment: str = Query("", max_length=20),
    name: str = Query("", max_length=100),
    landlord: str = Query("", max_length=100),
    letter_date: Annotated[date | None, Query(alias="date")] = None,
    violation: str | None = Query(None, pattern=r"^\d{1,12}$"),
    v: Annotated[list[str] | None, Query(max_length=500)] = None,
    picked: str = Query("", pattern=r"^1?$"),
    lang: str = "en",
):
    lang = normalize(lang)
    t = translator(lang)
    violations = await _violations(bin_)

    # Which violations go in the letter: the boxes the tenant ticked, else the one they
    # came from, else every overdue one (draft_letter's default).
    if picked:
        selected = {x for x in v or [] if x.isdigit()}
    elif violation:
        selected = {violation}
    else:
        selected = None
    letter = draft_letter(
        address=address,
        violations=violations,
        lang=lang,
        apartment=apartment,
        tenant_name=name,
        violation_ids=selected,
        letter_date=letter_date,
        landlord=landlord,
    )

    choices = []
    for viol in violations:
        ev = evaluate_violation(viol)
        if ev.status == RepairStatus.CLOSED:
            continue
        checked = viol.violation_id in selected if selected is not None else (
            ev.status == RepairStatus.OVERDUE
        )
        choices.append({"v": viol, "eval": ev, "checked": checked})
    choices.sort(key=lambda c: (_STATUS_ORDER[c["eval"].status], -c["eval"].days_overdue))

    return templates.TemplateResponse(
        request,
        "letter.html",
        {
            "lang": lang,
            "t": t,
            "bin": bin_,
            "bbl": bbl,
            "address": address,
            "apartment": apartment,
            "name": name,
            "landlord": landlord,
            "letter_date": (letter_date or overdue_rules.date.today()).isoformat(),
            "violation": violation,
            "choices": choices,
            "letter": letter,
            "report_url": report_url(bin_, bbl, address, lang),
            "chat_url": chat_url(bin_, bbl, address, lang),
        },
    )


def chat_url(
    bin_: str, bbl: str | None, address: str, lang: str, violation: str | None = None
) -> str:
    params = {k: v for k, v in {"bbl": bbl, "address": address, "lang": lang}.items() if v}
    if violation:
        params["violation"] = violation
    return f"/building/{bin_}/chat?{urlencode(params)}"


def _chat_context(request, lang, bin_, bbl, address, **extra):
    return {
        "lang": lang,
        "t": translator(lang),
        "bin": bin_,
        "bbl": bbl,
        "address": address,
        "report_url": report_url(bin_, bbl, address, lang),
        "letter_url": letter_url(bin_, bbl, address, lang),
        **extra,
    }


@router.get("/building/{bin_}/chat", response_class=HTMLResponse)
def chat_page(
    request: Request,
    bin_: str = BIN,
    bbl: str | None = Query(None, pattern=r"^\d{10}$"),
    address: str = Query("", max_length=200),
    violation: str | None = Query(None, pattern=r"^\d{1,12}$"),
    lang: str = "en",
):
    lang = normalize(lang)
    t = translator(lang)
    prefill = t("chat_prefill_violation").replace("{id}", violation) if violation else ""
    return templates.TemplateResponse(
        request,
        "chat.html",
        _chat_context(request, lang, bin_, bbl, address, messages=[], prefill=prefill),
    )


async def _ask_agent(message: str, bin_: str, lang: str) -> tuple[str, bool]:
    """Return (answer, is_error). Never raises, so the chat always gets a reply bubble."""
    t = translator(lang)
    try:
        return await Agent(lang=lang).run(message, bin_), False
    except httpx.TimeoutException:
        log.warning("Chat agent timed out", extra={"bin": bin_})
        return t("chat_error_timeout"), True
    except Exception:
        log.exception("Chat agent failed", extra={"bin": bin_})
        return t("chat_error_unavailable"), True


@router.post("/building/{bin_}/chat", response_class=HTMLResponse)
async def chat_send(
    request: Request,
    bin_: str = BIN,
    message: str = Form(..., min_length=1, max_length=2000),
    bbl: str | None = Form(None, pattern=r"^\d{10}$"),
    address: str = Form("", max_length=200),
    lang: str = Form("en"),
):
    lang = normalize(lang)
    message = message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="Message is empty")
    answer, is_error = await _ask_agent(message, bin_, lang)
    messages = [
        {"role": "user", "text": message},
        {"role": "assistant", "text": answer, "error": is_error},
    ]
    # HTMX requests get just the new bubbles; plain form posts get the full page.
    template = "_chat_messages.html" if request.headers.get("HX-Request") else "chat.html"
    return templates.TemplateResponse(
        request,
        template,
        _chat_context(request, lang, bin_, bbl, address, messages=messages, prefill=""),
    )
