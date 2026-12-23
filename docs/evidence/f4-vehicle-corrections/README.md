# Vehicle corrections: evidence

The research and its status are in `docs/research/vehicle-corrections.md`.

- `curve_from_chart.py` → `audi-curves.json`: kW per 5 % SoC, read off the two charging
  charts Audi publishes. The e-tron 55 chart starts at 5 %. It reads 150.6 kW at its top,
  under half a pixel over Audi's 150, and is held at 150. The SQ8 chart tops out at
  168.2 kW, while Audi quotes "up to 170".
- `audi_times.py` → `audi-times.txt`: the charge time of six Audi families with the 1C
  row, its twin, a flat line at the official kW, the official chart and the fitted curve,
  next to the time Audi gives. It reads the catalogue file pinned in ADR 0022.

The images are Audi's and stay out of the repo. Seen on 24/12/2026:

| Chart | URL | SHA-256 |
|---|---|---|
| e-tron 55 quattro, 08/19 | `https://press.audi.co.uk/assets/images/thumbnail/8354-AudiUK00026206ChargingcapacityvsCharging.jpg` | `5437245e55fae897434ee4e760c33d2c56092b0a4d63d4e2b3ed43fa8f1091c0` |
| SQ8 e-tron | `https://emea-dam.audi.com/adobe/assets/urn:aaid:aem:3f826a47-3bf3-459e-9a65-5218d5abc3a2/as/1920x1152-desktop-ladeperformance-sq8sb-etron-22023B06.jpg` | `0ebecebbe14d69b1c3f6738482125f82fe8734239569dfb6b82ccf7b1fc6553d` |

The second is served as AVIF; the script reads a PNG made with
`convert sq8-curve.jpg -strip sq8-curve.png`.

- `import-counts.txt`: the development database before and after each `make vehicles`.
