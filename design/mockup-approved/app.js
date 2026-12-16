(() => {
  'use strict';

  const API = 'http://localhost:8000/api';
  const DEFAULT_POINT = 'ath-airport';
  const DEFAULT_CAR = 'f971d26b-2207-45d1-869b-6721d0b38a9b';
  const COMPARE = ['f971d26b-2207-45d1-869b-6721d0b38a9b', '005874fa-8049-4ee7-925c-d46134d024d4'];
  const PLAN_RADIUS = 15;
  const WIDE_RADIUS = 40;
  const MODELS_SHOWN = 12;
  const NETS_SHOWN = 12;
  const CURVE_MAX_KW = 250;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  // Models whose Open EV Data entry we checked against the manufacturer's spec sheet.
  const FLEET = [
    'f971d26b-2207-45d1-869b-6721d0b38a9b', '65ab6616-4b88-49fb-9563-2e51e0c66d83',
    'cfe2ae21-4c85-5f4f-0603-52980ce580f2', '438d036a-66dd-4dd0-8d0c-eeaa4e1e82cb',
    '776644a5-1ec8-cb13-92d1-ac9d10c36826', 'bc318a9b-d468-c4f5-17d2-09ad143e453a',
    'b58bc94d-d929-ad71-d95b-08b877bf76ba', 'b9e7c949-6ebd-4dc4-99f1-407805f8bb88',
    '3eeb9402-b4af-2db7-6c0a-93490753db61', '733c8dff-3281-4e5f-acef-a481f931711e',
    'f84478bc-3d6d-4fa6-9853-08ef9e9f6849', '8c8b6921-b0d7-41bd-8f45-fff68ed8b34a',
    '12bf535a-a2fb-55cf-cd1a-4433104a0108', '468bac3a-0cc5-4fc8-bd76-e635897463cb',
    '6d89611f-5622-f983-8949-fc6dedaf4b1a', '005874fa-8049-4ee7-925c-d46134d024d4',
    '32d73f44-3116-4fa0-ae7e-1067116094e5', 'ffbc06b2-c096-4278-b367-977dc336e794',
    'dbd87e96-697f-4cf9-a2b8-1c3f57c54f8b', 'a368aa50-fa4e-4842-b363-8b7a7e13977d',
    '91a05bbc-978f-4e36-9d36-5e59bee46c8d', '9a8e280a-5f21-9a8d-0f82-9623f72f1ae0',
    'de8dda4a-9233-4e50-8c2f-664db4bd8bcf',
  ];

  const NET_LOGOS = {
    'nrg incharge': { src: 'nrg.svg' },
    'DEI Blue': { src: 'deiblue.svg', light: true },
    'Chargespot': { src: 'chargespot.svg' },
    'Joltie': { src: 'joltie.svg' },
    'EKO Charge&Go': { src: 'eko.png' },
    'Blink': { src: 'blink.svg', light: true },
    'EV Loader': { src: 'evloader.png' },
    'Lidl': { src: 'lidl.svg' },
    'electrip': { src: 'electrip.svg', light: true },
    'EVziiin': { src: 'evziiin.png', light: true },
    'Fortizo': { src: 'fortizo.webp' },
    'ChargePlus': { src: 'chargeplus.png' },
  };
  const CAR_LOGOS = new Set(['tesla', 'volkswagen', 'kia', 'hyundai', 'mg', 'peugeot', 'skoda', 'volvo', 'renault', 'bmw', 'dacia', 'toyota', 'opel', 'jeep', 'mercedes', 'audi', 'mini', 'smart', 'citroen', 'polestar', 'nissan', 'ford', 'fiat']);
  const AIRPORT_CODES = { 'ath-airport': 'ATH', 'skg-airport': 'SKG', 'her-airport': 'HER', 'cha-airport': 'CHQ', 'rho-airport': 'RHO' };
  const SOCKETS = {
    type2_combo: 'CCS2', type2: 'Type 2', type2_cable: 'Type 2', chademo: 'CHAdeMO', schuko: 'Schuko',
    tesla_supercharger: 'Supercharger', tesla_supercharger_ccs: 'CCS2', cee_blue: 'CEE',
  };

  const STRINGS = {
    el: {
      title: 'ilektron: φόρτιση για στόλους ενοικίασης και leasing',
      markLabel: 'ilektron, αρχική',
      pointGeo: 'Η τοποθεσία μου',
      min: 'λεπτά',
      km: 'χλμ.',
      m: 'μ.',
      fromPoint: 'από το σημείο',
      fromYou: 'από εσάς',
      directions: 'Οδηγίες',
      directionsLabel: (n) => `Οδηγίες προς ${n} στους Χάρτες Google`,
      pick: 'Προτείνουμε',
      open247: 'Ανοιχτό 24/7',
      customers: 'Μόνο για πελάτες',
      hours: (h) => `Ωράριο ${h}`,
      statusReady: 'Οι πιο γρήγορες στάσεις κοντά στο σημείο',
      note: (n, r) => `Ελέγξαμε ${n} σταθμούς σε ακτίνα ${r} χλμ. Η σειρά βγαίνει από τα λεπτά φόρτισης και την απόσταση ως τον σταθμό.`,
      empty: (r) => `Δεν βρέθηκε φορτιστής με πρίζα για αυτό το μοντέλο σε ${r} χλμ. από το σημείο.`,
      widen: (r) => `Ψάξε σε ${r} χλμ.`,
      error: 'Δεν φτάσαμε στον διακομιστή. Ελέγξτε τη σύνδεση και ξαναδοκιμάστε.',
      retry: 'Ξαναδοκιμάστε',
      errSoc: 'Ο στόχος πρέπει να είναι πάνω από τη μπαταρία τώρα.',
      errSocRange: 'Η μπαταρία τώρα παίρνει τιμές από 0 έως 95% και ο στόχος από 10 έως 100%.',
      errGeo: 'Δεν πήραμε την τοποθεσία σας. Επιτρέψτε την πρόσβαση ή διαλέξτε σημείο από τη λίστα.',
      errGeoOut: 'Η τοποθεσία σας είναι εκτός Ελλάδας. Διαλέξτε σημείο από τη λίστα.',
      locating: 'Βρίσκουμε την τοποθεσία σας…',
      yourLocation: 'Η τοποθεσία σας',
      socRange: (a, b) => `${a} → ${b}%`,
      rangeAdd: (km) => `+${km} χλμ.`,
      boardGo: 'Πλάνο',
      boardGoLabel: (n) => `Πλάνο φόρτισης για ${n}`,
      boardCells: (a, b, c) => [`${a} φορτιστές`, `${b} με DC`, `${c} DC από 50 kW`],
      loadFail: 'Δεν φορτώθηκαν τα στοιχεία. Ελέγξτε ότι τρέχει ο διακομιστής.',
      curveEst: 'εκτιμώμενη καμπύλη',
      modelPlanLabel: (n) => `Πλάνο φόρτισης για ${n}`,
      timeLabel: (m, km) => `${m} λεπτά, +${km} χλμ. αυτονομία`,
      more: (n) => `Όλα τα μοντέλα (${n})`,
      less: 'Λιγότερα μοντέλα',
      compare: (a, am, b, bm, ratio, kw) =>
        `Στον ίδιο φορτιστή των 150 kW, ένα <b>${a}</b> πάει από 20% σε 80% σε <b>${am} λεπτά</b>. Ένα <b>${b}</b>, με μπαταρία ${ratio} φορές μικρότερη, θέλει <b>${bm} λεπτά</b>, γιατί δεν δέχεται πάνω από ${kw} kW.`,
      acOnly: 'μόνο AC',
      otherNets: (n, list) => `Ακόμη ${n} δίκτυα με λιγότερους σταθμούς: ${list}.`,
      stamp: (d, n) => `Στοιχεία OpenStreetMap της ${d}, ${n} σταθμοί.`,
      facts: [
        ['dc_150kw_plus', 'σταθμοί με φορτιστή από 150 kW'],
        ['dc_50kw_plus', 'σταθμοί με DC από 50 kW'],
        ['ccs_points', 'πρίζες CCS2 σε όλη τη χώρα'],
      ],
      errName: 'Γράψτε το ονοματεπώνυμό σας.',
      errEmailEmpty: 'Γράψτε το email σας για να σας απαντήσουμε.',
      errEmail: 'Το email δεν φαίνεται σωστό. Ελέγξτε το.',
      sending: 'Αποστολή…',
      sentTitle: 'Το λάβαμε',
      sentText: (e) => `Θα σας απαντήσουμε στο ${e}.`,
      sendErr: 'Δεν στάλθηκε. Ο διακομιστής δεν απάντησε, δοκιμάστε ξανά σε λίγο.',
    },
    en: {
      title: 'ilektron: charging for rental and leasing fleets',
      markLabel: 'ilektron, home',
      pointGeo: 'My location',
      min: 'min',
      km: 'km',
      m: 'm',
      fromPoint: 'from the point',
      fromYou: 'from you',
      directions: 'Directions',
      directionsLabel: (n) => `Directions to ${n} in Google Maps`,
      pick: 'Our pick',
      open247: 'Open 24/7',
      customers: 'Customers only',
      hours: (h) => `Hours ${h}`,
      statusReady: 'Quickest stops near the point',
      note: (n, r) => `We checked ${n} stations within ${r} km. They are ranked by charging minutes and the distance to the station.`,
      empty: (r) => `No charger with a socket for this model within ${r} km of the point.`,
      widen: (r) => `Search ${r} km`,
      error: 'We couldn’t reach the server. Check the connection and try again.',
      retry: 'Try again',
      errSoc: 'The target has to be above the current battery level.',
      errSocRange: 'Battery now goes from 0 to 95% and the target from 10 to 100%.',
      errGeo: 'We couldn’t get your location. Allow access or pick a point from the list.',
      errGeoOut: 'Your location is outside Greece. Pick a point from the list.',
      locating: 'Finding your location…',
      yourLocation: 'Your location',
      socRange: (a, b) => `${a} → ${b}%`,
      rangeAdd: (km) => `+${km} km`,
      boardGo: 'Plan',
      boardGoLabel: (n) => `Charging plan for ${n}`,
      boardCells: (a, b, c) => [`${a} chargers`, `${b} with DC`, `${c} DC from 50 kW`],
      loadFail: 'The data didn’t load. Check that the server is running.',
      curveEst: 'estimated curve',
      modelPlanLabel: (n) => `Charging plan for ${n}`,
      timeLabel: (m, km) => `${m} minutes, +${km} km of range`,
      more: (n) => `All models (${n})`,
      less: 'Fewer models',
      compare: (a, am, b, bm, ratio, kw) =>
        `On the same 150 kW charger, a <b>${a}</b> goes from 20% to 80% in <b>${am} minutes</b>. A <b>${b}</b>, with a battery ${ratio} times smaller, needs <b>${bm} minutes</b>, because it can’t take more than ${kw} kW.`,
      acOnly: 'AC only',
      otherNets: (n, list) => `${n} more networks with fewer stations: ${list}.`,
      stamp: (d, n) => `OpenStreetMap data from ${d}, ${n} stations.`,
      facts: [
        ['dc_150kw_plus', 'stations with a 150 kW+ charger'],
        ['dc_50kw_plus', 'stations with DC from 50 kW'],
        ['ccs_points', 'CCS2 sockets across the country'],
      ],
      errName: 'Enter your full name.',
      errEmailEmpty: 'Enter your email so we can reply.',
      errEmail: 'That email doesn’t look right. Check it.',
      sending: 'Sending…',
      sentTitle: 'Got it',
      sentText: (e) => `We’ll reply to ${e}.`,
      sendErr: 'Not sent. The server didn’t answer, try again shortly.',
    },
  };

  // Static copy for the EN switch. The Greek comes from the HTML itself.
  const COPY_EN = {
    skip: 'Skip to the charging plan',
    navLabel: 'Main',
    navPlan: 'Charging plan',
    navPoints: 'Handover points',
    navFleet: 'Fleet models',
    navNetworks: 'Networks',
    navDrivers: 'For drivers',
    langLabel: 'Language',
    ctaTop: 'Book a demo',
    h1a: 'Handover at 14:00',
    h1b: 'at the airport.',
    h1c: 'Where does it charge first?',
    lede: 'For rental, leasing and car-sharing companies running electric cars. Pick a handover point and a model. ilektron finds the compatible chargers around that point and works out how many minutes the charge takes, using that model’s own charging curve.',
    fPoint: 'Handover point',
    loadingPoints: 'Loading points…',
    fCar: 'Vehicle',
    loadingCars: 'Loading models…',
    fFrom: 'Battery now',
    fTo: 'Target',
    socHint: 'Above 80% DC charging slows down sharply. For a handover, 80% is usually enough.',
    fGo: 'Find a charger',
    heroAlt: 'Two people at a car park charger, one plugging the cable into a white Peugeot e-208',
    stickerText: 'chargers across Greece, on our map',
    slipTitle: 'Charging slip',
    stubCar: 'Vehicle',
    stubPoint: 'Handover',
    stubCharge: 'Charge',
    stubEnergy: 'Energy',
    stubRange: 'Range added',
    computing: 'Working it out…',
    mapLabel: 'Charger map',
    piraeusAlt: 'Piraeus from above, with the marina and the port',
    pointsTitle: 'Where are you handing over today?',
    pointsText: 'Airports, ports and stations where most pick-ups happen. Next to each point, how many chargers there are within 10 km. Pick a point to get its charging plan.',
    boardLabel: 'Chargers per handover point',
    bPoint: 'Point',
    bAll: 'Chargers',
    bDc: 'DC',
    bFast: 'DC 50 kW+',
    bAction: 'Action',
    loadingBoard: 'Loading the board…',
    rentalAlt: 'A traveller with a suitcase walks between parked rental cars under canopies',
    fleetTitle: 'Every model charges differently',
    fleetText2: 'So we don’t work with averages. For each model we keep the battery, the sockets and the DC charging curve, and we work out the time for every 1% of charge, capped by the charger’s power.',
    mModel: 'Model',
    mBattery: 'Battery',
    mDc: 'Max DC',
    mCurve: 'DC curve',
    mTime: '20→80% at 150 kW',
    modelsLabel: 'Electric models for fleets',
    loadingModels: 'Loading models…',
    netTitle: 'Every network on one map',
    netText: 'Your driver doesn’t need five apps to find a charger. We see the stations of every network listed on OpenStreetMap, with their power and sockets.',
    netCaption: 'Charging networks in Greece, by number of stations',
    nName: 'Network',
    nStations: 'Stations',
    nDc: 'With DC',
    nMax: 'Max power',
    loadingNets: 'Loading networks…',
    strongTitle: 'The most powerful chargers in Greece',
    drvTitle: 'The driver knows where to charge before setting off',
    drvText1: 'Along with the keys they get the charging slip: the station, the socket that fits their car, how far it is and how many minutes they’ll be charging.',
    drvText2: 'One tap opens the route in their phone’s maps. No hunting for a charger on the road, no arriving at a socket that doesn’t fit.',
    driverAlt: 'A driver leans on a Volkswagen ID.4 charging at a wall box',
    taxiAlt: 'A yellow taxi at a junction in central Athens, between neoclassical buildings',
    ctTitle: 'Tell us about your fleet',
    ctText: 'How many EVs you run and where you hand them over. We’ll send you a charging plan for your own points and your own models.',
    eName: 'Full name',
    eCompany: 'Company',
    eEmail: 'Email',
    ePhone: 'Phone',
    optional: '(optional)',
    eFleet: 'EVs in the fleet',
    eMsg: 'Handover points and anything else we should know',
    eSend: 'Send',
    footNavLabel: 'Footer',
    fProduct: 'Product',
    fFor: 'Who it’s for',
    fRental: 'Rental companies',
    fLeasing: 'Leasing and long-term rental',
    fSharing: 'Car sharing and car subscription',
    fData: 'Data',
    fPhotos: 'Unsplash photos',
    footData: 'Charging stations: © OpenStreetMap contributors, ODbL licence. Vehicle specs: Open EV Data, MIT licence. Base map: © Stadia Maps, © OpenMapTiles.',
    footLive: 'We don’t show live availability yet. A station may be busy or out of order when the driver arrives.',
    footTm: 'Charging network and manufacturer names and logos belong to their owners. They appear only to show which network a station belongs to and which model is being calculated. They don’t imply any partnership.',
  };
  const COPY_EL = { text: {}, aria: {}, alt: {} };

  const state = {
    lang: 'el',
    points: [],
    fleet: [],
    summary: null,
    networks: [],
    meta: null,
    plan: null,
    planQuery: null,
    planError: null,
    planRadius: PLAN_RADIUS,
    modelsOpen: false,
    geo: null,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const t = (key) => STRINGS[state.lang][key];
  const locale = () => (state.lang === 'el' ? 'el-GR' : 'en-GB');
  const fmt = (n, digits = 0) => new Intl.NumberFormat(locale(), { maximumFractionDigits: digits }).format(n);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  async function api(path, opts = {}) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 12000);
    try {
      const res = await fetch(API + path, { ...opts, signal: ctrl.signal });
      if (!res.ok) {
        const err = new Error(`HTTP ${res.status}`);
        err.status = res.status;
        try { err.body = await res.json(); } catch (_) { /* no body */ }
        throw err;
      }
      return await res.json();
    } finally {
      clearTimeout(timer);
    }
  }

  /* Charging physics, same as backend/app/services/public_data.py */
  function curveKw(curve, soc, fallback) {
    if (!curve || !curve.length) return fallback;
    if (soc <= curve[0].soc) return curve[0].kw;
    for (let i = 0; i < curve.length - 1; i++) {
      const a = curve[i];
      const b = curve[i + 1];
      if (a.soc <= soc && soc <= b.soc) {
        const span = (b.soc - a.soc) || 1;
        return a.kw + (b.kw - a.kw) * (soc - a.soc) / span;
      }
    }
    return curve[curve.length - 1].kw;
  }

  function chargeMinutes(v, from, to, stationKw) {
    let minutes = 0;
    for (let soc = from; soc < to;) {
      const step = Math.min(1, to - soc);
      const carKw = curveKw(v.dc.curve, soc + step / 2, v.dc.max_kw || 50);
      const kw = Math.max(Math.min(carKw, stationKw), 1);
      minutes += (v.battery_kwh * step / 100) / kw * 60;
      soc += step;
    }
    return minutes;
  }

  const rangeKm = (v, from, to) => Math.round((v.battery_kwh * (to - from) / 100) / v.consumption_kwh_100km * 100);

  /* Names */
  const brandKey = (b) => String(b).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().split(/[\s/-]/)[0];
  const carName = (v) => `${v.brand} ${v.model}`;
  const carFull = (v) => [v.brand, v.model, v.variant].filter(Boolean).join(' ');
  const pointName = (p) => (state.lang === 'en' ? p.name_en || p.name : p.name);
  const stationName = (s) => (state.lang === 'en' ? s.name_en || s.name : s.name) || s.brand || 'Σταθμός φόρτισης';

  function distance(m) {
    if (m < 1000) return `${fmt(Math.round(m / 10) * 10)} ${t('m')}`;
    return `${fmt(m / 1000, 1)} ${t('km')}`;
  }

  function netLogo(brand, cls = '') {
    const logo = NET_LOGOS[brand];
    if (!logo) return `<span class="net-name">${esc(brand || '')}</span>`;
    return `<img src="logos/networks/${logo.src}" alt="${esc(brand)}" class="${logo.light ? 'is-light' : ''} ${cls}" loading="lazy" decoding="async">`;
  }

  function carLogo(brand) {
    const key = brandKey(brand);
    if (!CAR_LOGOS.has(key)) return '<span class="model__logo" aria-hidden="true"></span>';
    return `<img class="model__logo" src="logos/cars/${key}.svg" alt="" width="32" height="32" loading="lazy">`;
  }

  /* i18n */
  function captureGreek() {
    $$('[data-i18n]').forEach((el) => { COPY_EL.text[el.dataset.i18n] = el.textContent; });
    $$('[data-i18n-aria]').forEach((el) => { COPY_EL.aria[el.dataset.i18nAria] = el.getAttribute('aria-label'); });
    $$('[data-i18n-alt]').forEach((el) => { COPY_EL.alt[el.dataset.i18nAlt] = el.getAttribute('alt'); });
  }

  function applyCopy() {
    const en = state.lang === 'en';
    $$('[data-i18n]').forEach((el) => {
      const k = el.dataset.i18n;
      const v = en ? COPY_EN[k] : COPY_EL.text[k];
      if (v != null) el.textContent = v;
    });
    $$('[data-i18n-aria]').forEach((el) => {
      const k = el.dataset.i18nAria;
      const v = en ? COPY_EN[k] : COPY_EL.aria[k];
      if (v != null) el.setAttribute('aria-label', v);
    });
    $$('[data-i18n-alt]').forEach((el) => {
      const k = el.dataset.i18nAlt;
      const v = en ? COPY_EN[k] : COPY_EL.alt[k];
      if (v != null) el.setAttribute('alt', v);
    });
    document.documentElement.lang = state.lang;
    document.title = t('title');
    $('.mark').setAttribute('aria-label', t('markLabel'));
    $$('.lang button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.lang === state.lang)));
  }

  function setLang(lang) {
    state.lang = lang;
    try { localStorage.setItem('ilektron-lang', lang); } catch (_) { /* storage blocked */ }
    applyCopy();
    renderAll();
  }

  function renderAll() {
    renderPointSelect();
    renderCarSelect();
    renderSticker();
    renderSlip();
    renderBoard(false);
    renderFleetCompare();
    renderModels();
    renderNetworks();
    renderStrongest();
    renderFacts();
    renderStamp();
  }

  /* Planner selects */
  function renderPointSelect() {
    const sel = $('#f-point');
    if (!state.points.length) return;
    const current = sel.value || DEFAULT_POINT;
    const opts = state.points.map((p) => `<option value="${esc(p.id)}">${esc(pointName(p))}</option>`);
    opts.push(`<option value="__geo">${esc(t('pointGeo'))}</option>`);
    sel.innerHTML = opts.join('');
    sel.value = current;
  }

  function renderCarSelect() {
    const sel = $('#f-car');
    if (!state.fleet.length) return;
    const current = sel.value || DEFAULT_CAR;
    const byBrand = new Map();
    [...state.fleet].sort((a, b) => carFull(a).localeCompare(carFull(b))).forEach((v) => {
      if (!byBrand.has(v.brand)) byBrand.set(v.brand, []);
      byBrand.get(v.brand).push(v);
    });
    sel.innerHTML = [...byBrand].map(([brand, list]) =>
      `<optgroup label="${esc(brand)}">${list.map((v) => `<option value="${esc(v._id)}">${esc(carFull(v))}</option>`).join('')}</optgroup>`,
    ).join('');
    sel.value = current;
  }

  function renderSticker() {
    if (state.summary) $('#sticker-total').textContent = fmt(state.summary.total);
  }

  /* Planner */
  function showPlannerError(msg) {
    const el = $('#planner-error');
    el.textContent = msg || '';
    el.hidden = !msg;
  }

  function readPlanner() {
    const from = Number($('#f-from').value);
    const to = Number($('#f-to').value);
    const fromOk = Number.isFinite(from) && from >= 0 && from <= 95;
    const toOk = Number.isFinite(to) && to >= 10 && to <= 100;
    $('#f-from').setAttribute('aria-invalid', String(!fromOk || (toOk && to <= from)));
    $('#f-to').setAttribute('aria-invalid', String(!toOk || (fromOk && to <= from)));
    if (!fromOk || !toOk) return { error: t('errSocRange') };
    if (to <= from) return { error: t('errSoc') };
    return { point: $('#f-point').value, car: $('#f-car').value, from, to };
  }

  function getPosition() {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) { reject(new Error('no geolocation')); return; }
      navigator.geolocation.getCurrentPosition(
        (pos) => resolve({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
        reject,
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
      );
    });
  }

  async function runPlan({ radius = PLAN_RADIUS, scroll = false } = {}) {
    const q = readPlanner();
    if (q.error) { showPlannerError(q.error); return; }
    showPlannerError('');
    if (!q.car) return;

    const params = new URLSearchParams({ vehicle_id: q.car, soc_from: q.from, soc_to: q.to, radius_km: radius, limit: 6 });
    if (q.point === '__geo') {
      setSlipLoading(t('locating'));
      try {
        state.geo = await getPosition();
      } catch (_) {
        showPlannerError(t('errGeo'));
        renderSlip();
        return;
      }
      if (state.geo.lat < 34 || state.geo.lat > 42 || state.geo.lon < 19 || state.geo.lon > 30) {
        showPlannerError(t('errGeoOut'));
        renderSlip();
        return;
      }
      params.set('lat', state.geo.lat.toFixed(5));
      params.set('lon', state.geo.lon.toFixed(5));
    } else {
      params.set('point', q.point);
    }

    state.planQuery = q;
    state.planRadius = radius;
    setSlipLoading(t('statusReady'));
    if (scroll) focusSlip();
    const btn = $('.planner__go');
    btn.disabled = true;
    try {
      state.plan = await api(`/handover/plan?${params}`);
      state.planError = null;
    } catch (err) {
      state.plan = null;
      state.planError = err;
    } finally {
      btn.disabled = false;
    }
    renderSlip();
  }

  function focusSlip() {
    const slip = $('#plan');
    slip.scrollIntoView({ behavior: reduceMotion.matches ? 'auto' : 'smooth', block: 'start' });
    slip.focus({ preventScroll: true });
  }

  function setSlipLoading(status) {
    $('.slip').setAttribute('aria-busy', 'true');
    $('#slip-status').textContent = status;
    $('#options').innerHTML = '<li class="skeleton"></li><li class="skeleton"></li><li class="skeleton"></li>';
  }

  function renderSlip() {
    const slip = $('.slip');
    const status = $('#slip-status');
    const list = $('#options');
    slip.setAttribute('aria-busy', 'false');

    if (state.planError) {
      status.innerHTML = `${esc(t('error'))}<br><button type="button" class="btn btn--line" data-action="retry">${esc(t('retry'))}</button>`;
      list.innerHTML = '';
      clearMap();
      return;
    }
    const plan = state.plan;
    if (!plan) return;

    const v = plan.vehicle;
    $('#s-car').textContent = carFull(v);
    $('#s-point').textContent = plan.origin.id ? pointName(plan.origin) : t('yourLocation');
    $('#s-soc').textContent = t('socRange')(fmt(plan.soc_from), fmt(plan.soc_to));
    $('#s-energy').textContent = `${fmt(plan.energy_kwh, 1)} kWh`;
    $('#s-range').textContent = plan.range_added_km != null ? t('rangeAdd')(fmt(plan.range_added_km)) : '';
    $('#s-note').textContent = t('note')(fmt(plan.stations_considered), fmt(state.planRadius));

    if (!plan.options.length) {
      const wider = state.planRadius < WIDE_RADIUS
        ? `<br><button type="button" class="btn btn--line" data-action="widen">${esc(t('widen')(WIDE_RADIUS))}</button>`
        : '';
      status.innerHTML = `${esc(t('empty')(fmt(state.planRadius)))}${wider}`;
      list.innerHTML = '';
      drawMap(plan);
      return;
    }

    status.textContent = t('statusReady');
    const from = plan.origin.id ? t('fromPoint') : t('fromYou');
    list.innerHTML = plan.options.map((o, i) => {
      const s = o.station;
      const [lon, lat] = s.location.coordinates;
      const dc = o.current === 'DC';
      const hours = s.opening_hours
        ? `<span class="tag">${esc(s.opening_hours === '24/7' ? t('open247') : t('hours')(s.opening_hours))}</span>`
        : '';
      const city = s.address && s.address.city ? `${esc(s.address.city)}, ` : '';
      const name = stationName(s);
      return `<li class="opt-row" data-i="${i}" style="animation-delay:${i * 60}ms">
        <span class="opt-row__rank" aria-hidden="true">${i + 1}</span>
        <span class="opt-row__net">${netLogo(s.brand)}</span>
        <div class="opt-row__info">
          <p class="opt-row__name">${esc(name)}</p>
          <p class="opt-row__meta">${city}${esc(distance(o.distance_m))} ${esc(from)}.
            <a href="https://www.google.com/maps/dir/?api=1&amp;destination=${lat},${lon}" target="_blank" rel="noopener" aria-label="${esc(t('directionsLabel')(name))}">${esc(t('directions'))}</a></p>
          <p class="tags">
            ${i === 0 ? `<span class="tag tag--pick">${esc(t('pick'))}</span>` : ''}
            <span class="tag ${dc ? 'tag--dc' : ''}">${esc(SOCKETS[o.socket] || o.socket)} ${o.current} ${fmt(o.station_kw)} kW</span>
            ${hours}
            ${s.access === 'customers' ? `<span class="tag">${esc(t('customers'))}</span>` : ''}
          </p>
        </div>
        <p class="opt-row__min"><b>${fmt(o.minutes)}</b><span>${esc(t('min'))}</span></p>
      </li>`;
    }).join('');
    drawMap(plan);
  }

  /* Map */
  let map = null;
  let layer = null;
  let markers = [];

  function ensureMap() {
    if (map || !window.L) return map;
    map = L.map('map', { scrollWheelZoom: false, zoomControl: true, attributionControl: true });
    map.attributionControl.setPrefix('<a href="https://leafletjs.com/">Leaflet</a>');
    L.tileLayer('https://tiles.stadiamaps.com/tiles/alidade_smooth/{z}/{x}/{y}{r}.png', {
      maxZoom: 20,
      attribution: '&copy; <a href="https://stadiamaps.com/">Stadia Maps</a> &copy; <a href="https://openmaptiles.org/">OpenMapTiles</a> &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);
    layer = L.layerGroup().addTo(map);
    // The slip changes height as rows render and the layout reflows; refit so every pin stays in view.
    if ('ResizeObserver' in window) {
      let frame = 0;
      new ResizeObserver(() => {
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(fitPlan);
      }).observe($('#map'));
    }
    return map;
  }

  let planBounds = null;
  function fitPlan() {
    if (!map || !planBounds) return;
    map.invalidateSize();
    if (planBounds.length > 1) map.fitBounds(planBounds, { padding: [40, 40], maxZoom: 16 });
    else map.setView(planBounds[0], 13);
  }

  function clearMap() {
    if (layer) layer.clearLayers();
    markers = [];
  }

  function drawMap(plan) {
    if (!ensureMap()) return;
    clearMap();
    const origin = [plan.origin.lat, plan.origin.lon];
    L.marker(origin, {
      icon: L.divIcon({ className: 'pin-wrap', html: '<span class="pin pin--origin"></span>', iconSize: [22, 22], iconAnchor: [11, 11] }),
      title: plan.origin.id ? pointName(plan.origin) : t('yourLocation'),
      keyboard: false,
    }).addTo(layer);

    const bounds = [origin];
    plan.options.forEach((o, i) => {
      const [lon, lat] = o.station.location.coordinates;
      bounds.push([lat, lon]);
      const m = L.marker([lat, lon], {
        icon: L.divIcon({
          className: 'pin-wrap',
          html: `<span class="pin ${o.current === 'DC' ? 'pin--dc' : 'pin--ac'}">${i + 1}</span>`,
          iconSize: [30, 30],
          iconAnchor: [15, 15],
        }),
        title: stationName(o.station),
        zIndexOffset: (plan.options.length - i) * 1000,
      }).addTo(layer);
      m.bindTooltip(`${esc(stationName(o.station))}<br>${fmt(o.minutes)} ${esc(t('min'))}`, { direction: 'top', offset: [0, -14] });
      m.on('mouseover', () => highlight(i, true));
      m.on('mouseout', () => highlight(i, false));
      markers.push(m);
    });
    planBounds = bounds;
    fitPlan();
  }

  function highlight(i, on) {
    const row = $(`.opt-row[data-i="${i}"]`);
    if (row) row.classList.toggle('is-active', on);
    const m = markers[i];
    const pin = m && m.getElement() && m.getElement().querySelector('.pin');
    if (pin) pin.classList.toggle('is-active', on);
    if (m && on) m.setZIndexOffset(100000);
    else if (m) m.setZIndexOffset((markers.length - i) * 1000);
  }

  /* Departures board */
  const FLAP_WIDTH = 3;
  function flapHtml(n) {
    const digits = String(n).padStart(FLAP_WIDTH, ' ').split('');
    return digits.map((d) => `<span class="flap" data-final="${d.trim()}">${d.trim()}</span>`).join('');
  }

  function renderBoard(animate) {
    const rows = $('#board-rows');
    if (!state.points.length) return;
    rows.innerHTML = state.points.map((p) => {
      const code = AIRPORT_CODES[p.id];
      const cells = t('boardCells')(fmt(p.stations), fmt(p.dc_stations), fmt(p.dc_50kw_plus));
      return `<div class="board__row" role="row">
        <span class="board__name" role="cell">${code ? `<span class="board__code" aria-hidden="true">${code}</span>` : ''}${esc(pointName(p))}</span>
        <span class="board__num" role="cell"><span class="sr-only">${esc(cells[0])}</span><span aria-hidden="true">${flapHtml(p.stations)}</span></span>
        <span class="board__num" role="cell"><span class="sr-only">${esc(cells[1])}</span><span aria-hidden="true">${flapHtml(p.dc_stations)}</span></span>
        <span class="board__num" role="cell"><span class="sr-only">${esc(cells[2])}</span><span aria-hidden="true">${flapHtml(p.dc_50kw_plus)}</span></span>
        <span role="cell"><button type="button" class="board__go" data-point="${esc(p.id)}" aria-label="${esc(t('boardGoLabel')(pointName(p)))}">${esc(t('boardGo'))}</button></span>
      </div>`;
    }).join('');
    if (animate) armFlaps();
  }

  function armFlaps() {
    if (reduceMotion.matches || !('IntersectionObserver' in window)) return;
    const flaps = $$('#board-rows .flap');
    flaps.forEach((f) => { f.textContent = f.dataset.final ? '0' : ''; });
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      io.disconnect();
      // Each counter settles left to right, rows ripple down the board.
      $$('#board-rows .board__row').forEach((row, r) => {
        $$('.board__num', row).forEach((cell, col) => {
          $$('.flap', cell).forEach((f, c) => {
            const final = f.dataset.final;
            if (!final) return;
            let ticks = 4 + c * 2 + Math.min(r, 6);
            const spin = () => {
              f.classList.remove('is-flipping');
              // The last digit lands without a running animation, so the tile never sticks half-turned.
              if (ticks-- <= 0) { f.textContent = final; return; }
              void f.offsetWidth;
              f.classList.add('is-flipping');
              f.textContent = String((Number(f.textContent) + 1) % 10);
              setTimeout(spin, 70);
            };
            setTimeout(spin, r * 80 + col * 140);
          });
        });
      });
    }, { threshold: 0.35 });
    io.observe($('.board'));
  }

  /* Fleet */
  function renderFleetCompare() {
    const el = $('#fleet-compare');
    const a = state.fleet.find((v) => v._id === COMPARE[0]);
    const b = state.fleet.find((v) => v._id === COMPARE[1]);
    if (!a || !b) { el.textContent = ''; return; }
    const am = Math.round(chargeMinutes(a, 20, 80, 150));
    const bm = Math.round(chargeMinutes(b, 20, 80, 150));
    if (bm <= am) { el.textContent = ''; return; }
    const ratio = fmt(a.battery_kwh / b.battery_kwh, 1);
    el.innerHTML = t('compare')(esc(carName(a)), fmt(am), esc(carName(b)), fmt(bm), ratio, fmt(b.dc.max_kw));
  }

  function sparkline(v) {
    const w = 220;
    const h = 46;
    const curve = v.dc.curve && v.dc.curve.length ? v.dc.curve : [{ soc: 0, kw: v.dc.max_kw }, { soc: 100, kw: v.dc.max_kw }];
    const pts = [];
    for (let soc = 0; soc <= 100; soc += 2) {
      const kw = curveKw(curve, soc, v.dc.max_kw || 50);
      pts.push([soc / 100 * w, h - Math.min(kw, CURVE_MAX_KW) / CURVE_MAX_KW * h]);
    }
    const line = pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
    const area = `0,${h} ${line} ${w},${h}`;
    const dash = v.dc.curve_is_default ? ' stroke-dasharray="4 3"' : '';
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true" focusable="false">
      <polygon points="${area}" fill="#eeeff0"/>
      <polyline points="${line}" fill="none" stroke="#000" stroke-width="2" vector-effect="non-scaling-stroke"${dash}/>
    </svg>`;
  }

  function renderModels() {
    const list = $('#models');
    const more = $('#models-more');
    if (!state.fleet.length) return;
    const rows = state.fleet
      .map((v) => ({ v, min: chargeMinutes(v, 20, 80, 150), km: rangeKm(v, 20, 80) }))
      .sort((a, b) => a.min - b.min);
    list.innerHTML = rows.map(({ v, min, km }, i) => {
      const name = [v.model, v.variant].filter(Boolean).join(' ');
      return `<li class="model"${!state.modelsOpen && i >= MODELS_SHOWN ? ' hidden' : ''}>
        <div class="model__id">
          ${carLogo(v.brand)}
          <div>
            <span class="model__brand">${esc(v.brand)}</span>
            <button type="button" class="model__name" data-car="${esc(v._id)}" aria-label="${esc(t('modelPlanLabel')(carFull(v)))}">${esc(name)}</button>
          </div>
        </div>
        <p class="model__num">${fmt(v.battery_kwh, 1)}<small>kWh</small></p>
        <p class="model__num">${fmt(v.dc.max_kw)}<small>kW</small></p>
        <div class="model__curve">${sparkline(v)}${v.dc.curve_is_default ? `<span class="est">${esc(t('curveEst'))}</span>` : ''}</div>
        <p class="model__time" aria-label="${esc(t('timeLabel')(fmt(Math.round(min)), fmt(km)))}"><b>${fmt(Math.round(min))}</b><span>${esc(t('min'))}, ${esc(t('rangeAdd')(fmt(km)))}</span></p>
      </li>`;
    }).join('');
    more.hidden = rows.length <= MODELS_SHOWN;
    more.textContent = state.modelsOpen ? t('less') : t('more')(rows.length);
    more.setAttribute('aria-expanded', String(state.modelsOpen));
  }

  /* Networks */
  function renderNetworks() {
    const body = $('#nets');
    if (!state.networks.length) return;
    const top = state.networks.slice(0, NETS_SHOWN);
    const rest = state.networks.slice(NETS_SHOWN);
    const max = top[0].stations;
    const rows = top.map((n) => {
      const link = n.website
        ? `<a class="net" href="${esc(n.website)}" target="_blank" rel="noopener">`
        : '<span class="net">';
      const close = n.website ? '</a>' : '</span>';
      const logo = NET_LOGOS[n._id];
      return `<tr>
        <td>${link}<span class="net__logo">${logo ? netLogo(n._id) : ''}</span>${logo ? `<span class="sr-only">${esc(n._id)}</span>` : `<span class="net__name">${esc(n._id)}</span>`}${close}</td>
        <td class="num col-count"><span class="count"><span class="track" aria-hidden="true"><i style="width:${Math.max(3, n.stations / max * 100).toFixed(1)}%"></i></span><span class="count__n">${fmt(n.stations)}</span></span></td>
        <td class="num col-dc">${fmt(n.dc_stations)}</td>
        <td class="num">${n.max_dc_kw ? `${fmt(n.max_dc_kw)}<small>kW</small>` : `<span class="none">${esc(t('acOnly'))}</span>`}</td>
      </tr>`;
    });
    if (rest.length) {
      const names = rest.map((n) => `${n._id} (${fmt(n.stations)})`).join(', ');
      rows.push(`<tr class="nets__more"><td colspan="4">${esc(t('otherNets')(fmt(rest.length), names))}</td></tr>`);
    }
    body.innerHTML = rows.join('');
  }

  function renderStrongest() {
    const ol = $('#strongest');
    if (!state.summary) return;
    ol.innerHTML = state.summary.most_powerful.map((s) => {
      const city = s.address && s.address.city ? s.address.city : '';
      return `<li><b>${fmt(s.max_dc_kw)}<small>kW</small></b><span>${esc(stationName(s))}${city ? `<em>${esc(city)}</em>` : ''}</span></li>`;
    }).join('');
  }

  function renderStamp() {
    const meta = state.meta && state.meta.osm_stations;
    if (!meta || !meta.osm_timestamp) return;
    const d = new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(meta.osm_timestamp));
    $('#osm-stamp').textContent = t('stamp')(d, fmt(meta.count));
  }

  function renderFacts() {
    const dl = $('#driver-facts');
    if (!state.summary) return;
    const ccs = (state.summary.sockets.find((s) => s._id === 'type2_combo') || {}).points;
    const values = { ...state.summary, ccs_points: ccs };
    dl.innerHTML = t('facts')
      .filter(([k]) => values[k] != null)
      .map(([k, label]) => `<div><dt>${esc(label)}</dt><dd>${fmt(values[k])}</dd></div>`)
      .join('');
  }

  /* Enquiry */
  function fieldError(input, msg) {
    const err = $(`#${input.id}-err`);
    input.setAttribute('aria-invalid', String(Boolean(msg)));
    if (msg) input.setAttribute('aria-describedby', err.id);
    else input.removeAttribute('aria-describedby');
    err.textContent = msg || '';
    err.hidden = !msg;
  }

  function validateEnquiry() {
    const name = $('#e-name');
    const email = $('#e-email');
    let first = null;
    if (name.value.trim().length < 2) { fieldError(name, t('errName')); first = first || name; } else fieldError(name, '');
    const ev = email.value.trim();
    if (!ev) { fieldError(email, t('errEmailEmpty')); first = first || email; } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(ev)) { fieldError(email, t('errEmail')); first = first || email; } else fieldError(email, '');
    return first;
  }

  async function sendEnquiry(e) {
    e.preventDefault();
    const form = e.currentTarget;
    const status = $('#e-status');
    status.classList.remove('is-error');
    const bad = validateEnquiry();
    if (bad) { bad.focus(); return; }
    const data = new FormData(form);
    const body = {
      name: data.get('name').trim(),
      company: (data.get('company') || '').trim() || null,
      email: data.get('email').trim(),
      phone: (data.get('phone') || '').trim() || null,
      fleet_size: data.get('fleet_size') || null,
      message: (data.get('message') || '').trim() || null,
      locale: state.lang,
    };
    const btn = $('#e-submit');
    btn.disabled = true;
    btn.textContent = t('sending');
    try {
      await api('/enquiries', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const done = document.createElement('div');
      done.className = 'sent';
      done.setAttribute('role', 'status');
      done.tabIndex = -1;
      done.innerHTML = `<h3>${esc(t('sentTitle'))}</h3><p>${esc(t('sentText')(body.email))}</p>`;
      form.replaceWith(done);
      done.focus();
    } catch (err) {
      if (err.status === 422 && err.body && Array.isArray(err.body.detail)) {
        err.body.detail.forEach((d) => {
          const field = d.loc && d.loc[d.loc.length - 1];
          if (field === 'email') fieldError($('#e-email'), t('errEmail'));
          if (field === 'name') fieldError($('#e-name'), t('errName'));
        });
      } else {
        status.textContent = t('sendErr');
        status.classList.add('is-error');
      }
      btn.disabled = false;
      btn.textContent = state.lang === 'en' ? COPY_EN.eSend : COPY_EL.text.eSend;
    }
  }

  /* Wiring */
  function bind() {
    $$('.lang button').forEach((b) => b.addEventListener('click', () => setLang(b.dataset.lang)));
    $('#planner').addEventListener('submit', (e) => { e.preventDefault(); runPlan({ scroll: true }); });
    ['#f-from', '#f-to'].forEach((id) => $(id).addEventListener('input', () => {
      const q = readPlanner();
      showPlannerError(q.error || '');
    }));

    $('#options').addEventListener('mouseover', (e) => {
      const row = e.target.closest('.opt-row');
      if (row) highlight(Number(row.dataset.i), true);
    });
    $('#options').addEventListener('mouseout', (e) => {
      const row = e.target.closest('.opt-row');
      if (row && !row.contains(e.relatedTarget)) highlight(Number(row.dataset.i), false);
    });
    $('#options').addEventListener('focusin', (e) => {
      const row = e.target.closest('.opt-row');
      if (row) highlight(Number(row.dataset.i), true);
    });
    $('#options').addEventListener('focusout', (e) => {
      const row = e.target.closest('.opt-row');
      if (row) highlight(Number(row.dataset.i), false);
    });

    $('#slip-status').addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      runPlan({ radius: btn.dataset.action === 'widen' ? WIDE_RADIUS : state.planRadius });
    });

    $('#board-rows').addEventListener('click', (e) => {
      const btn = e.target.closest('.board__go');
      if (!btn) return;
      $('#f-point').value = btn.dataset.point;
      runPlan({ scroll: true });
    });

    $('#models').addEventListener('click', (e) => {
      const btn = e.target.closest('.model__name');
      if (!btn) return;
      $('#f-car').value = btn.dataset.car;
      runPlan({ scroll: true });
    });

    $('#models-more').addEventListener('click', () => {
      state.modelsOpen = !state.modelsOpen;
      renderModels();
    });

    $('#enquiry').addEventListener('submit', sendEnquiry);
    ['#e-name', '#e-email'].forEach((id) => $(id).addEventListener('blur', (e) => {
      if (e.target.getAttribute('aria-invalid') === 'true') validateEnquiry();
    }));
  }

  function loadFailed(where) {
    const msg = esc(t('loadFail'));
    if (where.includes('points')) $('#board-rows').innerHTML = `<div class="board__loading" role="row"><span role="cell">${msg}</span></div>`;
    if (where.includes('fleet')) $('#models').innerHTML = `<li class="models__loading">${msg}</li>`;
    if (where.includes('networks')) $('#nets').innerHTML = `<tr><td colspan="4">${msg}</td></tr>`;
    if (where.includes('plan')) {
      state.planError = new Error('load');
      renderSlip();
    }
  }

  async function init() {
    captureGreek();
    let saved = null;
    try { saved = localStorage.getItem('ilektron-lang'); } catch (_) { /* storage blocked */ }
    if (saved === 'en' || saved === 'el') state.lang = saved;
    applyCopy();
    bind();

    const failed = [];
    const [points, fleet, summary, networks, meta] = await Promise.allSettled([
      api('/handover/points'),
      Promise.allSettled(FLEET.map((id) => api(`/vehicles/${id}`))),
      api('/stations/summary'),
      api('/networks?limit=40'),
      api('/meta'),
    ]);

    if (points.status === 'fulfilled') state.points = points.value; else failed.push('points', 'plan');
    if (fleet.status === 'fulfilled') {
      state.fleet = fleet.value.filter((r) => r.status === 'fulfilled').map((r) => r.value);
    }
    if (!state.fleet.length) failed.push('fleet', 'plan');
    if (summary.status === 'fulfilled') state.summary = summary.value;
    if (networks.status === 'fulfilled') state.networks = networks.value; else failed.push('networks');
    if (meta.status === 'fulfilled') state.meta = meta.value;

    renderPointSelect();
    renderCarSelect();
    renderSticker();
    renderBoard(true);
    renderFleetCompare();
    renderModels();
    renderNetworks();
    renderStrongest();
    renderFacts();
    renderStamp();
    if (failed.length) loadFailed(failed);

    if (state.points.length && state.fleet.length) runPlan();
  }

  init();
})();
