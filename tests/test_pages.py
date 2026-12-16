"""Page tests with the Open Data clients stubbed out."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.data import hpd_client, nyc311_client
from app.data.cache import cache
from app.main import app
from app.rules import overdue

# Fixture dates are real calendar dates, so pin "today" to keep the overdue counts stable.
FIXED_TODAY = date(2026, 11, 2)


class _FixedDate(date):
    @classmethod
    def today(cls):
        return FIXED_TODAY


@pytest.fixture
def client(monkeypatch, hpd_rows, complaint_rows):
    cache.clear()
    monkeypatch.setattr(overdue, "date", _FixedDate)

    async def fake_violations(bin_, limit=500):
        return hpd_client.parse_violations(hpd_rows)

    async def fake_complaints(bbl, days=365, limit=200):
        return nyc311_client.parse_complaints(complaint_rows)

    monkeypatch.setattr(hpd_client, "get_open_violations", fake_violations)
    monkeypatch.setattr(nyc311_client, "get_recent_complaints", fake_complaints)
    return TestClient(app)


def test_home_heading(client):
    assert "Know what&#39;s happening in your building." in client.get("/").text
    assert "Sepa qué pasa en su edificio" in client.get("/?lang=es").text


def test_report_leads_with_overdue_summary_and_address(client):
    html = client.get(
        "/building/3000001", params={"bbl": "3012340001", "address": "123 Sample St, Brooklyn"}
    ).text
    assert "123 Sample St, Brooklyn" in html
    assert "1 repair is overdue" in html
    assert "What can I do?" in html
    # IDs live in the building information panel, not in the heading.
    assert "<h2>Building information</h2>" in html
    assert "<dt>BIN</dt><dd>3000001</dd>" in html
    assert "Borough: Brooklyn" in html
    # Friendly dates.
    assert "Fix by Jan 11, 2026" in html


def test_report_cards_link_to_a_letter(client):
    html = client.get("/building/3000001").text
    assert "/building/3000001/letter?" in html
    assert "violation=15001001" in html


def test_report_in_spanish(client):
    html = client.get("/building/3000001", params={"lang": "es"}).text
    assert "1 reparación está vencida" in html
    assert "11 de ene. de 2026" in html


def test_letter_page(client):
    resp = client.get(
        "/building/3000001/letter",
        params={"address": "123 Sample St", "apartment": "4B", "name": "Ana Diaz"},
    )
    assert resp.status_code == 200
    assert "Violation #15001001" in resp.text
    assert "Ana Diaz" in resp.text
    assert 'data-copy="#letter"' in resp.text


def test_letter_rejects_bad_violation_id(client):
    resp = client.get("/building/3000001/letter", params={"violation": "abc"})
    assert resp.status_code == 422


def test_chat_page_renders(client):
    resp = client.get(
        "/building/3000001/chat", params={"bbl": "3012340001", "address": "123 Sample St"}
    )
    assert resp.status_code == 200
    html = resp.text
    assert "Ask about your building" in html
    assert "123 Sample St" in html
    assert 'role="log"' in html and 'aria-live="polite"' in html
    assert '<label for="chat-message" class="visually-hidden">Your question</label>' in html
    assert 'name="message"' in html
    assert "Send" in html
    # Back link keeps the building context.
    assert "/building/3000001?bbl=3012340001&amp;address=123+Sample+St" in html


def test_chat_page_in_spanish(client):
    html = client.get("/building/3000001/chat", params={"lang": "es"}).text
    assert "Pregunte sobre su edificio" in html
    assert "Enviar" in html


def test_chat_page_rejects_invalid_bin(client):
    assert client.get("/building/abc/chat").status_code == 422


@pytest.fixture
def fake_agent(monkeypatch):
    """Replace the Gemini agent with a canned answer and record what it was asked."""
    from app.agent.agent import Agent

    calls = []

    async def fake_run(self, message, bin_=None):
        calls.append({"message": message, "bin": bin_, "lang": self.lang})
        return "Class C means immediately hazardous.\nIt must be fixed within 24 hours."

    monkeypatch.setattr(Agent, "run", fake_run)
    return calls


def test_chat_htmx_post_returns_only_new_messages(client, fake_agent):
    resp = client.post(
        "/building/3000001/chat",
        data={"message": "What does Class C mean?", "lang": "en"},
        headers={"HX-Request": "true"},
    )
    assert resp.status_code == 200
    html = resp.text
    assert "<html" not in html  # fragment, not a full page
    assert 'class="msg msg-user"' in html and "What does Class C mean?" in html
    assert 'class="msg msg-assistant"' in html and "immediately hazardous" in html
    assert fake_agent == [{"message": "What does Class C mean?", "bin": "3000001", "lang": "en"}]


def test_chat_plain_post_returns_full_page(client, fake_agent):
    """Works without JavaScript: a normal form post re-renders the page with the reply."""
    resp = client.post(
        "/building/3000001/chat",
        data={"message": "¿Qué significa Clase C?", "lang": "es", "bbl": "3012340001"},
    )
    assert resp.status_code == 200
    assert "<html" in resp.text
    assert "Pregunte sobre su edificio" in resp.text
    assert "immediately hazardous" in resp.text
    assert fake_agent[0]["lang"] == "es"


def test_chat_escapes_user_html(client, fake_agent):
    resp = client.post(
        "/building/3000001/chat",
        data={"message": "<script>alert(1)</script>"},
        headers={"HX-Request": "true"},
    )
    assert "<script>alert(1)</script>" not in resp.text
    assert "&lt;script&gt;" in resp.text


def test_chat_shows_friendly_error_when_agent_unavailable(client, monkeypatch):
    from app.agent.agent import Agent

    async def broken_run(self, message, bin_=None):
        raise RuntimeError("LLM_API_KEY is not set")

    monkeypatch.setattr(Agent, "run", broken_run)
    resp = client.post(
        "/building/3000001/chat", data={"message": "Hi"}, headers={"HX-Request": "true"}
    )
    assert resp.status_code == 200
    assert "msg-error" in resp.text
    assert "isn&#39;t available right now" in resp.text
    assert "LLM_API_KEY" not in resp.text  # internal details stay in the logs


def test_chat_shows_friendly_error_on_timeout(client, monkeypatch):
    import httpx

    from app.agent.agent import Agent

    async def slow_run(self, message, bin_=None):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(Agent, "run", slow_run)
    resp = client.post(
        "/building/3000001/chat",
        data={"message": "Hi", "lang": "es"},
        headers={"HX-Request": "true"},
    )
    assert "tardó demasiado" in resp.text


def test_chat_rejects_empty_and_too_long_messages(client, fake_agent):
    assert client.post("/building/3000001/chat", data={"message": "   "}).status_code == 422
    assert client.post("/building/3000001/chat", data={"message": "x" * 2001}).status_code == 422
    assert fake_agent == []


def test_chat_prefills_question_about_a_violation(client):
    html = client.get("/building/3000001/chat", params={"violation": "15001001"}).text
    assert 'value="What does violation #15001001 mean, and what can I do about it?"' in html


def test_report_links_to_chat(client):
    html = client.get(
        "/building/3000001", params={"bbl": "3012340001", "address": "123 Sample St"}
    ).text
    assert 'class="chat-fab"' in html
    assert "Ask the assistant" in html
    assert "Ask about this" in html
    assert "/building/3000001/chat?bbl=3012340001&amp;address=123+Sample+St&amp;lang=en" in html
    assert "violation=15001001" in html


def test_search_error_is_linked_to_the_address_field(client):
    html = client.get("/", params={"error": "1"}).text
    assert 'id="address-error" role="alert"' in html
    assert 'aria-describedby="address-example address-error"' in html
    assert 'aria-invalid="true"' in html
    assert "aria-invalid" not in client.get("/").text


def test_report_shows_status_tiles_and_sorts_most_urgent_first(client):
    html = client.get("/building/3000001").text
    assert html.count('<span class="tile-n">1</span>') == 2
    assert '<span class="tile-n">0</span> <span class="tile-label">Due soon' in html
    # Overdue heat first, then the on-time faucet, then the closed hallway.
    assert html.index("provide heat") < html.index("leaky faucet") < html.index("paint public")


def test_report_filters_by_status(client):
    html = client.get("/building/3000001", params={"status": "on_time"}).text
    assert "leaky faucet" in html
    assert "provide heat" not in html
    active = 'href="/building/3000001?lang=en&amp;status=on_time#violations-heading" aria-current'
    assert active in html
    assert client.get("/building/3000001", params={"status": "nope"}).status_code == 422


def test_long_report_shows_first_ten_then_show_all(client, hpd_rows):
    for i in range(12):
        hpd_rows.append({**hpd_rows[1], "violationid": f"16000{i:03d}"})
    html = client.get("/building/3000001").text
    assert html.count('<li class="card ') == 10
    assert "Showing 10 of 15" in html and "Show all 15" in html
    html = client.get("/building/3000001", params={"show": "all"}).text
    assert html.count('<li class="card ') == 15
    assert "Show all" not in html


def test_report_can_sort_most_recent_first(client):
    html = client.get("/building/3000001", params={"sort": "recent"}).text
    # Issued Oct 2026, then Jan 2026, then Jun 2025.
    assert html.index("leaky faucet") < html.index("provide heat") < html.index("paint public")
    assert '<option value="recent" selected>' in html
    # Filters keep the chosen sort.
    assert "status=overdue&amp;sort=recent" in html


def test_overdue_card_shows_deadline_and_days_late_in_red(client):
    html = client.get("/building/3000001").text
    assert '<p class="details late">' in html
    assert "295 days late" in html
    assert "What does this mean?" in html


def test_letter_fills_in_landlord_and_date(client):
    html = client.get(
        "/building/3000001/letter",
        params={"landlord": "ABC Management", "date": "2026-12-01", "name": "Ana Diaz"},
    ).text
    assert "To: ABC Management" in html
    assert "Dear ABC Management," in html
    assert "Dec 1, 2026" in html
    assert 'value="2026-12-01"' in html


def test_letter_uses_ticked_violations(client):
    # By default only the overdue one is in the letter and ticked.
    html = client.get("/building/3000001/letter").text
    assert "Violation #15001001" in html and "Violation #15001002" not in html
    assert 'value="15001001" checked' in html
    assert 'value="15001002">' in html
    # Closed violations are not offered.
    assert 'value="15001003"' not in html
    html = client.get(
        "/building/3000001/letter", params={"picked": "1", "v": ["15001002"]}
    ).text
    assert "Violation #15001002" in html and "Violation #15001001" not in html


def test_letter_page_has_print_and_certified_mail_tip(client):
    html = client.get("/building/3000001/letter").text
    assert "data-print" in html
    assert "certified mail" in html
    es = client.get("/building/3000001/letter", params={"lang": "es"}).text
    assert "correo certificado" in es and "Imprimir" in es


def test_chat_page_has_starters_ai_note_and_no_floating_button(client):
    html = client.get(
        "/building/3000001/chat", params={"bbl": "3012340001", "address": "123 Sample St"}
    ).text
    assert 'name="message" value="Which violations are most urgent?"' in html
    assert 'name="message" value="What do these violations mean?"' in html
    # The letter question goes straight to the letter page.
    assert 'class="starter" href="/building/3000001/letter?' in html
    assert "Answers are AI-generated and may contain mistakes. Not legal advice." in html
    assert "chat-fab" not in html
    es = client.get("/building/3000001/chat", params={"lang": "es"}).text
    assert "¿Qué violaciones son más urgentes?" in es and "generadas por IA" in es
