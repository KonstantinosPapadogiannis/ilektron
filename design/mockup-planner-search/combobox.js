/* Mockup: the planner's vehicle field as an editable ARIA 1.2 combobox over the whole catalogue
   (step 2). Added to the live page by design/tools/shot-planner-search.cjs, after the page has
   drawn: it hides the planner's <select name="vehicle"> and puts this field in its grid cell.
   Every row comes from the live API behind Caddy (/api/v1/vehicles); nothing here is made up.
   The keyboard follows the APG editable combobox with list autocomplete: Down and Alt+Down open,
   Up and Down move, Enter chooses, Escape closes and puts the chosen vehicle back. */
(() => {
  // apps/web/src/lib/fleet.ts: the models checked by hand against the maker's spec sheet.
  const FLEET = [
    "f971d26b-2207-45d1-869b-6721d0b38a9b", "65ab6616-4b88-49fb-9563-2e51e0c66d83",
    "cfe2ae21-4c85-5f4f-0603-52980ce580f2", "438d036a-66dd-4dd0-8d0c-eeaa4e1e82cb",
    "776644a5-1ec8-cb13-92d1-ac9d10c36826", "bc318a9b-d468-c4f5-17d2-09ad143e453a",
    "b58bc94d-d929-ad71-d95b-08b877bf76ba", "b9e7c949-6ebd-4dc4-99f1-407805f8bb88",
    "3eeb9402-b4af-2db7-6c0a-93490753db61", "733c8dff-3281-4e5f-acef-a481f931711e",
    "f84478bc-3d6d-4fa6-9853-08ef9e9f6849", "8c8b6921-b0d7-41bd-8f45-fff68ed8b34a",
    "12bf535a-a2fb-55cf-cd1a-4433104a0108", "468bac3a-0cc5-4fc8-bd76-e635897463cb",
    "6d89611f-5622-f983-8949-fc6dedaf4b1a", "005874fa-8049-4ee7-925c-d46134d024d4",
    "32d73f44-3116-4fa0-ae7e-1067116094e5", "ffbc06b2-c096-4278-b367-977dc336e794",
    "dbd87e96-697f-4cf9-a2b8-1c3f57c54f8b", "a368aa50-fa4e-4842-b363-8b7a7e13977d",
    "91a05bbc-978f-4e36-9d36-5e59bee46c8d", "9a8e280a-5f21-9a8d-0f82-9623f72f1ae0",
    "de8dda4a-9233-4e50-8c2f-664db4bd8bcf",
  ];
  const FLEET_SET = new Set(FLEET);
  const DEFAULT_VEHICLE = "f971d26b-2207-45d1-869b-6721d0b38a9b";
  const LIMIT = 20;

  // fleet.ts BRAND_NAMES.
  const BRAND_NAMES = new Map([
    ["Skoda", "Škoda"], ["Mercedes", "Mercedes-Benz"], ["Mini", "MINI"], ["Maxus", "MAXUS"], ["Omoda", "OMODA"],
    ["Opel / Vauxhall", "Opel"], ["Vinfast", "VinFast"], ["Voyah", "VOYAH"],
  ]);
  // logos.ts CAR_LOGOS: the fleet table's sizes, drawn here at 0.72 to fit a 40 px slot.
  const CAR_LOGOS = {
    abarth: { file: "abarth.png", w: 30.5, h: 30.5 }, alfa: { file: "alfa.png", w: 36.5, h: 30.5 },
    alpine: { file: "alpine.png", light: true, w: 42.5, h: 21.5 },
    audi: { file: "audi.svg", light: true, w: 51, h: 17.5 }, bmw: { file: "bmw.svg", w: 30, h: 31 },
    byd: { file: "byd.svg", light: true, w: 56.5, h: 19 }, cadillac: { file: "cadillac.svg", w: 48, h: 19 },
    chevrolet: { file: "chevrolet.svg", w: 56, h: 56 }, citroen: { file: "citroen.png", w: 26, h: 32 },
    cupra: { file: "cupra.svg", light: true, w: 60, h: 10 }, dacia: { file: "dacia.png", w: 30, h: 30 },
    dongfeng: { file: "dongfeng.png", light: true, w: 56, h: 8 }, ds: { file: "ds.png", light: true, w: 69, h: 19 },
    elaris: { file: "elaris.svg", w: 56, h: 12.5 }, fiat: { file: "fiat.png", w: 36.5, h: 28 },
    fisker: { file: "fisker.svg", w: 35.5, h: 35.5 }, ford: { file: "ford.svg", w: 48.5, h: 19.5 },
    genesis: { file: "genesis.svg", w: 57, h: 11.5 }, gwm: { file: "gwm.png", w: 64.5, h: 17.5 },
    honda: { file: "honda.png", w: 58, h: 11.5 }, hongqi: { file: "hongqi.png", w: 35, h: 31 },
    hyundai: { file: "hyundai.svg", tint: "#002C5F", w: 42, h: 21.5 }, jaguar: { file: "jaguar.svg", w: 56.5, h: 7 },
    jeep: { file: "jeep.png", light: true, w: 47.5, h: 19 }, kgm: { file: "kgm.svg", w: 56, h: 9 },
    kia: { file: "kia.svg", w: 56, h: 13 }, lancia: { file: "lancia.png", w: 30, h: 30 },
    leapmotor: { file: "leapmotor.png", w: 35.5, h: 35.5 }, lexus: { file: "lexus.svg", w: 35.5, h: 25.5 },
    lotus: { file: "lotus.svg", w: 56, h: 12.5 }, lucid: { file: "lucid.svg", light: true, w: 45, h: 20.5 },
    man: { file: "man.webp", w: 40, h: 23 }, maserati: { file: "maserati.svg", light: true, w: 24, h: 33 },
    maxus: { file: "maxus.png", light: true, w: 39.5, h: 32 },
    mazda: { file: "mazda.svg", light: true, w: 33, h: 27 },
    mercedes: { file: "mercedes.svg", light: true, w: 31, h: 30 }, mg: { file: "mg.svg", w: 30, h: 30 },
    mini: { file: "mini.svg", w: 45.5, h: 21 }, mitsubishi: { file: "mitsubishi.svg", w: 32.5, h: 28 },
    nio: { file: "nio.svg", light: true, w: 31, h: 29 },
    nissan: { file: "nissan.png", multiply: true, w: 39.5, h: 39.5 }, omoda: { file: "omoda.png", w: 56, h: 7 },
    opel: { file: "opel.svg", w: 32, h: 28 }, ora: { file: "ora.png", light: true, w: 44, h: 20.5 },
    peugeot: { file: "peugeot.png", multiply: true, w: 38, h: 38 },
    polestar: { file: "polestar.svg", w: 56, h: 13.5 },
    porsche: { file: "porsche.png", multiply: true, w: 47.5, h: 47.5 },
    renault: { file: "renault.svg", w: 24.5, h: 32 }, seat: { file: "seat.svg", w: 31.5, h: 31 },
    skoda: { file: "skoda.svg", tint: "#0E3A2F", w: 56, h: 7.5 }, skywell: { file: "skywell.svg", w: 56, h: 10 },
    smart: { file: "smart.svg", multiply: true, w: 38.5, h: 38.5 }, ssangyong: { file: "ssangyong.svg", w: 56, h: 9 },
    subaru: { file: "subaru.webp", multiply: true, w: 64.5, h: 17.5 },
    tesla: { file: "tesla.svg", light: true, w: 48, h: 48 }, toyota: { file: "toyota.svg", w: 37.5, h: 37.5 },
    vinfast: { file: "vinfast.webp", w: 56, h: 11 },
    volkswagen: { file: "volkswagen.png", multiply: true, w: 30, h: 30 },
    volvo: { file: "volvo.svg", light: true, w: 30, h: 30 }, voyah: { file: "voyah.png", w: 56, h: 16 },
    xpeng: { file: "xpeng.svg", light: true, w: 56.5, h: 7.5 },
    zeekr: { file: "zeekr.svg", light: true, w: 56, h: 7 },
  };
  const SCALE = 0.72;

  // New copy, for approval; in the app these go to el.json and en.json.
  const TEXT = {
    el: {
      label: "Όχημα",
      help: "Γράψτε μάρκα ή μοντέλο. Με τα βέλη πάνω και κάτω κινείστε στη λίστα, με Enter επιλέγετε.",
      prompt: "Γράψτε μάρκα ή μοντέλο για να ψάξετε σε όλο τον κατάλογο.",
      checked: "Ελεγμένα από εμάς",
      catalogue: "Κατάλογος Open EV Data, χωρίς δικό μας έλεγχο",
      est: "εκτιμώμενη καμπύλη",
      dc: "kW DC",
      more: "Βλέπετε τα πρώτα {{count}}. Γράψτε περισσότερα για να στενέψει η λίστα.",
      count_one: "1 μοντέλο.", count_other: "{{count}} μοντέλα.",
      searching: "Ψάχνουμε…",
      none: "Κανένα μοντέλο για «{{query}}».",
      noneWhy: "Ψάχνουμε στη μάρκα, το μοντέλο και την έκδοση, όπως τα γράφει το Open EV Data. Δοκιμάστε λιγότερες λέξεις. Κάποια μοντέλα λείπουν από τον κατάλογο.",
      fail: "Η αναζήτηση δεν ολοκληρώθηκε.",
      failWhy: "Κρατάμε το όχημα που είχατε: {{name}}.",
      retry: "Ξαναδοκιμάστε",
      unchecked: "Το {{name}} είναι από τον κατάλογο Open EV Data, χωρίς δικό μας έλεγχο.",
      estimated: "Η καμπύλη φόρτισης είναι εκτιμώμενη, οπότε και τα λεπτά είναι κατά προσέγγιση.",
    },
    en: {
      label: "Vehicle",
      help: "Type a make or model. Use the up and down arrows to move through the list and Enter to choose.",
      prompt: "Type a make or model to search the whole catalogue.",
      checked: "Checked by us",
      catalogue: "Open EV Data catalogue, not checked by us",
      est: "estimated curve",
      dc: "kW DC",
      more: "Showing the first {{count}}. Type more to narrow the list.",
      count_one: "1 model.", count_other: "{{count}} models.",
      searching: "Searching…",
      none: "No model matches “{{query}}”.",
      noneWhy: "We search the make, model and version as Open EV Data writes them. Try fewer words. Some models are missing from the catalogue.",
      fail: "The search didn’t go through.",
      failWhy: "Your vehicle stays as it was: {{name}}.",
      retry: "Try again",
      unchecked: "The {{name}} comes from the Open EV Data catalogue and hasn’t been checked by us.",
      estimated: "Its charging curve is an estimate, so the minutes are approximate.",
    },
  };
  const lang = document.documentElement.lang.startsWith("en") ? "en" : "el";
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const t = (key, vars = {}) => TEXT[lang][key].replace(/\{\{(\w+)\}\}/g, (_, n) => vars[n]);
  const count = (n) => t(n === 1 ? "count_one" : "count_other", { count: n });
  const num = new Intl.NumberFormat(lang, { maximumFractionDigits: 1 });

  const stripAccents = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");
  const brandName = (b) => BRAND_NAMES.get(b) ?? b;
  const modelName = (v) => [v.model, v.variant].filter(Boolean).join(" ");
  const vehicleName = (v) => [brandName(v.brand), modelName(v)].join(" ");
  const brandKey = (b) => stripAccents(b).toLowerCase().split(/[\s/-]/)[0];
  // The source's own flag, and the extra rows that have no curve at all. window.__psMark1C shows
  // the README's question 7: also the rows whose DC kW is exactly their usable kWh (1C).
  const estimated = (v) => v.dc_curve_is_default || v.dc_curve === null
    || (window.__psMark1C === true && v.dc_max_kw === v.usable_kwh);

  // The checked models are filtered here as the API filters the catalogue: every word of the
  // query starts where a word of the name starts, its letters free to run on across spaces.
  const words = (s) => stripAccents(s).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  function matches(v, q) {
    const key = ` ${words(`${v.brand} ${vehicleName(v)}`)}`;
    const ws = stripAccents(q).toLowerCase().split(/\s+/).map((w) => w.replace(/[^a-z0-9]/g, "")).filter(Boolean);
    return ws.length > 0 && ws.every((w) => new RegExp(` ${w.split("").join(" ?")}`).test(key));
  }

  const select = document.querySelector('select[name="vehicle"]');
  const cell = select.parentElement;
  const hint = select.form.querySelector('p[id$="-hint"]');
  for (const n of cell.children) n.style.display = "none";
  const ps = document.createElement("div");
  ps.className = "ps";
  const skelRow = "<div><i></i><i></i><i></i></div>";
  ps.innerHTML = `
    <label id="ps-label" for="ps-input">${esc(t("label"))}</label>
    <div class="ps-box">
      <input id="ps-input" type="text" role="combobox" aria-autocomplete="list" aria-expanded="false"
        aria-controls="ps-list" aria-describedby="ps-help" autocomplete="off" autocapitalize="off" spellcheck="false">
      <svg class="ps-chev" width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5l5 5 5-5" fill="none" stroke="#000" stroke-width="2"/></svg>
    </div>
    <span id="ps-help" class="sr-only">${esc(t("help"))}</span>
    <div class="ps-pop" id="ps-pop" hidden>
      <p class="ps-prompt" id="ps-prompt" hidden>${esc(t("prompt"))}</p>
      <div class="ps-skel" id="ps-skel" aria-hidden="true" hidden>${skelRow.repeat(3)}</div>
      <div role="listbox" id="ps-list" class="ps-scroll" aria-labelledby="ps-label"></div>
      <p class="ps-more" id="ps-more" hidden></p>
      <div class="ps-note" id="ps-note" hidden></div>
    </div>
    <div class="sr-only" role="status" id="ps-status"></div>`;
  cell.append(ps);
  const $ = (id) => ps.querySelector(`#${id}`);
  const input = $("ps-input");
  const pop = $("ps-pop");
  const list = $("ps-list");

  let curated = [];
  let selected = null;
  let mode = "closed"; // browse | loading | results | none | error | closed
  let shown = null; // { checked, catalogue, more } on screen, kept while the next answer loads
  let query = "";
  let active = -1;
  let ctrl = null;
  let timer = 0;

  function logo(v) {
    const e = CAR_LOGOS[brandKey(brandName(v.brand))];
    if (!e) return "";
    const w = Math.round(e.w * SCALE), h = Math.round(e.h * SCALE);
    // logos.ts slotMargin at this scale: a box larger than the 56 x 32 slot keeps to it by negative margins.
    const margin = (slot, size) => +Math.min(0, (slot * SCALE - size) / 2).toFixed(2);
    const style = [`margin:${margin(32, h)}px ${margin(56, w)}px`, e.tint && `filter:url(#car-tint-${e.tint.slice(1).toLowerCase()})`];
    const cls = e.light ? ' class="light"' : e.multiply ? ' class="multiply"' : "";
    return `<img src="/logos/cars/${e.file}" alt="" width="${w}" height="${h}"${cls} style="${style.filter(Boolean).join(";")}">`;
  }
  function option(v) {
    const meta = [v.release_year ? `<span>${v.release_year}</span>` : "", estimated(v) ? `<span class="ps-est">${esc(t("est"))}</span>` : ""].join("");
    return `<li role="option" class="ps-opt" id="ps-o-${v.id}" data-id="${v.id}" aria-selected="${selected?.id === v.id}">
      <span class="ps-logo">${logo(v)}</span>
      <span class="ps-name"><span class="ps-brand">${esc(brandName(v.brand))}</span><span class="ps-model">${esc(modelName(v))}</span>${meta ? `<span class="ps-meta">${meta}</span>` : ""}</span>
      <span class="ps-nums"><span>${num.format(v.usable_kwh)}<small>kWh</small></span><span>${num.format(v.dc_max_kw)}<small>${esc(t("dc"))}</small></span></span>
    </li>`;
  }
  const group = (key, rows) => rows.length
    ? `<ul role="group" class="ps-group" aria-labelledby="ps-g-${key}"><li role="presentation" class="ps-head" id="ps-g-${key}">${esc(t(key))}</li>${rows.map(option).join("")}</ul>`
    : "";

  const options = () => [...list.querySelectorAll('[role="option"]')];
  const byId = new Map();
  const remember = (vs) => vs.forEach((v) => byId.set(v.id, v));

  function render() {
    const open = mode !== "closed";
    pop.hidden = !open;
    ps.toggleAttribute("data-open", open);
    const rows = mode === "browse" ? { checked: curated, catalogue: [], more: false } : shown;
    const showRows = open && rows && (mode === "browse" || mode === "results" || (mode === "loading" && shown));
    list.innerHTML = showRows ? group("checked", rows.checked) + group("catalogue", rows.catalogue) : "";
    list.hidden = !showRows;
    $("ps-prompt").hidden = mode !== "browse";
    $("ps-skel").hidden = !(mode === "loading" && !shown);
    $("ps-more").hidden = !(showRows && rows.more);
    $("ps-more").textContent = t("more", { count: LIMIT });
    const note = $("ps-note");
    note.hidden = mode !== "none" && mode !== "error";
    note.className = `ps-note${mode === "error" ? " fail" : ""}`;
    if (mode === "none") {
      note.innerHTML = `<svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true"><circle class="glass" cx="8.5" cy="8.5" r="6"/><path class="glass" d="M13 13l5 5"/></svg>
        <p><b>${esc(t("none", { query }))}</b>${esc(t("noneWhy"))}</p>`;
    } else if (mode === "error") {
      note.innerHTML = `<svg class="mark" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><circle cx="10" cy="10" r="10"/><path d="M10 4.5v7" stroke="#fff" stroke-width="2.4"/><circle cx="10" cy="15" r="1.4" fill="#fff"/></svg>
        <p><b>${esc(t("fail"))}</b>${esc(t("failWhy", { name: vehicleName(selected) }))}</p>
        <button type="button" class="btn btn--line" id="ps-retry">${esc(t("retry"))}</button>`;
      // The field takes the focus back first, so the hidden button does not drop it.
      $("ps-retry").addEventListener("click", () => { input.focus(); search(query); });
    }
    const n = showRows ? options().length : 0;
    input.setAttribute("aria-expanded", String(open && n > 0));
    list.setAttribute("aria-busy", String(mode === "loading"));
    const opt = options()[active];
    if (opt) {
      opt.classList.add("is-active");
      input.setAttribute("aria-activedescendant", opt.id);
      opt.scrollIntoView({ block: "nearest" });
    } else {
      input.removeAttribute("aria-activedescendant");
      list.scrollTop = 0; // a new answer starts at its top
    }
    const status = {
      browse: count(curated.length),
      loading: t("searching"),
      results: rows && `${count(n)}${rows.more ? ` ${t("more", { count: LIMIT })}` : ""}`,
      none: t("none", { query }),
      error: t("fail"),
    }[mode];
    // A new answer only: moving through the list is announced by the option itself.
    if (status && $("ps-status").textContent !== status) $("ps-status").textContent = status;
    if (!open) $("ps-status").textContent = "";
  }

  function move(to) {
    const n = options().length;
    if (!n) return;
    active = to < 0 ? -1 : Math.min(to, n - 1);
    options().forEach((o) => o.classList.remove("is-active"));
    render();
  }
  function choose(id) {
    selected = byId.get(id) ?? selected;
    input.value = vehicleName(selected);
    close();
    let note = hint.querySelector(".ps-chosen");
    if (!FLEET_SET.has(selected.id)) {
      if (!note) {
        note = document.createElement("span");
        note.className = "ps-chosen";
        note.id = "ps-chosen";
        hint.append(note);
      }
      note.textContent = `${t("unchecked", { name: vehicleName(selected) })}${estimated(selected) ? ` ${t("estimated")}` : ""}`;
      input.setAttribute("aria-describedby", "ps-help ps-chosen");
    } else {
      note?.remove();
      input.setAttribute("aria-describedby", "ps-help");
    }
  }
  function close() {
    clearTimeout(timer);
    ctrl?.abort();
    mode = "closed";
    active = -1;
    render();
  }
  function restore() {
    if (selected) input.value = vehicleName(selected);
  }
  function browse() {
    query = "";
    shown = null;
    mode = "browse";
    active = -1;
    render();
  }

  async function search(q) {
    ctrl?.abort();
    ctrl = new AbortController();
    mode = "loading";
    active = -1;
    render();
    try {
      const r = await fetch(`/api/v1/vehicles?query=${encodeURIComponent(q)}&limit=${LIMIT + 1}`, { signal: ctrl.signal });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const items = (await r.json()).items;
      remember(items);
      const page = items.slice(0, LIMIT);
      const checked = curated.filter((v) => matches(v, q) || page.some((x) => x.id === v.id));
      const catalogue = page.filter((v) => !FLEET_SET.has(v.id));
      shown = checked.length + catalogue.length ? { checked, catalogue, more: items.length > LIMIT } : null;
      mode = shown ? "results" : "none";
    } catch (e) {
      if (e.name === "AbortError") return;
      shown = null;
      mode = "error";
    }
    render();
  }

  input.addEventListener("focus", () => input.select());
  input.addEventListener("click", () => { if (mode === "closed") browse(); });
  input.addEventListener("input", () => {
    query = input.value.trim();
    clearTimeout(timer);
    if (!query) return browse();
    if (!shown) { mode = "loading"; active = -1; render(); }
    timer = setTimeout(() => search(query), 180);
  });
  input.addEventListener("keydown", (e) => {
    const open = mode !== "closed";
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) { browse(); if (!e.altKey) move(0); return; }
      if (!e.altKey) move(active + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) { browse(); move(options().length - 1); return; }
      move(active - 1);
    } else if (e.key === "Enter") {
      if (!open) return; // the planner's form sends, with the chosen vehicle
      e.preventDefault();
      const opt = options()[active];
      if (opt) choose(opt.dataset.id);
    } else if (e.key === "Escape") {
      if (open) { e.preventDefault(); close(); }
      restore();
    } else if (e.key === "Tab") {
      if (mode === "error" && !e.shiftKey) return; // on to the retry button, inside the field
      close();
      restore();
    }
  });
  // A press in the list keeps the focus in the field; a click on a row then chooses it.
  pop.addEventListener("mousedown", (e) => { if (!e.target.closest("button")) e.preventDefault(); });
  list.addEventListener("click", (e) => {
    const opt = e.target.closest('[role="option"]');
    if (opt) { choose(opt.dataset.id); input.focus(); }
  });
  ps.addEventListener("focusout", (e) => {
    if (ps.contains(e.relatedTarget)) return;
    close();
    restore();
  });

  (async () => {
    const r = await fetch(`/api/v1/vehicles?${FLEET.map((id) => `ids=${id}`).join("&")}`);
    curated = (await r.json()).items.sort((a, b) => vehicleName(a).localeCompare(vehicleName(b), lang));
    remember(curated);
    selected = byId.get(DEFAULT_VEHICLE);
    input.value = vehicleName(selected);
    window.__ps = { ready: true };
  })();
})();
