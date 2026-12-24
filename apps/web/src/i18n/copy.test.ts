// Checks that every text in the approved mockup made it into el.json / en.json unchanged,
// apart from the ones rewritten for ΜΥΦΑΗ (decision N4) and for the ranked plan (Φ4-T4),
// which are checked separately.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import type { TFunction } from "i18next";

import i18n from "./index";
import el from "./el.json";
import en from "./en.json";

const mockupDir = resolve(import.meta.dirname, "../../../../design/mockup-approved");
const html = readFileSync(`${mockupDir}/index.html`, "utf8");
const appJs = readFileSync(`${mockupDir}/app.js`, "utf8");

/** Evaluates one top-level object literal (`const NAME = {...};`) from the mockup's app.js. */
function mockupObject<T>(name: string): T {
  const start = appJs.indexOf(`const ${name} = {`);
  const end = appJs.indexOf("\n  };", start);
  if (start < 0 || end < 0) throw new Error(`${name} not found in app.js`);
  const literal = appJs.slice(appJs.indexOf("{", start), end + 4);
  return new Function(`return (${literal});`)() as T;
}

type Fn = (...args: unknown[]) => unknown;
const STRINGS = mockupObject<Record<"el" | "en", Record<string, unknown>>>("STRINGS");
const COPY_EN = mockupObject<Record<string, string>>("COPY_EN");

const squash = (s: string) => s.replace(/\s+/g, " ").trim();

/** Every key of a locale object, dotted. */
const keys = (o: object, prefix = ""): string[] =>
  Object.entries(o).flatMap(([k, v]) => (typeof v === "object" ? keys(v as object, `${prefix}${k}.`) : [`${prefix}${k}`]));

/** Mockup data-i18n key → our key and the values that reproduce the mockup's hard-coded numbers. */
const STATIC: Record<string, [string, Record<string, unknown>?]> = {
  skip: ["home.skipToPlan"],
  navLabel: ["header.navLabel"],
  navPlan: ["nav.plan"],
  navPoints: ["nav.points"],
  navFleet: ["nav.fleet"],
  navNetworks: ["nav.networks"],
  navDrivers: ["nav.drivers"],
  langLabel: ["header.langLabel"],
  ctaTop: ["header.cta"],
  h1a: ["home.h1a"],
  h1b: ["home.h1b"],
  h1c: ["home.h1c"],
  lede: ["home.lede"],
  fPoint: ["planner.point"],
  loadingPoints: ["planner.loadingPoints"],
  fCar: ["planner.car"],
  loadingCars: ["planner.loadingCars"],
  fFrom: ["planner.from"],
  fTo: ["planner.to"],
  socHint: ["planner.socHint"],
  fGo: ["planner.go"],
  heroAlt: ["hero.photoAlt"],
  slipTitle: ["slip.title"],
  stubCar: ["slip.car"],
  stubPoint: ["slip.point"],
  stubCharge: ["slip.charge"],
  stubEnergy: ["slip.energy"],
  stubRange: ["slip.range"],
  computing: ["slip.computing"],
  mapLabel: ["slip.mapLabel"],
  piraeusAlt: ["points.photoAlt"],
  pointsTitle: ["points.title"],
  pointsText: ["points.text", { km: 10 }],
  boardLabel: ["points.boardLabel"],
  bPoint: ["points.colPoint"],
  bAll: ["points.colAll"],
  bDc: ["points.colDc"],
  bFast: ["points.colFast"],
  bAction: ["points.colAction"],
  loadingBoard: ["points.loading"],
  rentalAlt: ["fleet.photoAlt"],
  fleetTitle: ["fleet.title"],
  fleetText2: ["fleet.text"],
  mModel: ["fleet.colModel"],
  mBattery: ["fleet.colBattery"],
  mDc: ["fleet.colDc"],
  mCurve: ["fleet.colCurve"],
  mTime: ["fleet.colTime", { from: 20, to: 80, stationKw: 150 }],
  modelsLabel: ["fleet.listLabel"],
  loadingModels: ["fleet.loading"],
  netTitle: ["networks.title"],
  netCaption: ["networks.caption"],
  nName: ["networks.colName"],
  nStations: ["networks.colStations"],
  nDc: ["networks.colDc"],
  nMax: ["networks.colMax"],
  loadingNets: ["networks.loading"],
  strongTitle: ["networks.strongTitle"],
  drvTitle: ["drivers.title"],
  drvText1: ["drivers.text1"],
  drvText2: ["drivers.text2"],
  driverAlt: ["drivers.photoAlt"],
  taxiAlt: ["contact.photoAlt"],
  ctTitle: ["contact.title"],
  ctText: ["contact.text"],
  eName: ["contact.name"],
  eCompany: ["contact.company"],
  eEmail: ["contact.email"],
  ePhone: ["contact.phone"],
  optional: ["contact.optional"],
  eFleet: ["contact.fleet"],
  eMsg: ["contact.message"],
  eSend: ["contact.send"],
  footNavLabel: ["footer.navLabel"],
  fProduct: ["footer.product"],
  fFor: ["footer.for"],
  fRental: ["footer.rental"],
  fLeasing: ["footer.leasing"],
  fSharing: ["footer.sharing"],
  fData: ["footer.data"],
  fPhotos: ["footer.photos"],
  footTm: ["footer.trademarks"],
};

