// Register the service worker for offline support.
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {});
  });
}

// Offline note: shown when the page came from the offline cache or the connection drops.
(function offlineNote() {
  const root = document.documentElement;
  const note = document.querySelector(".offline-note");
  if (note && root.dataset.savedAt) {
    const saved = new Date(root.dataset.savedAt);
    if (!Number.isNaN(saved.getTime())) {
      const when = new Intl.DateTimeFormat(root.lang || "en", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(saved);
      note.textContent += " " + note.dataset.savedText.replace("{date}", when);
    }
  }
  const update = () => root.classList.toggle("is-offline", !navigator.onLine);
  update();
  window.addEventListener("online", update);
  window.addEventListener("offline", update);
})();

// Offline page: list the reports saved on this device.
(async function savedReports() {
  const list = document.getElementById("saved-reports");
  if (!list || !("caches" in window)) return;
  const names = (await caches.keys()).filter((k) => k.startsWith("tenanttrack-pages-"));
  const seen = new Set();
  for (const name of names) {
    const cache = await caches.open(name);
    for (const req of (await cache.keys()).reverse()) {
      const url = new URL(req.url);
      const match = url.pathname.match(/^\/building\/([^/]+)$/);
      if (!match || seen.has(url.href)) continue;
      seen.add(url.href);
      const link = document.createElement("a");
      link.href = url.pathname + url.search;
      link.textContent = url.searchParams.get("address") || `${list.dataset.reportLabel} ${match[1]}`;
      const item = document.createElement("li");
      item.appendChild(link);
      list.appendChild(item);
    }
  }
  const empty = document.getElementById("saved-reports-empty");
  if (empty) empty.hidden = list.children.length > 0;
})();

// Copy and download buttons on the letter page.
document.addEventListener("click", async (event) => {
  const copyBtn = event.target.closest("[data-copy]");
  if (copyBtn) {
    const field = document.querySelector(copyBtn.dataset.copy);
    const status = document.getElementById("letter-status");
    try {
      await navigator.clipboard.writeText(field.value);
    } catch {
      field.select();
      document.execCommand("copy");
    }
    if (status) status.textContent = copyBtn.dataset.copied || "Copied";
    return;
  }

  const dlBtn = event.target.closest("[data-download]");
  if (dlBtn) {
    const field = document.querySelector(dlBtn.dataset.download);
    const blob = new Blob([field.value], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = dlBtn.dataset.filename || "letter.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  }
});

// Chat: clear the box and keep focus there after each reply.
document.addEventListener("htmx:afterRequest", (event) => {
  const form = event.target.closest && event.target.closest("#chat-form");
  if (!form || !event.detail.successful) return;
  const input = form.querySelector("[name=message]");
  input.value = "";
  input.focus();
  const log = document.getElementById("chat-log");
  if (log && log.lastElementChild) log.lastElementChild.scrollIntoView({ block: "nearest" });
});

// Report page: open [data-open-wide] panels when there is room (they stay collapsed on phones),
// and re-sort as soon as the sort menu changes (the Sort button is the no-JavaScript fallback).
document.documentElement.classList.add("js");
if (window.matchMedia("(min-width: 48rem)").matches) {
  document.querySelectorAll("details[data-open-wide]").forEach((d) => (d.open = true));
}
document.querySelectorAll("select[data-autosubmit]").forEach((select) => {
  select.addEventListener("change", () => select.form.requestSubmit());
});

// Letter page: character count, live apartment label, and printing just the letter.
(function letterPage() {
  const count = document.getElementById("char-count");
  if (!count) return;
  const field = () => document.getElementById("letter");
  const updateCount = () => {
    count.textContent = count.dataset.template.replace("{n}", field().value.length);
  };
  document.addEventListener("input", (event) => {
    if (event.target.id === "letter") updateCount();
    if (event.target.id === "apartment") {
      const shown = document.getElementById("apt-display");
      shown.textContent = event.target.value.trim() || shown.dataset.empty;
    }
  });
  // The letter is redrawn after the details change (htmx swaps the text box).
  document.body.addEventListener("htmx:afterSwap", updateCount);
  document.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-print]");
    if (!btn) return;
    document.getElementById("print-copy").textContent = document.querySelector(btn.dataset.print).value;
    window.print();
  });
})();
