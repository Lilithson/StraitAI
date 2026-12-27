// The full roster remains available without JavaScript. Filters never submit.
const controls = document.querySelector(".row-tools");
const search = controls.querySelector("input");
const statusFilter = controls.querySelector("select");
const feedback = document.querySelector(".filter-feedback");
const students = Array.from(document.querySelectorAll("#grade-rows tr"), row => ({
  row,
  identity: (row.cells[0].textContent + " " + row.cells[1].textContent).toLowerCase(),

}));

function filterRoster() {
  const query = search.value.trim().toLowerCase();
  let visible = 0;
  for (const { row, identity } of students) {
    const active = row.querySelector(".metric-value:not([hidden])") || row;
    const status = active.querySelector('[data-band="missing"]') ? "missing" : "recorded";
    row.hidden = !identity.includes(query) || (statusFilter.value && statusFilter.value !== status);
    if (!row.hidden) visible++;
  }
  feedback.textContent = !visible ? "No matches. Change the search or grade status."
    : visible === students.length ? "" : `Showing ${visible} of ${students.length} students`;
  const scroll = document.querySelector(".roster-scroll");
  scroll.scrollTop = 0;
  scroll.dispatchEvent(new Event("filtered"));
}

controls.hidden = false;
search.addEventListener("input", filterRoster);
statusFilter.addEventListener("change", filterRoster);
window.addEventListener("pageshow", filterRoster);
document.querySelector("#metric")?.addEventListener("metric-ready",filterRoster);
