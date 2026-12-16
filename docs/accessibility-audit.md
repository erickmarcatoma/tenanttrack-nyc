# Accessibility audit (WCAG 2.1 AA)

Status: **automated and desktop checks done; screen reader checks on phones still to do.**

Last run: 2026-12-16, on the `docs/research-and-audit` branch, with the app serving test fixture data (`scripts/a11y_server.py`).

## Method

| Check | Tool | Who | Status |
| --- | --- | --- | --- |
| Automated rules (WCAG 2.1 A/AA + best practice) | axe-core 4 in headless Chromium, at 1280px and 375px wide | Automated | ✅ Done |
| Automated rules in CI | `@axe-core/cli` on 9 page states, both languages. Now **required**: any violation fails the build | CI | ✅ Done |
| Keyboard only | Tab through every page, check order, focus ring, skip link, and that forms submit with Enter | Playwright + by hand | ✅ Done |
| Reflow and 200% zoom | Pages at 640px (1280px at 200%) and 320px (1280px at 400%): no sideways scrolling | Playwright | ✅ Done |
| Text spacing (1.4.12) | Line height 1.5, letter spacing 0.12em, word spacing 0.16em: no clipped text | Playwright | ✅ Done |
| Non-text contrast (1.4.11) | Focus ring and form field borders measured against their backgrounds | Contrast math | ✅ Done (2 issues fixed) |
| VoiceOver (iOS Safari) | Search, report, letter, chat, alerts sign-up | Erick, on a phone | ⬜ To do |
| TalkBack (Android Chrome) | Same flows | Erick, on a phone | ⬜ To do |
| Low-end Android on slow 3G | Search to report, then offline reload | Erick, on a phone | ⬜ To do |

Pages and states checked: home (English and Spanish), home with the "address not found" error, building report (English and Spanish, with the alerts form on), letter page, chat page (empty and after a message, including the "assistant unavailable" reply), alerts sign-up result, and the offline page.

## Checklist

| Criterion | Page | Result | Notes |
| --- | --- | --- | --- |
| 1.1.1 Non-text content | All | ✅ Pass | The only images are the header house icon (`aria-hidden`, next to the visible app name) and the app icons. |
| 1.3.1 Info and relationships | Report | ✅ Pass | One `h1`, sections use `h2`, violations are a list, every field has a `<label>`. |
| 1.4.3 Contrast (minimum) | All | ✅ Pass | axe found no text below 4.5:1. Status badge colours were picked for AA in `app.css`. |
| 1.4.10 Reflow | All | ✅ Pass | No sideways scrolling at 320px or 640px. |
| 1.4.11 Non-text contrast | All | ✅ Pass after fix | Focus ring and field borders were too faint. See issues 1 and 2. |
| 1.4.12 Text spacing | All | ✅ Pass | Nothing clipped or overlapping with the WCAG spacing overrides. |
| 2.1.1 Keyboard | All | ✅ Pass | Every link, field and button is reachable in a logical order. Chat and alerts forms submit with Enter. Focus stays in the chat box after sending. |
| 2.4.1 Bypass blocks (skip link) | All | ✅ Pass | "Skip to content" is the first Tab stop and moves to `#main`. |
| 2.4.7 Focus visible | All | ✅ Pass after fix | See issue 1. |
| 3.1.1 / 3.1.2 Language of page / parts | All | ✅ Pass | `<html lang>` follows the chosen language. The language switch link has its own `lang`. |
| 3.3.1 / 3.3.2 Error identification, labels | Search | ✅ Pass (improved) | The "not found" error was already shown as text with `role="alert"`. It's now also tied to the field. See issue 3. |
| 4.1.2 Name, role, value | All | ✅ Pass | Chat log uses `role="log"` + `aria-live="polite"`. No unnamed controls. |
| 4.1.3 Status messages | Chat, alerts | ✅ Pass | New chat replies are announced through the live log. Screen reader check still to confirm on phones. |

## Issues found

| # | Issue | WCAG | Severity | Fix | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | The yellow focus ring (`#ffbf47`) was only 1.6:1 against the white page, so keyboard users could lose track of where they were on most of the page. | 1.4.11, 2.4.7 | Serious | Two-tone ring: a yellow outline with a black outer ring. Black is 19.6:1 on white, and yellow is 5.3:1 on the blue header. | ✅ Fixed |
| 2 | Text field borders (`#d0d5dc`) were 1.5:1 against white, so the address, email, and chat boxes were hard to see for low-vision users. | 1.4.11 | Serious | New `--input-border: #6b7480` (4.7:1). Card and divider borders are decorative and stay light. | ✅ Fixed |
| 3 | The "We couldn't find that address" error wasn't tied to the address field, so a screen reader user returning to the field wouldn't hear why it failed. | 3.3.1 | Minor | `aria-invalid` and `aria-describedby="address-error"` on the field when the error shows. Test added. | ✅ Fixed |
| 4 | CI only scanned the home page, and the job could fail without blocking a merge. | — | Process | The CI job now scans 9 page states with fixture data and is required. | ✅ Fixed |

The service worker cache version was bumped to `v3` so installed copies pick up the new CSS.

After the fixes, axe reports **0 violations** on every page state at both widths.

## Still to do (needs a phone)

Run these on the live site after this branch is deployed, and fill in the results here:

1. **VoiceOver (iPhone):** Settings → Accessibility → VoiceOver. Swipe through the home page, search a real address, and check that the overdue summary is read first. Open the letter page and the chat, send a question, and check that the reply is read out without moving focus.
2. **TalkBack (Android):** Same steps.
3. **200% text size on a phone:** Raise the system font size to the largest setting and check that the report and chat still read well.
4. **Slow 3G:** In Chrome DevTools on desktop (Network → Slow 3G) or on a low-end phone, search an address and time how long the report takes to show.

| Check | Device | Result | Notes |
| --- | --- | --- | --- |
| VoiceOver | | | |
| TalkBack | | | |
| Large system text | | | |
| Slow 3G | | | |