/** Texts tied to OpenStreetMap in the mockup and rewritten for ΜΥΦΑΗ. */
const N4: Record<string, string> = {
  stickerText: "hero.sticker",
  netText: "networks.text",
  footData: "footer.dataLegal",
  footLive: "footer.live",
};

/**
 * Mockup STRINGS keys the plan no longer prints as the mockup did (Φ4-T4, approved 2026-12-24): it ranks by
 * cost and time, not by minutes and distance, and leaves stations for customers out. Checked below.
 */
const PLAN_COPY = ["statusReady", "note", "empty", "customers"];

/** Mockup STRINGS key → our key, the mockup's arguments and the matching i18next options. */
const DYNAMIC: [string, string, unknown[], Record<string, unknown>][] = [
  ["title", "meta.title", [], {}],
  ["markLabel", "header.markLabel", [], {}],
  ["pointGeo", "planner.myLocation", [], {}],
  ["min", "units.min", [], {}],
  ["km", "units.km", [], {}],
  ["m", "units.m", [], {}],
  ["fromPoint", "slip.fromPoint", [], {}],
  ["fromYou", "slip.fromYou", [], {}],
  ["directions", "slip.directions", [], {}],
  ["directionsLabel", "slip.directionsLabel", ["ΕΚΟ Κηφισίας"], { name: "ΕΚΟ Κηφισίας" }],
  ["pick", "slip.pick", [], {}],
  ["open247", "slip.open247", [], {}],
  ["hours", "slip.hours", ["07:00–23:00"], { hours: "07:00–23:00" }],
  ["widen", "slip.widen", [40], { km: 40 }],
  ["error", "common.error", [], {}],
  ["retry", "common.retry", [], {}],
  ["errSoc", "planner.errSoc", [], {}],
  ["errSocRange", "planner.errSocRange", [], { fromMin: 0, fromMax: 95, toMin: 10, toMax: 100 }],
  ["errGeo", "planner.errGeo", [], {}],
  ["errGeoOut", "planner.errGeoOut", [], {}],
  ["locating", "planner.locating", [], {}],
  ["yourLocation", "planner.yourLocation", [], {}],
  ["socRange", "slip.socRange", [20, 80], { from: 20, to: 80 }],
  ["rangeAdd", "slip.rangeAdd", [270], { km: 270 }],
  ["boardGo", "points.go", [], {}],
  ["boardGoLabel", "points.goLabel", ["Πειραιάς"], { name: "Πειραιάς" }],
  ["loadFail", "common.loadFail", [], {}],
  ["curveEst", "fleet.curveEst", [], {}],
  ["modelPlanLabel", "fleet.planLabel", ["Kia EV3"], { name: "Kia EV3" }],
  ["timeLabel", "fleet.time", [27, 270], { count: 27, km: 270 }],
  ["more", "fleet.more", [23], { count: 23 }],
  ["less", "fleet.less", [], {}],
  [
    "compare",
    "fleet.compare",
    ["Kia EV3", 30, "Dacia Spring", 22, "2,4", 30],
    { a: "Kia EV3", aMinutes: 30, b: "Dacia Spring", bMinutes: 22, ratio: "2,4", bKw: 30, stationKw: 150, from: 20, to: 80 },
  ],
  ["acOnly", "common.acOnly", [], {}],
  ["otherNets", "networks.otherNets", ["5", "A (3), B (2)"], { count: 5, list: "A (3), B (2)" }],
  ["errName", "contact.errName", [], {}],
  ["errEmailEmpty", "contact.errEmailEmpty", [], {}],
  ["errEmail", "contact.errEmail", [], {}],
  ["sending", "contact.sending", [], {}],
  ["sentTitle", "contact.sentTitle", [], {}],
  ["sentText", "contact.sentText", ["ops@example.gr"], { email: "ops@example.gr" }],
  ["sendErr", "contact.sendErr", [], {}],
];

