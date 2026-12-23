// The fixture answers for /api/v1, shared by shot-home.cjs and audit.cjs: the values the approved reference
// shows (design/reference-*.png), for layout comparison only. They are not live data.

/** A fixture model in the API's shape (VehicleOut); the curve as [soc, kW] pairs. */
const vehicle = (id, brand, model, variant, usable, consumption, maxKw, curve, estimate) => ({
  id, brand, model, variant, release_year: null, usable_kwh: usable, consumption_kwh_100km: consumption,
  obc_kw: null, ac_phases: null, ac_ports: [], dc_max_kw: maxKw, dc_ports: [],
  dc_curve: curve.map(([soc, kw]) => ({ soc, kw })), dc_curve_is_default: estimate,
  source: 'open-ev-data', source_url: 'https://example.org/fixture',
});

/** A fixture network (NetworkOut) and a fixture charger (PowerfulStationOut) in the API's shape. */
const network = (slug, display_name, station_count) => ({ slug, display_name, station_count });
const powerful = (id, name, brand, max_dc_kw, city) => ({ id, name, brand, max_dc_kw: String(max_dc_kw), address: { city } });

// The reference table's twelve networks and the 21 on its last line (design/reference-desktop-full.png).
// Its DC and strongest-charger columns left the table with Φ3's NetworkOut, so only the counts remain.
const NETWORKS = [
  network('nrg', 'nrg incharge', 1082), network('deiblue', 'ΔΕΗ blue', 1073),
  network('chargespot', 'Chargespot', 511), network('joltie', 'Joltie', 436),
  network('eko', 'EKO Charge&Go', 329), network('blink', 'Blink', 312),
  network('evloader', 'EV Loader', 236), network('lidl', 'Lidl', 93),
  network('electrip', 'electrip', 90), network('evziiin', 'EVziiin', 66),
  network('fortizo', 'Fortizo', 63), network('chargeplus', 'ChargePlus', 35),
  ...[
    ['PlugQ', 26], ['AthensCharge', 20], ['eVplus', 19], ['Open Mobility', 13], ['EcoCharge Greece', 11],
    ['TotalEnergies', 10], ['AcroVolt', 9], ['Tesla Supercharger', 8], ['HPΩN Pulse', 4], ['Zap Taxi Club', 4],
    ['Procredit Bank', 3], ['CEV', 2], ['EVPoint', 2], ['Fysiko Aerio', 1], ['ChargePoint', 1], ['ΔΕΗ blue', 1],
    ['Incharge', 1], ['ΟΑΣΘ', 1], ['Spark EV', 1], ['WATT AND VOLT', 1], ['SOLAR EV CHARGING STATION', 1],
  ].map(([name, stations], i) => network(`fx-other-${i + 1}`, name, stations)),
];

/** A sync run (SyncRunOut) that finished at `finished_at`. */
const run = (feed, finished_at) => ({ feed, started_at: finished_at, finished_at, outcome: 'ok' });

