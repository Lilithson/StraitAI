(() => {
  const nodes = Array.from(document.querySelectorAll("[data-node]"));
  const links = Array.from(document.querySelectorAll("[data-from]"));
  const reset = document.querySelector("#reset-flow");
  const detail = document.querySelector("#flow-detail");
  const panel = document.querySelector("#flow");
  const grid = panel.querySelector(".flow-grid");
  const svg = grid.querySelector(".flow-paths");
  const expand = panel.querySelector("#expand-flow");
  const paths = new Map();
  let active;

  // Both the diagram and the fallback list use the same authorized mapping rows.
  function draw() {
    const bounds = grid.getBoundingClientRect();
    const boxes = new Map(nodes.map(node => [
      node.dataset.node, (node.closest(".node") || node).getBoundingClientRect()
    ]));
    for (const [link,path] of paths) {
      const start = boxes.get(link.dataset.from);
      const end = boxes.get(link.dataset.to);
      const x = start.right - bounds.left;
      const y = start.top + start.height / 2 - bounds.top;
      const u = end.left - bounds.left;
      const v = end.top + end.height / 2 - bounds.top;
      const bend = (u-x) * .52;
      path.setAttribute("d", `M ${x} ${y} C ${x+bend} ${y}, ${u-bend} ${v}, ${u} ${v}`);
    }
  }

  // The two sets of weights have independent scales. Never sum or route scores.
  const high = {a: 0, l: 0};
  for (const {dataset:edge} of links) {
    const stage = edge.from[0];
    high[stage] = Math.max(high[stage], Number(edge.weight));
  }
  for (const link of links) {
    const {from, weight} = link.dataset;
    const path = document.createElementNS(svg.namespaceURI, "path");
    const title = document.createElementNS(svg.namespaceURI, "title");
    title.textContent = link.textContent.trim();
    path.append(title);
    path.classList.toggle("program",from[0] === "l");
    path.setAttribute("stroke-width", 2 + 6 * Number(weight) / high[from[0]]);
    paths.set(link,path);
    svg.append(path);
  }
  if (paths.size) {
    panel.querySelector(".flow-key").hidden = false;
    draw();
    if ("ResizeObserver" in window) {
      const observer = new ResizeObserver(draw);
      observer.observe(grid);
      for (const node of nodes) observer.observe(node.closest(".node") || node);
    } else window.addEventListener("resize", draw);
  }

  function show(selected) {
    const key = selected?.dataset.node;
    const related = new Set([key]);
    // Walk ancestors and descendants independently. Do not include siblings.
    for (const [from,to] of [["from","to"],["to","from"]]) {
      const queue = [key];
      while (queue.length) {
        const current = queue.pop();
        for (const {dataset:edge} of links) {
          if (current !== edge[from] || related.has(edge[to])) continue;
          related.add(edge[to]);
          queue.push(edge[to]);
        }
      }
    }
    for (const node of nodes) {
      node.setAttribute("aria-pressed", String(node===active));
      node.classList.toggle("related",!!key && related.has(node.dataset.node));
    }
    const weights = [];
    let count = 0;
    for (const link of links) {
      link.hidden = !!key && !(related.has(link.dataset.from) && related.has(link.dataset.to));
      const path = paths.get(link);
      path.classList.toggle("faded",link.hidden);
      path.classList.toggle("lit",!!key && !link.hidden);
      if (!link.hidden) {
        count++;
        if (key && (key === link.dataset.from || key === link.dataset.to)) weights.push(link.textContent.trim());
      }
    }
    const description = selected ? (selected.title || selected.textContent.trim()) : "All mappings";
    detail.textContent = description + " · " + (count ? count+(count === 1 ? " link" : " links") : (key ? "Unmapped" : "No mappings yet")) + (weights.length ? " · "+weights.join(" / ") : "");
  }
  reset.hidden = !links.length;
  function clear() { active = null; show(); }
  reset.onclick = clear;
  panel.addEventListener("keydown", event => {
    if (event.key === "Escape" && !document.fullscreenElement) clear();
  });
  if (document.fullscreenEnabled && panel.requestFullscreen) {
    expand.hidden = false;
    expand.onclick = async () => {
      try {
        if (document.fullscreenElement === panel) await document.exitFullscreen();
        else await panel.requestFullscreen();
      } catch {
        detail.textContent = "Fullscreen unavailable. You can still explore the diagram here.";
      }
    };
    document.addEventListener("fullscreenchange", () => {
      expand.textContent = document.fullscreenElement === panel ? "Close" : "Expand";
      draw();
    });
  }
  for (const node of nodes) {
    node.onclick = () => { active = node; show(node); };
    node.onmouseenter = node.onfocus = () => show(node);
    node.onmouseleave = () => show(nodes.includes(document.activeElement) ? document.activeElement : active);
    node.onblur = () => show(active);
  }
  show();
})();
