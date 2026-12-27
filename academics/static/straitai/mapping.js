// Long official outcome descriptions can be clipped by native selects.
for (const select of document.querySelectorAll("#editor select")) {
  const description = document.createElement("p");
  description.className = "selection";
  description.setAttribute("aria-hidden", "true");
  select.after(description);

  function showSelection() {
    description.textContent = select.value ? select.selectedOptions[0].text : "";
  }

  select.addEventListener("change", showSelection);
  window.addEventListener("pageshow", showSelection);
  showSelection();
}
