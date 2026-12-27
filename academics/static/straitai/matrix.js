// Reuse the existing authorized edit destinations. The server-rendered detail
// list and forms remain fully usable with scripting disabled.
const matrix = document.querySelector(".matrix-panel");
const mappings = new Map();
for (const link of document.querySelectorAll("[data-link]")) {
  mappings.set(link.dataset.link, link);
}
for (const cell of matrix.querySelectorAll("[data-pair]")) {
  const source = mappings.get(cell.dataset.pair);
  if (!source) continue;

  const edit = source.querySelector(".mapping-edit").cloneNode(false);
  edit.className = "weight";
  edit.textContent = source.dataset.weight;
  edit.setAttribute("aria-label", source.querySelector(".mapping-edit").textContent.trim()
    + ", weight " + source.dataset.weight);
  cell.replaceChildren(edit);
}
matrix.hidden = false;
