/* Progressive enhancement only: theme + mobile navigation. */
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
    menu.addEventListener("click", function () {
      sidebar.classList.toggle("is-open");
    });
    document.addEventListener("click", function (event) {
      if (sidebar.classList.contains("is-open") &&
          !sidebar.contains(event.target) && !menu.contains(event.target)) {
        sidebar.classList.remove("is-open");
      }
    });
  }

  document.querySelectorAll(".confirm-form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm("Are you sure? This action cannot be undone.")) {
        event.preventDefault();
      }
    });
  });
}());
