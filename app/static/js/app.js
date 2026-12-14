/* CloudTaskOps — progressive enhancement only.
   The application works without JavaScript; this file adds convenience. */

(function () {
  "use strict";

  /* ---------- Theme ---------- */
  var THEME_KEY = "cloudtaskops-theme";
  var stored = null;
  try {
    stored = window.localStorage.getItem(THEME_KEY);
  } catch (error) {
    stored = null; // storage may be disabled; fall back to system preference
  }
  var prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = stored || (prefersDark ? "dark" : "light");

  var themeToggle = document.getElementById("theme-toggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      try {
        window.localStorage.setItem(THEME_KEY, next);
      } catch (error) {
        /* ignore storage failures */
      }
    });
  }

  /* ---------- Mobile sidebar ---------- */
  var menuToggle = document.getElementById("menu-toggle");
  var sidebar = document.getElementById("sidebar");
  function closeMenu() {
    if (sidebar) {
      sidebar.classList.remove("is-open");
    }
    if (menuToggle) {
      menuToggle.setAttribute("aria-expanded", "false");
    }
  }
  if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", function () {
      var isOpen = sidebar.classList.toggle("is-open");
      menuToggle.setAttribute("aria-expanded", String(isOpen));
    });
    document.addEventListener("click", function (event) {
      if (sidebar.classList.contains("is-open") &&
          !sidebar.contains(event.target) &&
          !menuToggle.contains(event.target)) {
        closeMenu();
      }
    });
    sidebar.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });
  }

  /* ---------- Dialog helpers ---------- */
  function openDialog(dialog) {
    if (!dialog) { return; }
    if (typeof dialog.showModal === "function") {
      dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
  }
  function closeDialog(dialog) {
    if (!dialog) { return; }
    if (typeof dialog.close === "function") {
      dialog.close();
    } else {
      dialog.removeAttribute("open");
    }
  }

  document.querySelectorAll("[data-close]").forEach(function (button) {
    button.addEventListener("click", function () {
      closeDialog(button.closest("dialog"));
    });
  });
  document.querySelectorAll("dialog").forEach(function (dialog) {
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog) { closeDialog(dialog); }
    });
  });

  var taskDialog = document.getElementById("task-dialog");
  var taskForm = document.getElementById("task-form");
  var dialogTitle = document.getElementById("dialog-title");
  var submitButton = document.getElementById("dialog-submit");
  var fieldTitle = document.getElementById("field-title");
  var fieldDescription = document.getElementById("field-description");
  var fieldPriority = document.getElementById("field-priority");
  var fieldDue = document.getElementById("field-due");
  var fieldCompleted = document.getElementById("field-completed");

  function openCreate() {
    if (taskForm) {
      taskForm.action = taskForm.dataset.createUrl || window.location.pathname;
      dialogTitle.textContent = "Create a task";
      submitButton.textContent = "Create task";
      fieldTitle.value = "";
      fieldDescription.value = "";
      fieldPriority.value = "medium";
      fieldDue.value = "";
      fieldCompleted.checked = false;
    }
    openDialog(taskDialog);
  }

  document.querySelectorAll("#open-create, #open-create-empty").forEach(function (button) {
    button.addEventListener("click", openCreate);
  });

  document.querySelectorAll('[data-action="edit"]').forEach(function (button) {
    button.addEventListener("click", function () {
      if (!taskForm) { return; }
      taskForm.action = button.dataset.updateUrl;
      dialogTitle.textContent = "Edit task";
      submitButton.textContent = "Save changes";
      fieldTitle.value = button.dataset.title;
      fieldDescription.value = button.dataset.description;
      fieldPriority.value = button.dataset.priority;
      fieldDue.value = button.dataset.due;
      fieldCompleted.checked = button.dataset.completed === "true";
      openDialog(taskDialog);
    });
  });

  var deleteDialog = document.getElementById("delete-dialog");
  var deleteForm = document.getElementById("delete-form");
  var deleteName = document.getElementById("delete-task-name");

  document.querySelectorAll('[data-action="delete"]').forEach(function (button) {
    button.addEventListener("click", function () {
      if (!deleteForm) { return; }
      deleteForm.action = button.dataset.deleteUrl;
      deleteName.textContent = '"' + button.dataset.title + '"';
      openDialog(deleteDialog);
    });
  });

  /* ---------- Flash message toasts ---------- */
  document.querySelectorAll(".toast").forEach(function (toast) {
    var closeButton = toast.querySelector(".toast-close");
    if (closeButton) {
      closeButton.addEventListener("click", function () { toast.remove(); });
    }
    window.setTimeout(function () {
      if (toast.parentNode) { toast.remove(); }
    }, 6000);
  });

  /* ---------- Instant client-side search (enhancement) ---------- */
  var searchInput = document.getElementById("live-search");
  var taskRows = Array.prototype.slice.call(document.querySelectorAll(".task-row"));
  var emptySearch = document.getElementById("empty-search");
  var searchTimer = null;

  function applySearch() {
    var term = searchInput.value.trim().toLowerCase();
    var visible = 0;
    taskRows.forEach(function (row) {
      var match = (row.dataset.search || "").indexOf(term) !== -1;
      row.hidden = !match;
      if (match) { visible += 1; }
    });
    if (emptySearch) { emptySearch.hidden = visible !== 0 || term === ""; }
  }

  if (searchInput && taskRows.length) {
    searchInput.addEventListener("input", function () {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(applySearch, 180);
    });
  }
}());
