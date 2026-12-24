// Renders the M19 weather mockup: the slip of plan-1 and the top of the point page, in one of four
// weather states. The `weather` objects have the shape the API returns (ADR 0029); render() is the
// display logic T3 is meant to port: whole degrees, the time in Europe/Athens, the date only when it
// is not today, advice in the order the slip reads it, the source next to the value.

const state = document.documentElement.dataset.state;
const lang = document.documentElement.lang;
const TZ = 'Europe/Athens';
// When the real plan-1 was asked (docs/evidence/phi4b-weather/plan-1.json): "today" for the dates.
const NOW = '2026-12-24T17:53:39Z';
const SOURCE = { name: 'MET Norway', attribution: 'Data from MET Norway', license_url: 'https://api.met.no/doc/License' };

const WEATHER = {
  // plan-1.json as the API returned it on 2026-12-24.
  mild: { status: 'ok', temp_c: 11.0, at: '2026-12-24T18:00:00Z', forecast_updated_at: '2026-12-24T17:14:59Z', band: 'mild', advice: [], limits_status: 'pending', source: SOURCE },
  // The same station's cell in the same MET answer, the step of 29/12 06:00 UTC
  // (docs/evidence/phi4b-weather-t2/met-steps-37.93-23.93.json). Advice as advice.py gives it for cold.
  cold: { status: 'ok', temp_c: 1.9, at: '2026-12-29T06:00:00Z', forecast_updated_at: '2026-12-24T17:14:59Z', band: 'cold',
    advice: ['weather.advice.cold.precondition', 'weather.advice.cold.cabin', 'weather.advice.cold.slower'], limits_status: 'pending', source: SOURCE },
  // TEST VALUE, not a forecast: 41.0 is the hot case of tests/domain/test_weather_advice.py.
  hot: { status: 'ok', temp_c: 41.0, at: '2026-12-24T18:00:00Z', forecast_updated_at: '2026-12-24T17:14:59Z', band: 'hot',
    advice: ['weather.advice.hot.cabin'], limits_status: 'pending', source: SOURCE },
  unavailable: { status: 'unavailable', temp_c: null, at: null, forecast_updated_at: null, band: null, advice: [], limits_status: 'pending', source: SOURCE },
};

const MOCK_DATA = {
  mild: 'Αληθινά δεδομένα: το plan από το ath-airport της 24/12, 17:53 UTC (docs/evidence/phi4b-weather/plan-1.json), με την πρόγνωση MET που επέστρεψε για τον σταθμό 1.',
  cold: 'Το ίδιο plan. Η θερμοκρασία είναι η πραγματική πρόγνωση MET για το κελί του σταθμού 1 (37.93, 23.93) για τις 29/12 06:00 UTC, 1,9 °C, έκδοση 24/12 17:14 UTC, από την ίδια απάντηση. Στην εφαρμογή η πρόγνωση αφορά πάντα την ώρα άφιξης.',
  hot: 'ΤΙΜΗ ΔΟΚΙΜΗΣ: 41 °C από τα unit tests. Τον Δεκέμβριο δεν υπάρχει πρόγνωση ≥ 35 °C στην Ελλάδα. Η ώρα και η έκδοση είναι του ήπιου.',
  unavailable: 'Το ίδιο plan, με weather.status = "unavailable" (το MET δεν απάντησε, ή 429/403, ή δεν υπάρχει βήμα σε 3 ώρες).',
};

