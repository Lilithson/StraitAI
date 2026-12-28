// Link the two existing server-calculated stages without duplicating the engine.
(() => {
  const explorer = document.querySelector("#trace");
  const picker = explorer.querySelector("select");
  const items = [...document.querySelectorAll(".outcome-list li[id]")];
  if (!items.length) return;
  for (const item of items) {
    const context = item.querySelector(".outcome div > strong")?.textContent || "";
    picker.add(new Option([item.querySelector(".code").textContent, context].join(" "), item.id));
  }
  function trace() {
    const chosen = items.find(item=>item.id===picker.value);
    const neighbors = new Set([chosen]);
    for (const link of document.querySelectorAll(".outcome-list a[href^='#lo-']")) {
      const from = link.closest("li"), to = document.getElementById(link.hash.slice(1));
      if (from===chosen) neighbors.add(to);
      if (to===chosen) neighbors.add(from);
    }
    for (const item of items) {
      item.hidden = !!chosen && !neighbors.has(item);
      const details = item.querySelector("details");
      if (details) details.open = !!chosen && !item.hidden;
    }
    for (const list of document.querySelectorAll(".outcome-list")) {
      list.hidden = !list.querySelector("li:not([hidden])");
      list.previousElementSibling.hidden = list.hidden;
    }
    explorer.querySelector("output").textContent = chosen ? "Showing direct links and their calculation inputs." : "";
  }
  picker.onchange = trace;
  explorer.querySelector("button").onclick = () => { picker.value=""; trace(); };
  // A visible contribution may point beyond the current filtered set.
  window.addEventListener("hashchange",()=>{
    const target = document.getElementById(location.hash.slice(1));
    if (target?.hidden) { picker.value=""; trace(); target.scrollIntoView(); }
  });
  explorer.hidden = false;
})();
