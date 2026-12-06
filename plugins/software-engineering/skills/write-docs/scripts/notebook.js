(() => {
  const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const views = all(".view");
  const privacyRows = all("[data-privacy]");
  function disclose(row, expanded) {
    row.querySelector("[aria-controls]").setAttribute("aria-expanded", String(expanded));
    document.getElementById(row.dataset.privacy).classList.toggle("expanded", expanded);
  }
  for (const row of privacyRows) {
    disclose(row, false);
    row.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      disclose(row, row.querySelector("[aria-controls]").getAttribute("aria-expanded") !== "true");
    });
  }
  function route() {
    let hash;
    try { hash = decodeURIComponent(location.hash.slice(1)); } catch { hash = ""; }
    const target = document.getElementById(hash) || document.getElementById("why");
    const view = target.closest(".view") || views[0];
    const detail = target.closest(".detail");
    for (const v of views) {
      v.classList.toggle("active", v === view);
      v.classList.toggle("detail-view", v === view && !!detail);
    }
    for (const d of all(".detail")) d.classList.toggle("active", d === detail);
    for (const a of all(".tabs a, .check-link a")) {
      if (a.hash === "#" + view.id) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    }
    if (target.dataset.summary) highlight([target.dataset.summary], target.dataset.summary, null);
    if (target.dataset.step) highlight(target.dataset.step.split(" "), "", target);
    const category = privacyRows.find(row => row.dataset.privacy === hash);
    if (category) disclose(category, true);
    if (hash) target.scrollIntoView({block: "start"});
  }

  const nodes = all("#architecture > .drawing .comp:not(.open-box)");
  const chips = all("[data-pick]");
  const steps = all("[data-step]");
  function highlight(keys, selected, step) {
    for (const node of nodes) {
      const hit = keys.includes(node.dataset.k);
      node.classList.toggle("selected", hit);
      node.classList.toggle("dim", keys.length > 0 && !hit);
      node.closest("a").setAttribute("aria-pressed", String(hit));
    }
    for (const panel of all("[data-summary]")) panel.classList.toggle("active", panel.dataset.summary === selected);
    for (const chip of chips) chip.setAttribute("aria-pressed", String(chip.dataset.pick === selected));
    for (const s of steps) s.setAttribute("aria-pressed", String(s === step));
  }
  function pick(key) {
    highlight([key], key, null);
    document.querySelector(".summary.active")?.scrollIntoView({block: "nearest"});
  }
  for (const node of nodes) {
    const link = node.closest("a");
    link.setAttribute("role", "button");
    link.setAttribute("aria-pressed", "false");
    link.addEventListener("click", e => { e.preventDefault(); pick(node.dataset.k); });
    link.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(node.dataset.k); }
    });
  }
  for (const chip of chips) {
    chip.setAttribute("role", "button");
    chip.setAttribute("aria-pressed", "false");
    chip.addEventListener("click", e => { e.preventDefault(); pick(chip.dataset.pick); });
    chip.addEventListener("keydown", e => { if (e.key === " ") { e.preventDefault(); chip.click(); } });
  }
  for (const step of steps) {
    const light = () => highlight(step.dataset.step.split(" "), "", step);
    const row = step.closest("li");
    step.setAttribute("role", "button");
    step.setAttribute("aria-pressed", "false");
    row.addEventListener("focusin", light);
    row.addEventListener("click", e => {
      if (e.target.closest("a") && !step.contains(e.target)) return;
      e.preventDefault();
      light();
    });
    step.addEventListener("keydown", e => { if (e.key === " ") { e.preventDefault(); light(); } });
  }
  for (const register of all("[data-register]")) {
    const filters = all("[data-filter]", register);
    function apply() {
      for (const row of all("tr[data-status]", register)) {
        row.hidden = filters.some(f => f.value && row.dataset[f.dataset.filter] !== f.value);
      }
    }
    for (const filter of filters) filter.addEventListener("change", apply);
    apply();
  }
  document.documentElement.classList.add("interactive");
  window.addEventListener("hashchange", route);
  route();
})();
