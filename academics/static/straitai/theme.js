// Share Django admin's three preference values. Apply before the first stylesheet.
(() => {
  const media = matchMedia("(prefers-color-scheme: dark)");
  let mode = "light";
  try {
    const saved = localStorage.getItem("theme");
    if (["light", "dark", "auto"].includes(saved)) mode = saved;
  } catch { /* Private browsing may disable storage. */ }

  function apply() {
    document.documentElement.dataset.palette = mode === "auto" ? (media.matches ? "dark" : "light") : mode;
  }
  apply();
  media.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", () => {
    for (const picker of document.querySelectorAll(".appearance")) {
      picker.value = mode;
      picker.hidden = false;
      picker.addEventListener("change", () => {
        mode = picker.value;
        apply();
        try { localStorage.setItem("theme", mode); } catch { /* Session only. */ }
      });
    }
  });
})();
