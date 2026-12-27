// Count the labels already rendered on the page. Scores and target decisions come
// from Django, and the SVG uses one unit of circumference per displayed record.
for (const chart of document.querySelectorAll("[data-distribution]")) {
  const source = document.getElementById(chart.dataset.distribution);
  const labels = source.querySelectorAll(chart.dataset.selector || "[data-band]");
  if (!labels.length) continue;

  const counts = new Map();
  for (const item of labels) {
    const key = item.dataset.result || item.dataset.band;
    counts.set(key, (counts.get(key) || 0) + 1);
  }

  const svg = chart.querySelector("svg");
  const track = svg.querySelector("circle");
  chart.querySelector("[data-total]").textContent = labels.length;
  let position = 0;
  for (const entry of chart.querySelectorAll("[data-key]")) {
    const count = counts.get(entry.dataset.key) || 0;
    entry.querySelector("b").textContent = count;
    if (!count) continue;

    const slice = track.cloneNode();
    slice.dataset.key = entry.dataset.key;
    slice.setAttribute("pathLength", labels.length);
    slice.setAttribute("stroke-dasharray", count + " " + labels.length);
    slice.setAttribute("stroke-dashoffset", -position);
    svg.append(slice);
    position += count;
  }

  const progress = chart.querySelector("progress");
  if (progress) {
    const missing = counts.get("missing") || 0;
    progress.value = labels.length - missing;
    chart.querySelector("[data-recorded]").textContent = progress.value;
    chart.querySelector("[data-missing]").textContent = missing;
  }
  chart.hidden = false;
}
