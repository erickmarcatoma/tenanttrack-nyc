"""Daily alert job: compare today's violation status with the last snapshot and notify.

Run with: python -m app.alerts.job
"""

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.alerts import emails, notify
from app.config import get_settings
from app.data import hpd_client
from app.db.models import AlertSubscription, BuildingCheck, ViolationSnapshot
from app.db.session import session_factory
from app.rules.overdue import RepairStatus, evaluate_violation

log = logging.getLogger(__name__)


@dataclass
class Change:
    violation_id: str
    kind: str  # "opened" | "closed" | "became_overdue"
    description: str = ""


def diff(previous: dict[str, str], current: dict[str, str]) -> list[Change]:
    """Compare {violation_id: status} maps and return what changed."""
    changes = []
    for vid, status in current.items():
        before = previous.get(vid)
        if before is None:
            changes.append(Change(vid, "opened"))
        elif before != "overdue" and status == "overdue":
            changes.append(Change(vid, "became_overdue"))
    for vid in previous:
        if vid not in current:
            changes.append(Change(vid, "closed"))
    return changes


@dataclass
class JobResult:
    buildings_checked: int = 0
    buildings_failed: int = 0
    emails_sent: int = 0
    changes: dict[str, list[Change]] = field(default_factory=dict)


async def current_status(bin_: str, today: date | None = None) -> dict[str, tuple[str, str]]:
    """Return {violation_id: (status, description)} for a building's open violations."""
    violations = await hpd_client.get_open_violations(bin_)
    result = {}
    for v in violations:
        status = evaluate_violation(v, today=today).status
        if status != RepairStatus.CLOSED:
            result[v.violation_id] = (str(status), v.description)
    return result


def _save_snapshot(
    db: Session, bin_: str, current: dict[str, tuple[str, str]], now: datetime
) -> None:
    db.execute(delete(ViolationSnapshot).where(ViolationSnapshot.bin == bin_))
    db.add_all(
        ViolationSnapshot(
            bin=bin_, violation_id=vid, status=status, description=desc[:500], captured_at=now
        )
        for vid, (status, desc) in current.items()
    )
    check = db.get(BuildingCheck, bin_)
    if check is None:
        db.add(BuildingCheck(bin=bin_, checked_at=now))
    else:
        check.checked_at = now


def _notify(subs: list[AlertSubscription], bin_: str, changes: list[Change]) -> int:
    sent = 0
    for sub in subs:
        if sub.channel != "email":
            continue
        subject, body = emails.changes_email(bin_, sub.lang, sub.unsubscribe_token, changes)
        try:
            if notify.send_email(sub.contact, subject, body):
                sent += 1
        except Exception:
            log.exception("Alert email failed", extra={"bin": bin_})
    return sent


async def run(db: Session, today: date | None = None) -> JobResult:
    """Check every subscribed building once, email subscribers, save new snapshots."""
    result = JobResult()
    by_bin: dict[str, list[AlertSubscription]] = defaultdict(list)
    for sub in db.scalars(select(AlertSubscription)):
        by_bin[sub.bin].append(sub)

    for bin_, subs in sorted(by_bin.items()):
        try:
            current = await current_status(bin_, today)
        except Exception:
            # Leave the old snapshot alone so tomorrow's run still sees the change.
            log.exception("Could not fetch violations", extra={"bin": bin_})
            result.buildings_failed += 1
            continue

        rows = db.scalars(select(ViolationSnapshot).where(ViolationSnapshot.bin == bin_)).all()
        first_check = db.get(BuildingCheck, bin_) is None
        if first_check:
            changes = []  # Save a baseline; don't email every existing violation.
        else:
            previous = {r.violation_id: r.status for r in rows}
            descriptions = {r.violation_id: r.description for r in rows}
            descriptions.update({vid: desc for vid, (_, desc) in current.items()})
            changes = diff(previous, {vid: status for vid, (status, _) in current.items()})
            for c in changes:
                c.description = descriptions.get(c.violation_id, "")

        if changes:
            result.changes[bin_] = changes
            result.emails_sent += _notify(subs, bin_, changes)
        _save_snapshot(db, bin_, current, datetime.now(UTC))
        db.commit()
        result.buildings_checked += 1
        log.info(
            "Building checked",
            extra={"event": "alert_check", "bin": bin_, "changes": len(changes)},
        )
    return result


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    if not settings.database_url:
        log.info("DATABASE_URL not set; alert job skipped.")
        return 0
    with session_factory()() as db:
        result = asyncio.run(run(db))
    log.info(
        "Alert job finished: %d buildings checked, %d failed, %d emails sent",
        result.buildings_checked,
        result.buildings_failed,
        result.emails_sent,
    )
    return 1 if result.buildings_failed and not result.buildings_checked else 0


if __name__ == "__main__":
    raise SystemExit(main())
