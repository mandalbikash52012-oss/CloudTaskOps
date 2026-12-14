/* Progressive enhancement: theme, navigation, workspace switch, breadcrumb,
   confirmation dialogs and lightweight submit indicators. */
(function () {
  "use strict";

  var KEY = "cloudtaskops-platform-theme";
  var stored = null;
  try { stored = window.localStorage.getItem(KEY); } catch (e) { stored = null; }
  var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = stored || (dark ? "dark" : "light");

  var toggle = document.getElementById("theme-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      try { window.localStorage.setItem(KEY, next); } catch (e) { /* ignore */ }
    });
  }

  var menu = document.getElementById("menu-toggle");
  var sidebar = document.getElementById("sidebar");
  if (menu && sidebar) {
    menu.addEventListener("click", function () { sidebar.classList.toggle("is-open"); });
    document.addEventListener("click", function (event) {
      if (sidebar.classList.contains("is-open") &&
          !sidebar.contains(event.target) && !menu.contains(event.target)) {
        sidebar.classList.remove("is-open");
      }
    });
  }

  var sw = document.getElementById("workspace-switch");
  if (sw) {
    sw.addEventListener("change", function () {
      window.location.href = sw.dataset.switchBase + sw.value;
    });
  }

  var heading = document.querySelector(".topbar-title strong");
  var crumb = document.getElementById("breadcrumb-current");
  if (heading && crumb && heading.textContent.trim()) {
    crumb.textContent = heading.textContent.trim();
  }

  document.querySelectorAll(".confirm-form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm("Are you sure? This action cannot be undone.")) {
        event.preventDefault();
      }
    });
  });

  // Apply dynamic visual values without inline styles (strict CSP style-src 'self').
  document.querySelectorAll("[data-height]").forEach(function (el) { el.style.height = el.dataset.height; });
  document.querySelectorAll("[data-width]").forEach(function (el) { el.style.width = el.dataset.width; });
  document.querySelectorAll("[data-gradient]").forEach(function (el) { el.style.background = el.dataset.gradient; });

  document.querySelectorAll("select[data-auto-submit]").forEach(function (select) {
    select.addEventListener("change", function () { select.form.submit(); });
  });

  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var button = form.querySelector("button[type=submit]");
      if (!button || event.defaultPrevented) { return; }
      button.classList.add("is-loading");
      window.setTimeout(function () { button.classList.remove("is-loading"); }, 1200);
    });
  });
}());
