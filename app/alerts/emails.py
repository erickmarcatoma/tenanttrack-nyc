"""Plain-text alert emails in English and Spanish."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app.config import get_settings
from app.i18n import normalize, translator

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent.parent / "templates" / "email"),
    autoescape=False,  # plain text, never rendered as HTML
    keep_trailing_newline=True,
)


def _base_url() -> str:
    return get_settings().public_base_url.rstrip("/")


def unsubscribe_url(token: str) -> str:
    return f"{_base_url()}/alerts/unsubscribe/{token}"


def report_url(bin_: str, lang: str) -> str:
    return f"{_base_url()}/building/{bin_}?lang={normalize(lang)}"


def _render(template: str, bin_: str, lang: str, token: str, **extra) -> str:
    t = translator(lang)
    return _env.get_template(template).render(
        t=t,
        building=f"{t('email_this_building')} (BIN {bin_})",
        report_url=report_url(bin_, lang),
        unsubscribe_url=unsubscribe_url(token),
        **extra,
    )


def welcome_email(bin_: str, lang: str, token: str) -> tuple[str, str]:
    """Return (subject, body)."""
    t = translator(lang)
    return t("email_subject_welcome"), _render("welcome.txt", bin_, lang, token)


def changes_email(bin_: str, lang: str, token: str, changes) -> tuple[str, str]:
    """Return (subject, body) for a list of alerts.job.Change."""
    t = translator(lang)
    subject = t("email_subject_changes").replace("{address}", f"BIN {bin_}")
    return subject, _render("alert.txt", bin_, lang, token, changes=changes)