const T = {
  el: {
    home: 'ilektron, αρχική', navLabel: 'Κύρια', langLabel: 'Γλώσσα', crumbsLabel: 'Διαδρομή',
    navPlan: 'Πλάνο φόρτισης', navPoints: 'Σημεία παράδοσης', navFleet: 'Μοντέλα στόλου', navNetworks: 'Δίκτυα', navDrivers: 'Για οδηγούς',
    slipTitle: 'Φύλλο φόρτισης', car: 'Όχημα', point: 'Παράδοση', charge: 'Φόρτιση', energy: 'Ενέργεια',
    range: 'Αυτονομία που προστίθεται', rangeAdd: '+269 χλμ.', pointName: 'Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»',
    note: 'Ελέγξαμε 203 σταθμούς σε ακτίνα 15 χλμ. Η σειρά βγαίνει από το κόστος της φόρτισης και τον χρόνο ως το τέλος της, με κάθε ώρα να μετράει 20 €. Όσοι δεν φαίνονται ελεύθεροι τώρα ή δεν δηλώνουν τιμή έρχονται μετά.',
    ready: 'Οι πιο συμφέρουσες στάσεις κοντά στο σημείο', fromPoint: 'από το σημείο', directions: 'Οδηγίες',
    pick: 'Προτείνουμε', open247: 'Ανοιχτό 24/7', min: 'λεπτά', km: 'χλμ.', mapAlt: 'Χάρτης με τους έξι σταθμούς γύρω από το αεροδρόμιο',
    counts: '111 φορτιστές σε ακτίνα 10 χλμ., 30 με DC, 18 DC από 50 kW.', planHere: 'Πλάνο φόρτισης από εδώ',
    // M19 copy, for approval.
    'weather.label.slip': 'Πρόγνωση στον σταθμό 1',
    'weather.label.point': 'Πρόγνωση στο σημείο',
    'weather.today': 'στις {{time}}',
    'weather.issued': 'Έκδοση πρόγνωσης: {{time}}',
    'weather.source': 'Δεδομένα καιρού: ',
    'weather.band.cold': 'Κρύο', 'weather.band.hot': 'Ζέστη',
    'weather.advice.cold.slower': 'Με χαμηλή θερμοκρασία η φόρτιση μπορεί να αργήσει.',
    'weather.slipTimes': 'Οι χρόνοι φόρτισης στο φύλλο δεν λαμβάνουν υπόψη το κρύο.',
    'weather.advice.cold.precondition': 'Βάλτε τον σταθμό στην πλοήγηση του αυτοκινήτου, ώστε να ζεσταθεί η μπαταρία πριν φτάσετε, αν το μοντέλο το υποστηρίζει.',
    'weather.advice.cold.cabin': 'Προθερμάνετε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση.',
    'weather.advice.hot.cabin': 'Δροσίστε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση.',
    'weather.unavailable.title': 'Πρόγνωση καιρού μη διαθέσιμη',
    'weather.unavailable.text': 'Οι χρόνοι και το κόστος του πλάνου δεν εξαρτώνται από αυτήν.',
  },
  en: {
    home: 'ilektron, home', navLabel: 'Main', langLabel: 'Language', crumbsLabel: 'Breadcrumb',
    navPlan: 'Charging plan', navPoints: 'Handover points', navFleet: 'Fleet models', navNetworks: 'Networks', navDrivers: 'For drivers',
    slipTitle: 'Charging slip', car: 'Vehicle', point: 'Handover', charge: 'Charge', energy: 'Energy',
    range: 'Range added', rangeAdd: '+269 km', pointName: 'Athens International Airport',
    note: 'We checked 203 stations within 15 km. They are ranked by what the charge costs and the time until it is done, with each hour counted as €20. Stations that don’t show as free right now or don’t publish a price come after.',
    ready: 'The best-value stops near the point', fromPoint: 'from the point', directions: 'Directions',
    pick: 'Our pick', open247: 'Open 24/7', min: 'min', km: 'km', mapAlt: 'Map of the six stations around the airport',
    counts: '111 chargers within 10 km, 30 with DC, 18 DC from 50 kW.', planHere: 'Charging plan from here',
    'weather.label.slip': 'Forecast at station 1',
    'weather.label.point': 'Forecast at the point',
    'weather.today': 'at {{time}}',
    'weather.issued': 'Forecast issued {{time}}',
    'weather.source': 'Weather data: ',
    'weather.band.cold': 'Cold', 'weather.band.hot': 'Hot',
    'weather.advice.cold.slower': 'In the cold, charging may take longer.',
    'weather.slipTimes': 'The charging times on this slip don’t account for the cold.',
    'weather.advice.cold.precondition': 'Set the station as the destination in the car’s navigation so the battery warms up before you arrive, if the model supports it.',
    'weather.advice.cold.cabin': 'Warm up the cabin while the car is still plugged in, before the handover.',
    'weather.advice.hot.cabin': 'Cool the cabin while the car is still plugged in, before the handover.',
    'weather.unavailable.title': 'Weather forecast unavailable',
    'weather.unavailable.text': 'The plan’s times and costs don’t depend on it.',
  },
};
const t = (key, vars = {}) => (T[lang][key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, k) => vars[k]);