let tEl: TFunction;
let tEn: TFunction;

beforeAll(async () => {
  if (!i18n.isInitialized) await new Promise((done) => i18n.on("initialized", done));
  tEl = i18n.getFixedT("el");
  tEn = i18n.getFixedT("en");
});

/** Every data-i18n* key in the mockup HTML with its Greek text. */
function mockupGreek(): Map<string, string> {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const out = new Map<string, string>();
  for (const node of doc.querySelectorAll("[data-i18n]")) out.set(node.getAttribute("data-i18n")!, squash(node.textContent ?? ""));
  for (const node of doc.querySelectorAll("[data-i18n-alt]")) out.set(node.getAttribute("data-i18n-alt")!, node.getAttribute("alt") ?? "");
  for (const node of doc.querySelectorAll("[data-i18n-aria]")) out.set(node.getAttribute("data-i18n-aria")!, node.getAttribute("aria-label") ?? "");
  return out;
}

describe("static copy", () => {
  it("covers every key in the mockup HTML and in COPY_EN", () => {
    const mapped = new Set([...Object.keys(STATIC), ...Object.keys(N4)]);
    expect([...mockupGreek().keys()].filter((k) => !mapped.has(k))).toEqual([]);
    expect(Object.keys(COPY_EN).filter((k) => !mapped.has(k))).toEqual([]);
  });

  it("matches the mockup’s Greek word for word", () => {
    const greek = mockupGreek();
    for (const [key, [ours, params]] of Object.entries(STATIC)) {
      expect(tEl(ours, params ?? {}), key).toBe(greek.get(key));
    }
  });

  it("matches the mockup’s English word for word", () => {
    for (const [key, [ours, params]] of Object.entries(STATIC)) {
      expect(tEn(ours, params ?? {}), key).toBe(COPY_EN[key]);
    }
  });
});

