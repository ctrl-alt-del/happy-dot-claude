(function () {
  "use strict";

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  // ── theme ────────────────────────────────────────────────────────────
  const themeKey = "ma-ipo-watch-theme";
  const saved = localStorage.getItem(themeKey);
  if (saved) document.documentElement.setAttribute("data-theme", saved);
  const themeBtn = $("#theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", cur);
      localStorage.setItem(themeKey, cur);
      themeBtn.textContent = cur === "dark" ? "浅色" : "深色";
    });
    themeBtn.textContent = document.documentElement.getAttribute("data-theme") === "dark" ? "浅色" : "深色";
  }

  // ── filters ──────────────────────────────────────────────────────────
  const cards = $$(".deal-card");
  const filterIds = ["filter-region", "filter-sector", "filter-section", "filter-status", "filter-materiality", "filter-signal"];
  const search = $("#search");

  function normalize(s) {
    return (s || "").toString().toLowerCase();
  }

  function matches(card) {
    const q = normalize(search && search.value);
    if (q && !normalize(card.dataset.search).includes(q)) return false;
    for (const id of filterIds) {
      const el = document.getElementById(id);
      if (!el || !el.value) continue;
      const key = el.dataset.key;
      if (key === "signal") {
        if (!normalize(card.dataset.signal).includes(normalize(el.value))) return false;
      } else if (normalize(card.dataset[key]) !== normalize(el.value)) {
        return false;
      }
    }
    return true;
  }

  function applyFilters() {
    for (const card of cards) {
      card.hidden = !matches(card);
    }
    $$(".section-block").forEach((section) => {
      const grid = $(".deal-grid", section);
      if (!grid) return;
      const visible = $$(".deal-card", grid).filter((c) => !c.hidden);
      const count = $(".visible-count", section);
      if (count) count.textContent = String(visible.length);
      const empty = $(".empty-state", section);
      if (empty) empty.style.display = visible.length ? "none" : "block";
    });
  }

  for (const id of filterIds) {
    const el = document.getElementById(id);
    if (el) el.addEventListener("change", applyFilters);
  }
  if (search) {
    search.addEventListener("input", applyFilters);
    search.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        search.value = "";
        applyFilters();
        search.blur();
      }
    });
  }
  applyFilters();

  // ── sort ─────────────────────────────────────────────────────────────
  const sort = $("#sort");
  if (sort) {
    sort.addEventListener("change", () => {
      const mode = sort.value;
      $$(".deal-grid").forEach((grid) => {
        const items = $$(".deal-card", grid);
        items.sort((a, b) => {
          if (mode === "value") return Number(b.dataset.value || 0) - Number(a.dataset.value || 0);
          if (mode === "date") return String(b.dataset.date || "").localeCompare(String(a.dataset.date || ""));
          return Number(b.dataset.score || 0) - Number(a.dataset.score || 0);
        });
        items.forEach((x) => grid.appendChild(x));
      });
    });
  }

  // ── ledger show more ─────────────────────────────────────────────────
  $$(".ledger-more").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ledger = btn.closest(".ledger");
      const rows = $$(".hidden-row", ledger);
      const open = btn.dataset.open === "1";
      rows.forEach((r) => (r.hidden = open));
      btn.dataset.open = open ? "0" : "1";
      btn.textContent = open ? "显示全部" : "收起";
    });
  });

  // ── share modal ──────────────────────────────────────────────────────
  const modal = $("#share-modal");
  const openers = $$("[data-open-share]");
  const closers = $$("[data-close-share]");
  openers.forEach((b) => b.addEventListener("click", () => modal && modal.classList.add("open")));
  closers.forEach((b) => b.addEventListener("click", () => modal && modal.classList.remove("open")));
  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) modal.classList.remove("open");
    });
  }

  // ── copy buttons ─────────────────────────────────────────────────────
  $$("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = document.getElementById(btn.dataset.copy);
      const text = target ? (target.value || target.textContent || "") : "";
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        const old = btn.textContent;
        btn.textContent = "已复制";
        setTimeout(() => (btn.textContent = old), 1600);
      } catch (e) {
        if (target && target.select) target.select();
      }
    });
  });

  // ── keyboard ─────────────────────────────────────────────────────────
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== search && !/input|textarea|select/i.test(document.activeElement.tagName)) {
      e.preventDefault();
      if (search) search.focus();
    }
    if (e.key === "Escape" && modal) modal.classList.remove("open");
  });

  // ── print ────────────────────────────────────────────────────────────
  const printBtn = $("#print-btn");
  if (printBtn) printBtn.addEventListener("click", () => window.print());
})();