// plan-1's six options, in its order.
const OPTIONS = [
  { name: 'AIA HUB', brand: 'ZAP Taxi Club', city: 'Athina', km: 3.242, kw: 300, min: 16 },
  { name: 'My market - Σπάτα', logo: 'nrg.svg', brand: 'nrg incharge', city: 'ΣΠΑΤΑ', km: 8.074, kw: 150, min: 21 },
  { name: 'Shell 483', logo: 'nrg.svg', brand: 'nrg incharge', city: 'ΚΟΡΩΠΙ', km: 10.643, kw: 180, min: 19 },
  { name: 'AIA Shopping Area Factory outlet', logo: 'deiblue.svg', light: true, brand: 'ΔΕΗ blue', city: 'Spata', km: 4.088, kw: 480, min: 16 },
  { name: 'AVIN 4100', logo: 'nrg.svg', brand: 'nrg incharge', city: 'ΠΟΡΤΟ ΡΑΦΤΗ', km: 12.591, kw: 180, min: 19 },
  { name: 'AIA Short Term 1 Parking B', logo: 'deiblue.svg', light: true, brand: 'ΔΕΗ blue', city: 'Spata', km: 2.151, kw: 180, min: 19 },
];

const locale = lang === 'el' ? 'el-GR' : 'en-GB';
const num = (n, digits = 0) => new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
const dayKey = (iso) => new Intl.DateTimeFormat('en-CA', { timeZone: TZ, dateStyle: 'short' }).format(new Date(iso));
const clock = (iso) => new Intl.DateTimeFormat(locale, { timeZone: TZ, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(iso));
function day(iso) {
  const d = new Date(iso);
  const weekday = new Intl.DateTimeFormat(locale, { timeZone: TZ, weekday: 'short' }).format(d);
  const date = lang === 'el'
    ? new Intl.DateTimeFormat(locale, { timeZone: TZ, day: 'numeric', month: 'numeric' }).format(d)
    : new Intl.DateTimeFormat(locale, { timeZone: TZ, day: 'numeric', month: 'short' }).format(d);
  return `${weekday} ${date}`;
}
// «στις 20:00» today, «Τρί 29/12, 08:00» on another day.
const when = (iso) => (dayKey(iso) === dayKey(NOW) ? t('weather.today', { time: clock(iso) }) : `${day(iso)}, ${clock(iso)}`);
const issued = (iso) => t('weather.issued', { time: dayKey(iso) === dayKey(NOW) ? clock(iso) : `${day(iso)}, ${clock(iso)}` });
// Whole degrees, a real minus sign, never «−0».
// Whole degrees, half away from zero (−2.5 → −3), never "−0"; a real minus and a narrow no-break space.
function degrees(c) {
  const n = Math.sign(c) * Math.round(Math.abs(c)) || 0;
  return `${n < 0 ? '\u2212' : ''}${Math.abs(n)}\u202f°C`;
}

const ICONS = {
  cold: '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7"/><path d="M9 3.5l3 2.5 3-2.5M9 20.5l3-2.5 3 2.5M3.6 10.6l3.6-1.3-.6-3.8M17.4 18.5l-.6-3.8 3.6-1.3M3.6 13.4l3.6 1.3-.6 3.8M17.4 5.5l-.6 3.8 3.6 1.3"/></svg>',
  hot: '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/></svg>',
};

/** One forecast block. where: 'slip' | 'point'. The point page has no station yet, so no navigation advice. */
function render(el, w, where) {
  const id = `${el.id}-label`;
  const label = `<h3 class="wx__label" id="${id}">${t(`weather.label.${where}`)}</h3>`;
  const source = `<p class="wx__src">${issued(w.forecast_updated_at)}<br>${t('weather.source')}<a href="${w.source.license_url}">${w.source.name}</a></p>`;

  if (w.status !== 'ok') {
    el.className = `wx wx--none${where === 'point' ? ' wx--page' : ''}`;
    // The second line speaks of the plan's numbers, so it belongs on the slip only.
    const text = where === 'slip' ? `<p>${t('weather.unavailable.text')}</p>` : '';
    el.innerHTML = `${label}<div class="wx__blank"><p class="wx__blank-title">${t('weather.unavailable.title')}</p>${text}</div>`;
    return;
  }
  const read = `<p class="wx__read"><b class="wx__temp">${degrees(w.temp_c)}</b><span class="wx__when">${when(w.at)}</span></p>`;
  if (w.band === 'mild') {
    el.className = `wx${where === 'point' ? ' wx--page' : ''}`;
    el.innerHTML = label + read + source;
    return;
  }
  // Cold or hot: a black panel. The consequence first, then what to do.
  const advice = w.advice.filter((k) => !(where === 'point' && k.endsWith('.precondition')));
  const slower = advice.includes('weather.advice.cold.slower')
    ? `<p class="wx__slower">${t('weather.advice.cold.slower')}${where === 'slip' ? ` ${t('weather.slipTimes')}` : ''}</p>` : '';
  const actions = advice.filter((k) => !k.endsWith('.slower')).map((k) => `<li>${t(k)}</li>`).join('');
  el.className = `wx wx--alert${where === 'point' ? ' wx--page' : ''}`;
  el.innerHTML = `<div class="wx__panel">
      <div class="wx__top"><span class="wx__icon" role="img" aria-label="${t(`weather.band.${w.band}`)}">${ICONS[w.band]}</span>${label}</div>
      ${read}${slower}
      ${actions ? `<ul class="wx__advice">${actions}</ul>` : ''}
    </div>${source}`;
}

function rows() {
  return OPTIONS.map((o, i) => {
    const net = o.logo
      ? `<img src="../mockup-approved/logos/networks/${o.logo}" alt="${o.brand}"${o.light ? ' class="is-light"' : ''}>`
      : `<span class="net-name">${o.brand}</span>`;
    return `<li class="opt-row">
      <span class="opt-row__rank" aria-hidden="true">${i + 1}</span>
      <span class="opt-row__net">${net}</span>
      <div class="opt-row__info">
        <p class="opt-row__name">${o.name}</p>
        <p class="opt-row__meta">${o.city}, ${num(o.km, 1)} ${t('km')} ${t('fromPoint')}. <a href="#">${t('directions')}</a></p>
        <p class="tags">${i === 0 ? `<span class="tag tag--pick">${t('pick')}</span>` : ''}<span class="tag tag--dc">CCS2 DC ${num(o.kw)} kW</span><span class="tag">${t('open247')}</span></p>
      </div>
      <p class="opt-row__min"><b>${num(o.min)}</b> <span>${t('min')}</span></p>
    </li>`;
  }).join('');
}

document.querySelectorAll('[data-t]').forEach((el) => { el.textContent = t(el.dataset.t); });
document.querySelectorAll('[data-t-aria]').forEach((el) => el.setAttribute('aria-label', t(el.dataset.tAria)));
document.querySelectorAll('[data-t-alt]').forEach((el) => el.setAttribute('alt', t(el.dataset.tAlt)));
document.querySelectorAll('[data-state-link]').forEach((a) => {
  a.href = `?state=${a.dataset.stateLink}&lang=${lang}`;
  if (a.dataset.stateLink === state) a.setAttribute('aria-current', 'page');
});
document.querySelectorAll('[data-lang]').forEach((a) => {
  a.href = `?state=${state}&lang=${a.dataset.lang}`;
  if (a.dataset.lang === lang) a.setAttribute('aria-current', 'true');
});
document.getElementById('mock-data').textContent = MOCK_DATA[state];
document.getElementById('options').innerHTML = rows();
const w = WEATHER[state] || WEATHER.cold;
render(document.getElementById('wx-slip'), w, 'slip');
render(document.getElementById('wx-point'), w, 'point');
document.documentElement.dataset.ready = '1';
