// Alternate views consume only this response's authorized rows. Display geometry
// never changes a score, weight or target decision.
document.addEventListener("DOMContentLoaded", () => {
  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function action(text, fn) {
    const b = node("button", "secondary", text);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  }
  function svg(tag, attributes) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
    return el;
  }
  function plot(entries, weights) {
    const chart = svg("svg", {viewBox:"-134 -134 268 268", "aria-hidden":"true", class:"polar"});
    if (weights) {
      const total = entries.reduce((sum, r) => sum + r.weight, 0);
      let offset = 0;
      for (const [i, item] of entries.entries()) {
        const slice = svg("circle", {cx:0, cy:0, r:90, fill:"none", "stroke-width":34,
          pathLength:total, "stroke-dasharray":item.weight + " " + total,
          "stroke-dashoffset":-offset, transform:"rotate(-90)", class:"slice shade" + i % 6});
        item.point = slice;
        chart.append(slice);
        offset += item.weight;
      }
      const center = svg("text", {x:0, y:5});
      center.textContent = "Weights";
      chart.append(center);
    } else {
      const point = (i, radius) => {
        const a = i * 2 * Math.PI / entries.length;
        return [radius * Math.sin(a), -radius * Math.cos(a)];
      };
      for (const radius of [25,50,75,100]) {
        chart.append(svg("circle", {r:radius, class:"grid-line"}));
      }
      const points = [];
      for (const [i, item] of entries.entries()) {
        const [x,y] = point(i,100);
        chart.append(svg("line", {x2:x,y2:y,class:"grid-line"}));
        const [tx,ty] = point(i,116);
        const label = svg("text",{x:tx,y:ty+4});
        label.textContent = i+1;
        chart.append(label);
        const [cx,cy] = point(i,item.value);
        item.point = svg("circle",{cx,cy,r:4,class:"vertex"});
        points.push([cx,cy].join(","));
      }
      chart.append(svg("polygon",{points:points.join(" "),class:"outline"}), ...entries.map(r=>r.point));
    }
    return chart;
  }
  function enhance(source) {
    const {view, title, target} = source.dataset;
    const matrix = view === "matrix";
    const roster = view === "roster";
    const outcome = ["program","learning"].includes(view);
    const rows = Array.from(source.querySelectorAll(outcome ? ".po,.lo-row" : "tbody tr"));
    if (!rows.length) return;
    const bar = node("div","visual-tools controls");
    const modes = node("div","modes");
    modes.setAttribute("role","group");
    modes.setAttribute("aria-label",title + " view");
    bar.append(modes);
    source.before(bar);
    if (matrix) {
      const key = node("span","fine","Darker cells carry more weight. Dashes mean unmapped.");
      const cells = [...source.querySelectorAll("td a.weight")];
      const high = cells.reduce((max, el)=>Math.max(max, Number(el.textContent)),0);
      for (const link of cells) link.parentNode.style.setProperty("--level", 8+60*Number(link.textContent)/high+"%");
      const set = heat => {
        source.classList.toggle("heat",heat);
        key.hidden = !heat;
        [...modes.children].forEach((b,i)=>b.setAttribute("aria-pressed",i===Number(heat)));
      };
      modes.append(action("Table",()=>set(false)),action("Heatmap",()=>set(true)));
      bar.append(key);
      set(false);
      return;
    }

    const data = rows.flatMap((row,i)=>{
      const badge = row.querySelector("[data-band]");
      if (!badge) return [];
      const value = badge.dataset.value === undefined ? null : Number(badge.dataset.value);
      const text = badge.textContent.trim();
      const label = row.dataset.name || row.querySelector(".po-label strong, .lo-row a, th").textContent.trim().replace(/\s+/g," ");
      const detail = row.dataset.number || row.querySelector(".po > div p, .lo-row > div")?.textContent.trim()
        || row.querySelector(".ranks")?.textContent.trim() || row.dataset.detail || "";
      const info = detail.replace(/\s+/g," ");
      return [{row,i,value,text,label,info,weight:Number(row.dataset.weight),band:badge.dataset.band}];
    });
    if (!data.length) {bar.remove();return;}
    const panel = node("div","visual controls");
    source.after(panel);
    let mode;
    const metric = document.querySelector("#metric");
    const status = node("span","fine");
    status.setAttribute("role","status");
    const expand = action("Expand",()=>panel.requestFullscreen().catch(()=>{status.textContent="Fullscreen unavailable.";}));
    const studentView = source.closest(".dashboard");
    const choices = [outcome?"List":"Table","Cards","Chart","Heatmap"];
    if (outcome) choices.push("Radar");
    if (view==="assessments") choices.push("Weights");

    function render() {
      const original = mode === choices[0];
      const visible = data.filter(d=>!d.row.hidden);
      const selected = visible.filter(d=>d.check?.checked);
      const items = data.some(d=>d.check?.checked) ? selected : visible;
      if (roster) status.textContent = selected.length + " selected · " + visible.length + " visible";
      source.classList.toggle("visual-source", !original);
      panel.hidden = original;
      const fullscreen = document.fullscreenElement === panel;
      expand.hidden = original || !document.fullscreenEnabled || fullscreen;
      for (const b of modes.children) b.setAttribute("aria-pressed", b.textContent === mode);
      panel.replaceChildren();
      if (original) return;
      const radar = mode==="Radar", weights = mode==="Weights";
      const missing = items.filter(d=>d.value===null);
      const plotted = radar ? items.filter(d=>d.value!==null) : items;
      const heading = node("h3", null, source.dataset.title);
      if (studentView) {
        const titleRow = node("div", "heading");
        titleRow.append(heading, fullscreen ? action("Close", () => document.exitFullscreen()) : expand);
        panel.append(titleRow);
      } else {
        panel.append(heading);
      }
      if (!items.length) { panel.append(node("p","muted","No matching records."));return; }
      let legend = "Scores out of 100. Missing scores have no bar.";
      if (mode==="Heatmap") legend="Darker cells indicate higher scores. Missing scores are unshaded.";
      if (target && (mode==="Chart" || mode==="Cards")) legend+=" Vertical line at the selected target of "+target+".";
      if (weights) legend="Relative assessment weights in course grade units. Slice sizes show their share of the listed weights.";
      if (radar) legend="Rings mark 25, 50, 75 and 100. Only scored outcomes have axes. Unavailable: "+missing.length+".";
      panel.append(node("p","fine",legend));
      const layout = node("div","visual-body");
      const list = node("ul","graphic-list "+mode.toLowerCase());
      const polar = weights || (radar && plotted.length>=3 && plotted.length<=16);
      if (polar) {
        layout.classList.add("with-plot");
        layout.append(plot(plotted,weights));
      } else if (radar) {
        panel.append(node("p","note","A radar needs 3 to 16 scored outcomes for a readable comparison. Scores appear below."));
      }
      const tooltip = node("p","tip fine");
      tooltip.hidden = true;
      panel.append(tooltip);
      for (const [i,d] of (radar ? [...plotted,...missing] : items).entries()) {
        const li = node("li","visual-item");
        li.tabIndex = 0;
        const heading = node("span","visual-name");
        const rank = radar && polar && d.value!==null ? (i+1)+" · " : "";
        heading.append(node("strong",null,rank+d.label));
        if (d.info && (roster || mode==="Cards" || view==="report")) heading.append(node("small",null,d.info));
        if (weights) heading.prepend(node("i","swatch shade"+i%6));
        li.append(heading);
        if (mode==="Chart" || mode==="Cards") {
          const rail=node("span","track");
          if (d.value!==null) {
            const fill=node("i");
            fill.dataset.band=d.band;
            fill.style.width=d.value+"%";
            rail.append(fill);
            if(target) {
              const mark=node("i","marker");
              mark.style.left=target+"%";
              rail.append(mark);
            }
          } else rail.classList.add("unknown");
          li.append(rail);
        }
        if (mode==="Heatmap") {
          li.classList.toggle("unscored", d.value === null);
          if (d.value !== null) li.style.setProperty("--level", 6 + d.value * .62 + "%");
        }
        const amount=weights ? d.weight+" units" : d.text;
        li.append(node("strong","visual-value",amount));
        const link=d.row.querySelector(".edit-link, .lo-row a, .po a");
        if (link && mode==="Cards") li.append(link.cloneNode(true));
        const note = [d.label,d.info,amount].filter(Boolean).join(" · ");
        li.title=note;
        function highlight(on) {
          if(polar && d.point) d.point.classList.toggle("highlight",on);
          if (studentView && !d.info) return;
          tooltip.replaceChildren(node("span",null,note));
          tooltip.hidden=!on;
        }
        for(const event of ["mouseenter","focusin"]) li.addEventListener(event,()=>highlight(true));
        for(const event of ["mouseleave","focusout"]) li.addEventListener(event,()=>highlight(false));
        if (polar && d.point && (weights || d.value!==null)) {
          d.point.addEventListener("mouseenter",()=>highlight(true));
          d.point.addEventListener("mouseleave",()=>highlight(false));
        }
        list.append(li);
      }
      layout.append(list);
      panel.append(layout);
      if (fullscreen && !studentView) panel.prepend(action("Close",()=>document.exitFullscreen()));
    }
    function select(name) { mode=name;render(); }
    for(const choice of choices) modes.append(action(choice,()=>select(choice)));
    if(roster) {
      const sort=node("select");
      sort.setAttribute("aria-label","Sort roster");
      ["Student number","Name","Highest score","Lowest score"].forEach((name,i)=>sort.add(new Option(name,i)));
      sort.addEventListener("change",()=>{
        const key=sort.selectedIndex;
        data.sort((a,b)=>{
          if(key===0) return a.info.localeCompare(b.info,undefined,{numeric:true});
          if(key===1) return a.label.localeCompare(b.label);
          if(a.value===null || b.value===null) return Number(a.value===null)-Number(b.value===null);
          return key===2 ? b.value-a.value : a.value-b.value;
        });
        source.querySelector("tbody").append(...data.map(d=>d.row));
        render();
      });
      for(const d of data) {
        const box=node("input","compare");
        box.type="checkbox";
        box.setAttribute("aria-label","Compare "+d.label+" "+d.info);
        box.addEventListener("change",render);
        d.row.querySelector(".person").prepend(box);
        d.check=box;
      }
      bar.append(sort,action("Compare",()=>select("Chart")),action("Clear",()=>{
        data.forEach(d=>d.check.checked=false);
        select(choices[0]);
      }),status);
      source.addEventListener("filtered",render);
      if (metric) {
        const update = () => {
          const description = metric.selectedOptions[0].text;
          source.dataset.title = description.split(" · ")[0] + " scores";
          document.querySelector("#metric-description").textContent = description;
          for (const entry of data) {
            const values = [...entry.row.querySelectorAll(".metric-value")];
            values.forEach((value,i)=>value.hidden=i!==metric.selectedIndex);
            const cell = values[metric.selectedIndex];
            const badge = cell.querySelector("[data-band]");
            entry.value = badge.dataset.value === undefined ? null : Number(badge.dataset.value);
            entry.band = badge.dataset.band;
            entry.text = badge.textContent.trim();
            const state = entry.value===null ? "Missing" : cell.dataset.partial==="yes" ? "Partial" : "Complete";
            entry.row.querySelector(".coverage-state").textContent = state;
            if (state==="Partial") entry.text += " · Partial";
          }
          if (sort.selectedIndex>1) sort.dispatchEvent(new Event("change"));
          metric.dispatchEvent(new Event("metric-ready"));
        };
        metric.addEventListener("change",update);
        window.addEventListener("pageshow",update);
      }
    }
    if (!studentView) bar.append(expand);
    document.addEventListener("fullscreenchange",()=>{if(!panel.hidden) render();});
    select(choices[0]);
  }
  for (const source of document.querySelectorAll("[data-view]")) {
    try { enhance(source); } catch (error) {
      source.classList.remove("visual-source");
      source.before(node("p","note","Alternate views are unavailable. Original results follow."));
      console.error(error);
    }
  }
});
