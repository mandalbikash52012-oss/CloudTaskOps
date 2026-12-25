/* Progressive AI incident triage: calls the read-only v2 endpoint and renders
   server-provided text with textContent (safe under strict CSP). */
(function () {
  "use strict";
  var button = document.getElementById("ai-triage-button");
  var result = document.getElementById("ai-triage-result");
  if (!button || !result) { return; }

  function badge(text, extraClass) {
    var span = document.createElement("span");
    span.className = "badge " + (extraClass || "badge-info");
    span.textContent = text;
    return span;
  }

  function render(data) {
    result.replaceChildren();

    var meta = document.createElement("div");
    meta.className = "toolbar";
    meta.appendChild(badge("Suggested severity: " + data.suggested_severity,
      "badge-" + data.suggested_severity));
    meta.appendChild(badge(data.label || data.source,
      data.source === "gemini" ? "badge-ok" : "badge-secondary"));
    result.appendChild(meta);

    var summary = document.createElement("p");
    summary.textContent = data.summary;
    result.appendChild(summary);

    var heading = document.createElement("h3");
    heading.textContent = "Troubleshooting checklist";
    result.appendChild(heading);

    var list = document.createElement("ol");
    (data.troubleshooting_steps || []).forEach(function (step) {
      var item = document.createElement("li");
      item.textContent = step;
      list.appendChild(item);
    });
    result.appendChild(list);
    result.hidden = false;
  }

  button.addEventListener("click", function () {
    button.disabled = true;
    result.hidden = false;
    result.textContent = "Analyzing incident…";
    var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
    fetch(button.dataset.triageUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf }
    }).then(function (response) {
      return response.json().then(function (body) {
        if (!response.ok || !body.success) {
          throw new Error((body.error && body.error.message) || "Triage request failed.");
        }
        render(body.data);
      });
    }).catch(function (error) {
      result.replaceChildren();
      var alert = document.createElement("div");
      alert.className = "alert alert-error";
      alert.textContent = error.message || "Triage unavailable.";
      result.appendChild(alert);
    }).finally(function () {
      button.disabled = false;
    });
  });
}());