describe("dynamic copy", () => {
  it.each(["el", "en"] as const)("matches the mockup’s STRINGS.%s", (lang) => {
    const t = lang === "el" ? tEl : tEn;
    for (const [key, ours, args, params] of DYNAMIC) {
      const value = STRINGS[lang][key];
      const expected = typeof value === "function" ? (value as Fn)(...args) : value;
      expect(t(ours, params), `${key}(${args.join(", ")})`).toBe(expected);
    }
  });

  it.each(["el", "en"] as const)("matches the board cells and the driver facts in %s", (lang) => {
    const t = lang === "el" ? tEl : tEn;
    const cells = (STRINGS[lang].boardCells as Fn)("12", "7", "3");
    expect([t("points.cellAll", { count: 12 }), t("points.cellDc", { count: 7 }), t("points.cellFast", { count: 3 })]).toEqual(cells);
    for (const [key, label] of STRINGS[lang].facts as [string, string][]) {
      expect(t(`drivers.facts.${key}`)).toBe(label);
    }
  });

  it("checks every key of the mockup’s STRINGS somewhere in this file", () => {
    const checked = new Set([...DYNAMIC.map(([key]) => key), "boardCells", "facts", "stamp", ...PLAN_COPY]);
    for (const lang of ["el", "en"] as const) {
      expect(Object.keys(STRINGS[lang]).filter((key) => !checked.has(key)), lang).toEqual([]);
    }
  });

  it("uses the singular where the mockup always said the plural", () => {
    expect(tEl("slip.note", { count: 1, km: 15, vot: "20" })).toMatch(/^Ελέγξαμε 1 σταθμό σε/);
    expect(tEl("points.cellAll", { count: 1 })).toBe("1 φορτιστής");
    expect(tEn("fleet.time", { count: 1, km: 9 })).toBe("1 minute, +9 km of range");
    expect(tEl("networks.otherNets", { count: 1, list: "A (2)" })).toBe("Ακόμη 1 δίκτυο με λιγότερους σταθμούς: A (2).");
  });

  it("keeps the HTML tags of the comparison for <Trans>", () => {
    expect(tEl("fleet.compare", { a: "A", b: "B" }).match(/<b>/g)).toHaveLength(4);
    expect(tEn("fleet.compare", { a: "A", b: "B" }).match(/<b>/g)).toHaveLength(4);
  });
});

describe("ΜΥΦΑΗ texts (decision N4)", () => {
  it("credit ΜΥΦΑΗ instead of OpenStreetMap for station data", () => {
    for (const key of Object.values(N4)) {
      expect(tEl(key), key).toMatch(/ΜΥΦΑΗ/);
      expect(tEn(key), key).toMatch(/MYFAH/);
    }
    expect(tEl("hero.sticker")).not.toMatch(/OpenStreetMap/);
    expect(tEl("networks.text")).not.toMatch(/OpenStreetMap/);
  });

  it("carry the attribution the licence asks for", () => {
    expect(tEl("footer.dataLegal")).toContain("Δεδομένα: ΜΥΦΑΗ, Υπουργείο Υποδομών και Μεταφορών (CC BY 4.0)");
    expect(tEl("footer.dataLegal")).toContain("ευθύνεται ο κάθε φορέας ηλεκτροκίνησης");
    expect(tEn("footer.dataLegal")).toContain("(CC BY 4.0)");
    expect(tEl("footer.dataLegal")).toContain("OpenStreetMap");
  });

  it("formats the station count of the stamp by locale", () => {
    expect(tEl("networks.stamp", { count: 4358, updated: "16 Δεκεμβρίου 2026, 14:32" })).toBe(
      "Στοιχεία ΜΥΦΑΗ, τελευταία ενημέρωση 16 Δεκεμβρίου 2026, 14:32, 4.358 σταθμοί.",
    );
    expect(tEn("networks.stamp", { count: 4358, updated: "16 December 2026, 14:32" })).toBe(
      "MYFAH data, last updated 16 December 2026, 14:32, 4,358 stations.",
    );
  });
});

