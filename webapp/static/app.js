(function () {
  "use strict";

  // Theme initialization & toggle
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("lms-theme") || "light";
  root.setAttribute("data-theme", savedTheme);

  const themeBtn = document.getElementById("themeToggle");
  const SUN_SVG = '<svg class="svg-icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>';
  const MOON_SVG = '<svg class="svg-icon" viewBox="0 0 24 24"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>';
  function syncThemeBtn() {
    if (!themeBtn) return;
    themeBtn.innerHTML = root.getAttribute("data-theme") === "dark" ? SUN_SVG : MOON_SVG;
  }
  syncThemeBtn();
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("lms-theme", next);
      syncThemeBtn();
      renderCharts();
    });
  }

  // Mobile sidebar drawer
  const menuBtn = document.getElementById("menuToggle");
  const sidebar = document.getElementById("sidebar");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", function () {
      sidebar.classList.toggle("open");
    });
  }

  // Confirm prompts on data-confirm forms
  document.addEventListener("submit", function (e) {
    const msg = e.target.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) {
      e.preventDefault();
    }
  });

  // Tab switching
  document.querySelectorAll("[data-tabs]").forEach(function (wrap) {
    const btns = wrap.querySelectorAll(".tab-btn");
    const panels = wrap.querySelectorAll(".tab-panel");
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        const target = btn.getAttribute("data-tab");
        btns.forEach((b) => b.classList.toggle("active", b === btn));
        panels.forEach((p) => p.classList.toggle("active", p.getAttribute("data-panel") === target));
      });
    });
  });

  // Row selection to populate edit forms
  document.querySelectorAll("tr[data-fill]").forEach(function (row) {
    row.addEventListener("click", function () {
      const table = row.closest("table");
      if (table) {
        table.querySelectorAll("tr.selected").forEach((r) => r.classList.remove("selected"));
      }
      row.classList.add("selected");
      let payload = {};
      try {
        payload = JSON.parse(row.getAttribute("data-fill") || "{}");
      } catch (_err) {
        return;
      }
      const targetId = row.getAttribute("data-target-form");
      const form = targetId ? document.getElementById(targetId) : document;
      if (!form) return;
      Object.keys(payload).forEach(function (key) {
        const input = form.querySelector('[name="' + key + '"]');
        if (input) {
          input.value = payload[key] === null || payload[key] === undefined ? "" : String(payload[key]);
        }
      });
      const badge = form.querySelector("[data-mode-badge]");
      if (badge && payload._badge) {
        badge.textContent = payload._badge;
      }
      const preview = form.querySelector("[data-selection-preview]");
      if (preview && payload._preview) {
        preview.textContent = payload._preview;
      }
    });
  });

  // Clear form buttons
  document.querySelectorAll("[data-clear-form]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const form = document.getElementById(btn.getAttribute("data-clear-form"));
      if (!form) return;
      form.querySelectorAll("input, select").forEach(function (el) {
        if (el.type === "hidden" && el.name !== "csrf_token") {
          el.value = "";
        } else if (el.tagName === "SELECT") {
          el.selectedIndex = 0;
        } else if (el.type !== "hidden" && el.name !== "csrf_token") {
          el.value = "";
        }
      });
      const badge = form.querySelector("[data-mode-badge]");
      if (badge) badge.textContent = badge.getAttribute("data-default") || "New";
    });
  });

  // Live copy-count preview when selecting a book in Issue Books
  const issueBookSelect = document.getElementById("book_id");
  const bookCopiesBox = document.getElementById("bookCopiesBox");
  function syncBookCopies() {
    if (!issueBookSelect || !bookCopiesBox) return;
    const opt = issueBookSelect.options[issueBookSelect.selectedIndex];
    if (!opt || !opt.value) {
      bookCopiesBox.style.display = "none";
      return;
    }
    document.getElementById("copyTotal").textContent = opt.getAttribute("data-total") || "0";
    document.getElementById("copyAvail").textContent = opt.getAttribute("data-available") || "0";
    document.getElementById("copyIssued").textContent = opt.getAttribute("data-issued") || "0";
    bookCopiesBox.style.display = "flex";
  }
  if (issueBookSelect) {
    issueBookSelect.addEventListener("change", syncBookCopies);
    syncBookCopies();
  }

  // Reports student dropdown toggle
  const reportSel = document.getElementById("reportTypeSelect");
  const studentWrap = document.getElementById("reportStudentWrap");
  function toggleStudentSelect() {
    if (!reportSel || !studentWrap) return;
    studentWrap.style.display = reportSel.value === "student_history" ? "block" : "none";
  }
  if (reportSel) {
    reportSel.addEventListener("change", toggleStudentSelect);
    toggleStudentSelect();
  }

  // Dashboard SVG charts (no external CDN needed)
  function renderCharts() {
    const catEl = document.getElementById("categoryChart");
    const catJson = document.getElementById("categoryData");
    if (catEl && catJson) {
      const items = JSON.parse(catJson.textContent || "[]");
      const palette = ["#4F46E5", "#059669", "#0284C7", "#D97706", "#E11D48", "#7C3AED", "#0D9488", "#DB2777"];
      if (!items.length) {
        catEl.innerHTML = '<p class="muted">No books in catalog yet.</p>';
      } else {
        const maxVal = Math.max.apply(null, items.map((d) => Number(d.copies) || 0)) || 1;
        catEl.innerHTML = items.map(function (d, idx) {
          const pct = Math.max(4, Math.round((Number(d.copies) / maxVal) * 100));
          const color = palette[idx % palette.length];
          return (
            '<div style="margin-bottom:8px;">' +
              '<div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:3px;">' +
                '<span>' + escapeHtml(d.category_name) + '</span>' +
                '<strong>' + Number(d.copies) + '</strong>' +
              '</div>' +
              '<div style="height:10px;background:var(--surface);border-radius:6px;overflow:hidden;">' +
                '<div style="height:100%;width:' + pct + '%;background:' + color + ';border-radius:6px;"></div>' +
              '</div>' +
            '</div>'
          );
        }).join("");
      }
    }

    const actEl = document.getElementById("activityChart");
    const actJson = document.getElementById("activityData");
    if (actEl && actJson) {
      const data = JSON.parse(actJson.textContent || "{}");
      const labels = data.labels || [];
      const issued = data.issued || [];
      const returned = data.returned || [];
      const maxBar = Math.max(1, Math.max.apply(null, issued.concat(returned)));
      actEl.innerHTML =
        '<div style="display:flex;gap:14px;font-size:12px;margin-bottom:10px;">' +
          '<span style="display:inline-flex;align-items:center;gap:6px;"><span style="width:10px;height:10px;background:#4F46E5;border-radius:3px;display:inline-block;"></span>Issued</span>' +
          '<span style="display:inline-flex;align-items:center;gap:6px;"><span style="width:10px;height:10px;background:#059669;border-radius:3px;display:inline-block;"></span>Returned</span>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(' + Math.max(1, labels.length) + ',1fr);gap:10px;align-items:end;height:175px;padding-top:10px;border-bottom:1px solid var(--border);">' +
          labels.map(function (lbl, i) {
            const ih = Math.round(((issued[i] || 0) / maxBar) * 135);
            const rh = Math.round(((returned[i] || 0) / maxBar) * 135);
            return (
              '<div style="display:flex;flex-direction:column;align-items:center;justify-content:end;height:100%;">' +
                '<div style="display:flex;gap:4px;align-items:end;">' +
                  '<div title="Issued: ' + (issued[i] || 0) + '" style="width:16px;height:' + Math.max(3, ih) + 'px;background:#4F46E5;border-radius:4px 4px 0 0;"></div>' +
                  '<div title="Returned: ' + (returned[i] || 0) + '" style="width:16px;height:' + Math.max(3, rh) + 'px;background:#059669;border-radius:4px 4px 0 0;"></div>' +
                '</div>' +
                '<div style="font-size:11px;color:var(--muted);margin-top:6px;">' + escapeHtml(lbl) + '</div>' +
              '</div>'
            );
          }).join("") +
        '</div>';
    }
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  renderCharts();
})();
