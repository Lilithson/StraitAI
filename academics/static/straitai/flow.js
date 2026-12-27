(() => {
  const nodes = Array.from(document.querySelectorAll("[data-node]"));
  const links = Array.from(document.querySelectorAll("[data-from]"));
  const reset = document.querySelector("#reset-flow");
  const detail = document.querySelector("#flow-detail");
  let active;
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
      if (!link.hidden) {
        count++;
        if (key && (key === link.dataset.from || key === link.dataset.to)) weights.push(link.textContent.trim());
      }
    }
    const description = selected ? (selected.title || selected.textContent) : "All course links";
    detail.textContent = description + " · " + (count ? count+" links" : "Unmapped") + (weights.length ? " · "+weights.join(" / ") : "");
  }
  reset.hidden = false;
  reset.onclick = () => { active = null; show(); };
  for (const node of nodes) {
    node.onclick = () => { active = node; show(node); };
    node.onmouseenter = node.onfocus = () => show(node);
    node.onmouseleave = node.onblur = () => show(active);
  }
  show();
})();
