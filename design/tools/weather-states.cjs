// The forecast states of the M19 badge, for shot-slip-weather.cjs and audit-slip-weather.cjs: the plan
// design/mockup-weather draws (plan-1, the real answer of 2026-12-24 17:53 UTC from Athens Airport for the
// Model Y, docs/evidence/phi4b-weather/plan-1.json) with the mockup's weather for each state
// (design/mockup-weather/weather.js, WEATHER):
//   mild         plan-1's own forecast: 11.0 °C from MET Norway at station 1 for 18:00 UTC
//   cold         the real MET forecast for station 1's cell on 29/12 06:00 UTC, 1.9 °C, from the same answer
//                (docs/evidence/phi4b-weather-t2/met-steps-37.93-23.93.json). The API forecasts the
//                arrival, so no plan made now carries it: it is a rendered state.
//   hot          TEST VALUE 41.0 °C, the hot case of the unit tests; no forecast in December is that hot
//   unavailable  MET did not answer
// As the API answers since Φ4β-T3, the limits read approved and the heat also carries its "slower" advice.
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '../..');
const PLAN_1 = JSON.parse(fs.readFileSync(path.join(root, 'docs/evidence/phi4b-weather/plan-1.json'), 'utf8'));
const js = fs.readFileSync(path.join(root, 'design/mockup-weather/weather.js'), 'utf8');
// Only the data literals: SOURCE and WEATHER, which follows it.
const literals = js.slice(js.indexOf('const SOURCE'), js.indexOf('\n};', js.indexOf('const WEATHER')) + 3);
const MOCKUP = new Function(`${literals}\nreturn WEATHER;`)();

/** JSON with sorted keys, to compare two answers whatever their key order. */
const canonical = (v) => JSON.stringify(v, (_, x) => (x && typeof x === 'object' && !Array.isArray(x)
  ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => a.localeCompare(b))) : x));
if (canonical(MOCKUP.mild) !== canonical(PLAN_1.weather)) throw new Error('the mockup\'s mild state is no longer plan-1\'s forecast');

const STATES = ['mild', 'cold', 'hot', 'unavailable'];

function weatherOf(state) {
  const weather = { ...MOCKUP[state], limits_status: 'approved' };
  if (state === 'hot') weather.advice = [...weather.advice, 'weather.advice.hot.slower'];
  return weather;
}

/** plan-1 with the weather of one state. */
const planFor = (state) => ({ ...PLAN_1, weather: weatherOf(state) });

module.exports = { STATES, planFor };
