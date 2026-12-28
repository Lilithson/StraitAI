// Keep the normal inbox link usable while the private preview loads.
(() => {
  const container = document.querySelector("[data-preview]");
  if (!container) return;
  const token = document.querySelector(".account [name=csrfmiddlewaretoken]");
  if (token) {
    fetch(container.dataset.preview, {
      method: "POST",
      headers: {"X-CSRFToken": token.value},
      mode: "same-origin",
      redirect: "error",
    }).then(async response => {
      if (!response.ok) return;
      const preview = await response.text();
      const focused = container.contains(document.activeElement);
      container.innerHTML = preview;
      if (container.querySelector("[data-new-reminders]") && document.querySelector(".inbox")) {
        window.location.reload();
        return;
      }
      if (focused) container.querySelector("summary").focus();
    }).catch(() => {}); // The server-rendered link is the offline fallback.
  }
  container.addEventListener("focusout", event => {
    const menu = container.querySelector("details[open]");
    if (menu && event.relatedTarget && !container.contains(event.relatedTarget)) menu.open = false;
  });
  document.addEventListener("click", event => {
    const menu = container.querySelector("details[open]");
    if (menu && !container.contains(event.target)) menu.open = false;
  });
  container.addEventListener("keydown", event => {
    const menu = container.querySelector("details[open]");
    if (menu && event.key === "Escape") {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
})();