const FIXTURE = {
  // The reference board's points and counts (design/reference-desktop-full.png), read off the image.
  '/handover/points': [
    { id: 'ath-airport', name: 'Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»', name_en: 'Athens International Airport', stations: 116, dc_stations: 28, dc_50kw_plus: 17 },
    { id: 'piraeus-port', name: 'Λιμάνι Πειραιά', name_en: 'Port of Piraeus', stations: 333, dc_stations: 97, dc_50kw_plus: 54 },
    { id: 'rafina-port', name: 'Λιμάνι Ραφήνας', name_en: 'Port of Rafina', stations: 52, dc_stations: 11, dc_50kw_plus: 5 },
    { id: 'larissis', name: 'Σταθμός Λαρίσης', name_en: 'Larissa Station', stations: 607, dc_stations: 169, dc_50kw_plus: 98 },
    { id: 'syntagma', name: 'Σύνταγμα', name_en: 'Syntagma', stations: 590, dc_stations: 164, dc_50kw_plus: 101 },
    { id: 'glyfada', name: 'Γλυφάδα', name_en: 'Glyfada', stations: 231, dc_stations: 58, dc_50kw_plus: 42 },
    { id: 'skg-airport', name: 'Αεροδρόμιο Θεσσαλονίκης «Μακεδονία»', name_en: 'Thessaloniki Airport', stations: 124, dc_stations: 41, dc_50kw_plus: 30 },
    { id: 'her-airport', name: 'Αεροδρόμιο Ηρακλείου', name_en: 'Heraklion Airport', stations: 81, dc_stations: 23, dc_50kw_plus: 17 },
    { id: 'cha-airport', name: 'Αεροδρόμιο Χανίων', name_en: 'Chania Airport', stations: 20, dc_stations: 5, dc_50kw_plus: 4 },
    { id: 'rho-airport', name: 'Αεροδρόμιο Ρόδου', name_en: 'Rhodes Airport', stations: 15, dc_stations: 4, dc_50kw_plus: 3 },
  ],
  // The reference fleet list's twelve rows and the Dacia its comparison names. Battery, DC power and
  // range are read off the image; the curves follow its sparklines and are set so that the app's
  // charging maths gives its minutes and order. The button counts these 13, where the reference's reads
  // (23); the live API has all 23 (docs/evidence/f4-t1/live-1440-fleet.png).
  '/vehicles': {
    items: [
      vehicle('fx-smart-1', 'smart', '#1', 'Pure', 47, 18.8, 130, [[0, 124], [75, 130], [100, 10]], true),
      vehicle('fx-volkswagen-id-3', 'Volkswagen', 'ID.3', 'Pure', 52, 16.34, 145, [[0, 145], [50, 145], [100, 38]], false),
      vehicle('fx-mg-mg4-ev', 'MG', 'MG4 EV', 'Long Range', 61.7, 16.9, 135, [[0, 128], [75, 135], [100, 10]], true),
      vehicle('fx-volvo-ex30', 'Volvo', 'EX30', 'Single Motor ER', 64, 17.53, 153, [[0, 124], [75, 130], [100, 10]], true),
      vehicle('fx-kia-ev6', 'Kia', 'EV6', 'Long Range 2WD', 77.4, 18.5, 250, [[0, 238], [75, 250], [100, 10]], true),
      vehicle('f971d26b-2207-45d1-869b-6721d0b38a9b', 'Tesla', 'Model Y', 'Long Range AWD Launch Series', 75, 16.73, 250, [[0, 250], [50, 250], [80, 98], [100, 22]], false),
      vehicle('fx-tesla-model-3', 'Tesla', 'Model 3', 'Long Range RWD', 75, 13.8, 250, [[0, 250], [50, 250], [80, 98], [100, 22]], false),
      vehicle('fx-hyundai-ioniq-5', 'Hyundai', 'IONIQ 5', 'Long Range 2WD', 74, 18.5, 233, [[0, 206], [47, 228], [48, 174], [60, 174], [70, 165], [72, 109], [84, 109], [100, 5]], false),
      vehicle('fx-citroen-e-c4', 'Citroën', 'e-C4', null, 46.3, 15.97, 100, [[0, 100], [50, 100], [100, 27]], false),
      vehicle('fx-bmw-i4', 'BMW', 'i4', 'eDrive40', 80.7, 17.17, 207, [[0, 197], [75, 207], [100, 10]], true),
      vehicle('fx-peugeot-e-208', 'Peugeot', 'e-208', '51 kWh', 48.1, 15.52, 100, [[0, 100], [50, 100], [100, 30]], false),
      vehicle('fx-renault-megane-e-tech', 'Renault', 'Megane E-Tech', 'EV60 130hp', 60, 15.79, 129, [[0, 129], [50, 129], [100, 20]], false),
      vehicle('005874fa-8049-4ee7-925c-d46134d024d4', 'Dacia', 'Spring Electric 45', null, 25, 14.56, 34, [[0, 34], [30, 34], [50, 31], [80, 25], [100, 12]], false),
    ],
    missing: [],
  },
  // The reference's summary: the total, the drivers' three figures and the strongest chargers.
  // SummaryOut: the page prints neither the EVSE counts nor the brands, so the first stay empty and the
  // brands repeat the networks below.
  '/stations/summary': {
    total_stations: 4591, total_evses: 0, evses_by_effective_status: {},
    stations_by_brand: Object.fromEntries(NETWORKS.map((n) => [n.display_name, n.station_count])),
    dc_150kw_plus: 195, dc_50kw_plus: 883,
    sockets: [{ socket: 'T2_COMBO', count: 2260 }],
    most_powerful: [
      powerful('fx-s1', 'nrg - Detox mobile Engaia Πλατύκαμπος', 'nrg incharge', 500, 'Λάρισα'),
      powerful('fx-s2', 'nrg - AVIN Άγιος Κωνσταντίνος', 'nrg incharge', 500, 'Άγιος Κωνσταντίνος'),
      powerful('fx-s3', 'Chargespot - Alesco EKO Λιτόχωρο DC', 'Chargespot', 480, 'Λιτόχωρο'),
      powerful('fx-s4', 'nrg - Optima bank Marousi', 'nrg incharge', 480, 'Μαρούσι'),
      powerful('fx-s5', 'Chargespot - Alesco EKO Κομοτηνή DC', 'Chargespot', 480, 'Κομοτηνή'),
    ],
  },
  '/networks': { items: NETWORKS },
  // MetaOut. The reference prints no update time, so the runs' time is made up for the fixture; the
  // sources are the live API's.
  '/meta': {
    api_version: 'v1',
    sync_status: { latest: [run('dynamic', '2026-12-16T12:32:00Z'), run('static', '2026-12-16T12:02:00Z')] },
    sources: {
      items: [
        { name: 'ΜΥΦΑΗ -- Μητρώο Υποδομών Φόρτισης Ηλεκτρικών Αυτοκινήτων', license: 'CC BY 4.0', url: 'https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/', attribution: 'Δεδομένα: ΜΥΦΑΗ, CC BY 4.0' },
        { name: 'OpenStreetMap', license: 'ODbL', url: 'https://www.openstreetmap.org/copyright', attribution: '© OpenStreetMap contributors, ODbL' },
        { name: 'Open EV Data', license: 'MIT (with attribution requirement)', url: 'https://github.com/KilowattApp/open-ev-data', attribution: 'Open EV Data (https://github.com/KilowattApp/open-ev-data)' },
      ],
    },
  },
  // EnquiryTokenOut, so the contact form mounts as it does live; the form is never sent in fixture mode.
  '/enquiries/token': {
    token: 'fixture',
    not_before: new Date(Date.now() + 3_000).toISOString(),
    expires_at: new Date(Date.now() + 2 * 3_600_000).toISOString(),
  },
  // The reference slip; station coordinates are read off the reference map, not surveyed.
  '/handover/plan': {
    origin: { id: 'ath-airport', lat: 37.9364, lon: 23.9445 },
    soc_from: 20, soc_to: 80, energy_kwh: 45, range_added_km: 269, stations_considered: 213,
    options: [
      { station: { name: 'DEI blue - ΔΑΑ Στάθμευση μικρής διάρκειας Β', brand: 'DEI Blue', location: { coordinates: [23.945, 37.9378] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 168, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
      { station: { name: 'DEI blue - ΔΑΑ Στάθμευση μικρής διάρκειας 1', brand: 'DEI Blue', location: { coordinates: [23.944, 37.9352] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 140, current: 'DC', socket: 'T2_COMBO', station_kw: 160, minutes: 18 },
      { station: { name: 'nrg - Shell 118 Αεροδρόμιο', brand: 'nrg incharge', location: { coordinates: [23.9298, 37.9278] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 1600, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
      { station: { name: 'nrg - AVIN Μαρκόπουλο', brand: 'nrg incharge', location: { coordinates: [23.94, 37.8933] }, opening_hours: '24/7', address: { city: 'Μαρκόπουλο' }, access: null },
        distance_m: 5420, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
      { station: { name: 'nrg - My market Σπάτα', brand: 'nrg incharge', location: { coordinates: [23.9063, 37.966] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 4800, current: 'DC', socket: 'T2_COMBO', station_kw: 150, minutes: 19 },
      { station: { name: 'nrg - Shell 483', brand: 'nrg incharge', location: { coordinates: [23.8791, 37.8886] }, opening_hours: '24/7', address: { city: 'Κορωπί' }, access: null },
        distance_m: 8400, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
    ],
  },
};

module.exports = { FIXTURE };