describe("slip plan copy (Φ4-T4, approved 2026-12-24)", () => {
  /** Our key, its options, and the approved Greek and English. */
  const APPROVED: [string, Record<string, unknown>, string, string][] = [
    ["slip.ready", {}, "Οι πιο συμφέρουσες στάσεις κοντά στο σημείο", "The best-value stops near the point"],
    ["slip.readyYou", {}, "Οι πιο συμφέρουσες στάσεις κοντά σας", "The best-value stops near you"],
    [
      "slip.note",
      { count: 203, km: 15, vot: "20" },
      "Ελέγξαμε 203 σταθμούς σε ακτίνα 15 χλμ. Η σειρά βγαίνει από το κόστος της φόρτισης και τον χρόνο ως το τέλος της, με κάθε ώρα να μετράει 20 €. Όσοι δεν φαίνονται ελεύθεροι τώρα ή δεν δηλώνουν τιμή έρχονται μετά.",
      "We checked 203 stations within 15 km. They are ranked by what the charge costs and the time until it is done, with each hour counted as €20. Stations that don’t show as free right now or don’t publish a price come after.",
    ],
    [
      "slip.empty",
      { km: 15 },
      "Σε 15 χλμ. από το σημείο δεν βρέθηκε φορτιστής που να εξυπηρετεί αυτό το μοντέλο τώρα.",
      "No charger within 15 km of the point can charge this model right now.",
    ],
    [
      "slip.emptyYou",
      { km: 15 },
      "Σε 15 χλμ. από εσάς δεν βρέθηκε φορτιστής που να εξυπηρετεί αυτό το μοντέλο τώρα.",
      "No charger within 15 km of you can charge this model right now.",
    ],
    [
      "slip.failRouting",
      {},
      "Η υπηρεσία δρομολόγησης δεν απαντά αυτή τη στιγμή, οπότε δεν μετρήθηκαν οι διαδρομές ως τους σταθμούς. Ξαναδοκιμάστε σε λίγο.",
      "The routing service isn’t answering right now, so the drives to the stations couldn’t be measured. Try again shortly.",
    ],
    ["slip.failServer", {}, "Ο διακομιστής απάντησε με σφάλμα. Ξαναδοκιμάστε σε λίγο.", "The server answered with an error. Try again shortly."],
  ];

  it.each(APPROVED)("prints %s as approved", (key, params, greek, english) => {
    expect(tEl(key, params)).toBe(greek);
    expect(tEn(key, params)).toBe(english);
  });

  it("formats the station count by locale, as the mockup did with Intl", () => {
    expect(tEl("slip.note", { count: 1234, km: 40, vot: "20" })).toMatch(/^Ελέγξαμε 1\.234 σταθμούς σε ακτίνα 40 χλμ\. /);
    expect(tEn("slip.note", { count: 1234, km: 40, vot: "20" })).toMatch(/^We checked 1,234 stations within 40 km\. /);
  });

  it("has no «customers only» tag, since the plan leaves those stations out", () => {
    expect(el.slip).not.toHaveProperty("customers");
    expect(en.slip).not.toHaveProperty("customers");
  });
});

describe("planner search copy (mockup-planner-search, 2026-12-24)", () => {
  const searchJs = readFileSync(resolve(mockupDir, "../mockup-planner-search/combobox.js"), "utf8");
  const start = searchJs.indexOf("const TEXT = {");
  const literal = searchJs.slice(searchJs.indexOf("{", start), searchJs.indexOf("\n  };", start) + 4);
  const TEXT = new Function(`return (${literal});`)() as Record<"el" | "en", Record<string, string>>;
  /** Texts the field shares with the rest of the page, under their own keys. */
  const SHARED: Record<string, string> = { label: "planner.car", est: "fleet.curveEst", retry: "common.retry" };
  /** The mockup's {{name}} style placeholders, filled the same way on both sides. */
  const VARS = { count: 20, query: "zoe", name: "Renault Zoe R110" };

  it.each(["el", "en"] as const)("matches the mockup’s TEXT.%s word for word", (lang) => {
    const t = lang === "el" ? tEl : tEn;
    const fill = (s: string) => s.replace(/\{\{(\w+)\}\}/g, (_, n: keyof typeof VARS) => String(VARS[n]));
    for (const [key, value] of Object.entries(TEXT[lang])) {
      if (key === "count_one" || key === "count_other") continue;
      expect(t(SHARED[key] ?? `planner.search.${key}`, VARS), key).toBe(fill(value));
    }
    expect(t("planner.search.count", { count: 1 })).toBe(TEXT[lang].count_one);
    expect(t("planner.search.count", { count: 7 })).toBe(TEXT[lang].count_other?.replace("{{count}}", "7"));
  });

  it("has every key of the field, and only the no-DC line besides (approved 2026-12-24)", () => {
    const ours = Object.keys(el.planner.search).map((k) => k.replace(/_(one|other)$/, ""));
    const mockup = Object.keys(TEXT.el).filter((k) => !SHARED[k]).map((k) => k.replace(/_(one|other)$/, ""));
    expect([...new Set(ours)].sort()).toEqual([...new Set([...mockup, "noDc"])].sort());
    expect(tEl("planner.search.noDc")).toBe("Δεν έχει γρήγορη φόρτιση (DC): φορτίζει μόνο σε φορτιστές AC.");
    expect(tEn("planner.search.noDc")).toBe("It has no fast (DC) charging: it charges on AC chargers only.");
    expect([tEl("common.acOnly"), tEn("common.acOnly")]).toEqual(["μόνο AC", "AC only"]);
  });
});

describe("weather copy (M19, approved 2026-12-24)", () => {
  const weatherJs = readFileSync(resolve(mockupDir, "../mockup-weather/weather.js"), "utf8");
  const start = weatherJs.indexOf("const T = {");
  const literal = weatherJs.slice(weatherJs.indexOf("{", start), weatherJs.indexOf("\n};", start) + 2);
  const T = new Function(`return (${literal});`)() as Record<"el" | "en", Record<string, string>>;
  /** The mockup's one slip line for the cold is one of two now, with the heat's. */
  const RENAMED: Record<string, string> = { "weather.slipTimes": "weather.slipTimes.cold" };
  /** Approved too, for the point page in Φ5; «δείγμα» (weather.sample) comes with the offline mode. */
  const LATER = ["weather.label.point"];
  /** Approved with the mockup's decisions 5 and 6, and not drawn in it. */
  const EXTRA: [string, string, string][] = [
    ["weather.advice.hot.slower", "Με υψηλή θερμοκρασία η φόρτιση μπορεί να αργήσει.", "In the heat, charging may take longer."],
    [
      "weather.slipTimes.hot",
      "Οι χρόνοι φόρτισης στο φύλλο δεν λαμβάνουν υπόψη τη ζέστη.",
      "The charging times on this slip don’t account for the heat.",
    ],
    ["weather.beyondHorizon", "Η πρόγνωση φτάνει ως 9 ημέρες μπροστά.", "Forecasts reach 9 days ahead."],
  ];
  const drawn = Object.keys(T.el).filter((k) => k.startsWith("weather.") && !LATER.includes(k));
  const noTags = (s: string) => s.replace(/<\/?\w+>/g, "");

  it.each(["el", "en"] as const)("matches the mockup’s T.%s word for word", (lang) => {
    const t = lang === "el" ? tEl : tEn;
    for (const key of drawn) {
      const value = T[lang][key]!;
      if (key === "weather.source") {
        // The mockup prints the source's name as its own link after this text.
        expect(noTags(t(key, { name: "MET Norway" })), key).toBe(`${value}MET Norway`);
      } else {
        expect(t(RENAMED[key] ?? key, { time: "20:00" }), key).toBe(value.replace("{{time}}", "20:00"));
      }
    }
  });

  it.each(EXTRA)("prints %s as approved", (key, greek, english) => {
    expect(tEl(key)).toBe(greek);
    expect(tEn(key)).toBe(english);
  });

  it("has the mockup’s texts and the approved ones, and nothing else", () => {
    const expected = [...drawn.map((k) => RENAMED[k] ?? k), ...EXTRA.map(([key]) => key)];
    expect(keys(el.weather, "weather.").sort()).toEqual(expected.sort());
  });

  it("keeps the source’s name in a tag, for the link to the licence", () => {
    expect(el.weather.source).toMatch(/<credit>\{\{name\}\}<\/credit>$/);
    expect(en.weather.source).toMatch(/<credit>\{\{name\}\}<\/credit>$/);
  });
});

describe("locales", () => {
  it("el and en have the same keys", () => {
    expect(keys(en).sort()).toEqual(keys(el).sort());
  });

  it("have no empty strings", () => {
    for (const k of keys(el)) expect(tEl(k), k).not.toBe("");
    for (const k of keys(en)) expect(tEn(k), k).not.toBe("");
  });
});
