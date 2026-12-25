# Ilektron: πλάνο υλοποίησης

Τετάρτη 16/12/2026 · προς έγκριση από τον Κωνσταντίνο

## Πλαίσιο

Το Ilektron χτίζεται από την αρχή, σε επίπεδο παραγωγής, πάνω στο εγκεκριμένο mockup (`design/mockup-approved/`, `design/reference-*.png`).
- **Χρήστες:** στόλοι ηλεκτρικών (ενοικίαση, leasing, car sharing) και οδηγοί.
- **Λειτουργίες:**
  - ζωντανοί σταθμοί φόρτισης σε όλη την Ελλάδα, με κατάσταση και τιμές·
  - σχεδιασμός παράδοσης οχήματος·
  - AI assistant με RAG σε επίσημες πηγές·
  - MCP server·
  - φωνή (P1).

- **Προθεσμία:** demo στο localhost ως την Κυριακή 20/12 το βράδυ. Συνέντευξη για θέση AI Engineer τη Δευτέρα 21/12 στις 14:00.
- **Κέντρο της παρουσίασης:** ποιότητα RAG, eval, tool use, MCP και έλεγχος κόστους. Τα υπόλοιπα πρέπει να δείχνουν δουλειά παραγωγής.
- **Βάση του πλάνου:** `CLAUDE.md`, `PROMPT-plan.md` και `brief/` (business, features, rag-corpus, legal). Όπου διαφωνούν, ισχύει το `brief/`.
- **Πώς έγινε το Βήμα 1:** με πραγματικά δεδομένα.
  - λήψη των αρχείων του ΜΥΦΑΗ στις 16/12 13:54·
  - ανάγνωση του παλιού repo και του ErgoHub (μόνο ανάγνωση)·
  - έλεγχος του μηχανήματος και των ports·
  - τιμές και όροι υπηρεσιών από τις επίσημες σελίδες τους.

Σημεία όπου το `brief/` αλλάζει το `PROMPT-plan.md`:

| Θέμα | PROMPT-plan | Ισχύει (brief/) |
|---|---|---|
| Chunking νόμων | παράγραφος άρθρου | άρθρο (ή παράγραφος, όταν το άρθρο είναι μεγάλο), με breadcrumb «νόμος › άρθρο › παράγραφος» (rag-corpus §5) |
| Routing | επιλογή self-hosted ή φιλοξενούμενου | OSRM self-hosted με extract Ελλάδας (business §13.1) |
| Polling δυναμικού αρχείου | κάθε 5′ | ~10′, με σεβασμό στο `max-age=300` (features M5) → απόφαση N2 |
| Αριθμός τοποθεσιών στην ιστορία | 4.394 | ζωντανή τιμή (business §15) |
| Κανονιστικό corpus | γενική λίστα | διορθώσεις rag-corpus §3 (βλ. κάτω από τον πίνακα) |

Οι διορθώσεις του rag-corpus §3:
- ο 2015/962 αντικαταστάθηκε από τον 2022/670·
- το ΚΗ3 ισχύει ως 31/12/2027·
- το άρθρο 21 για τα PHEV δεν ψηφίστηκε·
- η ποσόστωση 1/3 στις ενοικιάσεις καταργήθηκε·
- υπάρχει συντελεστής ΦΠΑ 17%·
- η περίοδος χάριτος του άρθρου 50 έληξε στις 2/12/2026.

## Με μια ματιά

- **Repo και stack:** νέο monorepo σε αυτό το repo.
  - Frontend: React 19 + Vite.
  - Backend: FastAPI σε Python 3.12.
  - Βάση: PostgreSQL 16 με PostGIS και pgvector, μαζί με Redis.
  - Υποδομή: Caddy και Docker Compose. Όλα σηκώνονται με `make dev`.
- **Ζωντανά δεδομένα:** ο collector του ΜΥΦΑΗ (M5) τρέχει από την πρώτη μέρα. Κάθε αριθμός στο UI έρχεται ζωντανά από τη βάση: σήμερα 4.358 δημοσιευμένες τοποθεσίες, όχι 4.394.
- **Αριθμοί:** τους βγάζει ντετερμινιστικός κώδικας με golden tests (M1 τιμολόγια OCPI, M2 κατάταξη, M4 εκκαθάριση, M7 ποσόστωση). Το LLM μόνο συντονίζει.
- **RAG:** μόνο σε επίσημα κείμενα, με chunking ανά άρθρο, hybrid retrieval και reranker.
  - Golden set ≥150 ερωτήσεων, με κλειδωμένο test split.
  - Η βελτίωση έναντι του ErgoHub αποδεικνύεται με ablation στο ίδιο golden set.
- **Καιρός (M19, νέο, 24/12/2026):** ο planner δείχνει τη θερμοκρασία στο σημείο και την ώρα της φόρτισης, από το MET Norway, με συμβουλές για κρύο και ζέστη (Φ4β).
- **MCP:** ένας server δίνει τα ίδια tools στον δικό μας assistant και στο Claude Desktop/Code. Ισχύουν όρια κόστους ανά χρήστη και συνολικά.
- **Χρόνος:** η γραμμή demo θέλει ~66 ώρες, ενώ ως την Κυριακή μένουν ~53 ώρες δουλειάς.
  - Το §3 ορίζει σειρά περικοπών.
  - Τα κομμάτια AI δεν κόβονται.
- **Αποφάσεις:** περιμένουν 23 αποφάσεις σου (§4). Σήμερα χρειάζομαι τις 1–4 και 12 και τις N1, N2, N5, N8.

---

## 1. Ευρήματα του Βήματος 1

### 1.1 Δεδομένα ΜΥΦΑΗ (λήψη 16/12/2026 13:54)

| Εύρημα | Τιμή | Συνέπεια στο σχέδιο |
|---|---|---|
| Στατικό αρχείο | 4.397 τοποθεσίες (4.358 με `publish=true`, 39 με `false`) · 10.277 EVSE · 10.556 connectors | Δείχνουμε μόνο `publish=true`. Ο αριθμός στο UI έρχεται πάντα από το `/api/v1/meta`. |
| Snapshot του PROMPT-plan | 4.394 / 10.269 / 44 operators | Η διαφορά δείχνει ότι κανένας αριθμός δεν γράφεται σταθερός στο κείμενο. |
| Δυναμικό αρχείο | 4.399 τοποθεσίες, μαζί με τη `GR-JLT-S485` «TEST locc» και τη `GR-PPC-Scs43238-L` | Φίλτρο δοκιμαστικών τοποθεσιών (`is_test`) από το `config/exclusions.yaml`. |
| HTTP | `cache-control: public,max-age=300`, ETag, Last-Modified, IIS · το 304 δουλεύει | Conditional GET· ένα 304 δεν γράφει τίποτα. |
| Μορφή | OCPI 2.2, `{ "Locations": [...] }`, UTF-8 με BOM | `encoding="utf-8-sig"`, contract tests σε αληθινά fixtures. |
| Χρονοσφραγίδες | Χωρίς ζώνη ώρας. Το μέγιστο `last_updated` είναι 11:46:42 και το `Last-Modified` 11:46:50 GMT. | Είναι UTC (επαληθεύτηκε έμμεσα). Ο parser τις διαβάζει ως UTC και ένα test το κλειδώνει. |
| Τιμολόγια | Βρίσκονται στο **δυναμικό** αρχείο (`_openapiTariffs` ανά connector). | Τα τιμολόγια μπορεί να αλλάξουν σε κάθε συλλογή. Κρατάμε ιστορικό με `content_hash`· το M1 διαβάζει την τρέχουσα έκδοση. |
| Ταυτότητα EVSE | 330 `uid` επαναλαμβάνονται | Κλειδί (location_id, uid). Το `status_events` αλλάζει κλειδί (§2.8). Τα πιθανά διπλότυπα πάνε στο `data_quality_issues` και δεν συγχωνεύονται αυτόματα. |
| Κατάσταση | AVAILABLE 8.303 · CHARGING 795 · INOPERATIVE 614 · UNKNOWN 343 · OUTOFORDER 209 · BLOCKED 16 · RESERVED 1 | — |
| Ηλικία `last_updated` | <15′: 2.776 · 15–60′: 1.810 · 1–24 ώρες: 1.904 · 1–7 μέρες: 1.684 · 7–30 μέρες: 820 · >30 μέρες: 1.287 | Στο OCPI το `last_updated` αλλάζει όταν αλλάζει η κατάσταση· ένας ήσυχος σταθμός φαίνεται «παλιός». Χρειάζεται κανόνας stale ανά operator (απόφαση N1). |
| Connectors | T2 7.895 · T2_COMBO 2.400 · CHADEMO 260 · DOMESTIC_F 1 · 1.230 τοποθεσίες έχουν DC | Φίλτρα socket και ισχύος. |
| 24ωρη λειτουργία | 3.427 ναι, 970 όχι | Φίλτρο «24ωρο». |
| Operators | 37 party_id, 44 ονόματα και κενό. Οι μεγαλύτεροι: DEI Blue 1.063, ERMIS 1.039, Protergia 520, Joltie 426, BLINK 307, EV Loader 241, EKO 227, κενό 95 | Το `config/brands.yaml` αντιστοιχίζει operator/suboperator → brand, με τεκμηρίωση ανά γραμμή. Συγχωνεύει τις παραλλαγές DALAST, Joltie και Protergia/Chargespot. |
| ERMIS | suboperator nrg 895 από 1.039, incharge 48, κενό 96 | Το brand που εμφανίζεται βγαίνει από κανόνες operator/suboperator. |
| Ονόματα φυσικών προσώπων ως operator | υπάρχουν | Δεν εμφανίζονται (απόφαση N6). Το `owner` δεν εμφανίζεται ποτέ. |
| `operator.logo` | σε 1.350 τοποθεσίες | Το κατεβάζουμε, κρατάμε sha256, το σερβίρουμε εμείς και το καταγράφουμε στο `LOGOS.md`. Ποτέ hotlink. |
| Εικόνες τοποθεσιών, πεδίο `state` | εικόνες σε hosts τρίτων· το `state` περιέχει άχρηστες τιμές | Δεν χρησιμοποιούνται. |
| Κάλυψη τιμολογίων | 8.444 από 10.560 connectors· AD_HOC 8.859, DEFAULT 350 (εκτός προτύπου) | Το DEFAULT πάει στο `data_quality_issues`. Όπου λείπει τιμολόγιο: «τιμή μη διαθέσιμη» και σύνδεσμος στον πάροχο. |
| Δίκτυα χωρίς τιμές | BLINK 0/628 · Joltie 4/623 · Electrip 0/232 · Open Mobility 0/94 | Η σελίδα δικτύου λέει καθαρά ότι ο πάροχος δεν δημοσιεύει τιμές στον ΜΥΦΑΗ. |
| DEI Blue | 683 connectors με δύο τιμολόγια που δεν ξεχωρίζουν | Εμφάνιση εύρους (απόφαση N3). |
| ΦΠΑ | 6 · 24 · "6.0" · 4 (σε 102 components ENERGY)· κανένα 17· 265 χωρίς τιμή | Το "6.0" μετράει ως 6. Το κενό δίνει `vat_declared=false` και «ο ΦΠΑ δεν δηλώνεται». |
| 24% σε ENERGY | 90 components, όλα της ZAP Taxi Club | Σημαία στο `data_quality_issues`. |
| **ΦΠΑ 4% (νέο εύρημα)** | Μόνο η DEI Blue δηλώνει 4%, σε 40 τοποθεσίες: Κως 23, Μυτιλήνη 6, Λήμνος 4, Σάμος 3, Χίος 2, Χάλκη 2. Στα ίδια νησιά άλλοι πάροχοι δηλώνουν 6%· στη Λέσβο 14 τοποθεσίες έχουν 6%, 6 έχουν 4% και 8 δεν δηλώνουν ΦΠΑ. | Η απάντηση στην ερώτηση demo 9 (Λέσβος) δείχνει τι δηλώνει κάθε πάροχος και τι λέει ο κανόνας, και επισημαίνει την ασυμφωνία (απόφαση N11). Η Λήμνος και η Χάλκη δεν ανήκουν στα πέντε νησιά των κέντρων υποδοχής· το καθεστώς ΦΠΑ εκεί είναι «προς επαλήθευση». |
| Άλλες ανωμαλίες | FLAT με step 0: 30 · μηδενικές τιμές ENERGY: 5 · διάμεσος ENERGY 0,4245 €/kWh χωρίς ΦΠΑ | Οι κανόνες του M13 γράφουν στο `data_quality_issues` από την πρώτη μέρα. |

### 1.2 Mockup: κλήσεις και κείμενα

| Κλήση στο `app.js` | Χρήση | Νέο endpoint |
|---|---|---|
| `GET /handover/points` | σημεία παράδοσης | `GET /api/v1/handover/points` |
| `GET /vehicles/{id}`, 23 φορές | κάρτες οχημάτων | `GET /api/v1/vehicles?ids=…`: μία κλήση αντί για 23 |
| `GET /stations/summary` | αριθμοί της αρχικής | `GET /api/v1/stations/summary` (ένα query, cache 60″) |
| `GET /networks?limit=40` | λωρίδα δικτύων | `GET /api/v1/networks?limit=40` |
| `GET /meta` | ενημέρωση και πηγές | `GET /api/v1/meta` |
| `POST /handover/plan` | planner του hero | `POST /api/v1/handover/plan` |
| `POST /enquiries` | φόρμα επικοινωνίας | `POST /api/v1/enquiries`, με συναίνεση, rate limit, honeypot και χρονικό token, χωρίς τρίτους |
| Raster tiles της Stadia | χάρτης | MapLibre με PMTiles (απόφαση 3) |

Κάποια κείμενα του mockup δένονται με το OpenStreetMap, και η αλλαγή τους θέλει έγκριση (απόφαση N4):
- «4.591 φορτιστές … στον χάρτη μας»·
- «καταχωρισμένοι στο OpenStreetMap»·
- η σφραγίδα του OSM·
- το footer.

### 1.3 Παλιό repo (`~/Downloads/GitHub/ev-charging-station-monitor`, branch `redesign`)

Επιβεβαιώθηκαν και τα 14 κενά του business §4. Ο πίνακας δείχνει πώς κλείνει το καθένα.

| Κενό | Πώς κλείνει | Φάση |
|---|---|---|
| 1. OSM αντί για ΜΥΦΑΗ | Ο ΜΥΦΑΗ γίνεται η κύρια πηγή· το OSM μένει μόνο ως ξεχωριστό εφεδρικό layer, εκτός demo. | Φ1 |
| 2. Κατάταξη με ευθεία απόσταση | Χρόνοι από τον πίνακα (table) του OSRM. | Φ4 |
| 3. Χωρίς κόστος και ΦΠΑ | Μηχανή τιμολογίων M1. | Φ2 |
| 4. `delete_many $nin`, τα οχήματα δεν σβήνονται | Swap σε ένα transaction, με `removed_at` αντί για σβήσιμο. | Φ1 |
| 5. Χειροκίνητο import από CLI | Worker με χρονοπρογραμματισμό. | Φ1 |
| 6. 30 queries στο `/handover/points`, 7 στο `/stations/summary`, χωρίς cache | Ένα query ανά endpoint, Redis cache και ETag. | Φ3 |
| 7. Σφάλματα `HTTPException` στα αγγλικά | problem+json με σταθερό `code`, που το μεταφράζει το frontend. | Φ3 |
| 8. Χωρίς auth και οργανισμούς | Auth στο Φ6· org scope σε κάθε B2B query στο Φ11. | Φ6, Φ11 |
| 9. Enquiries χωρίς συναίνεση και rate limit | Συναίνεση με έκδοση κειμένου και rate limit. | Φ3, Φ7 |
| 10. `charge_minutes` χωρίς απώλειες, με AC 7,4 kW ως default | `min(curve, socket, OBC)` και ρητές απώλειες. | Φ4 |
| 11. 10 σημεία παράδοσης hardcoded | Πίνακας `handover_points` με seed και πηγή συντεταγμένων. | Φ4 |
| 12. Χωρίς tests | Golden, contract και integration tests. | κάθε φάση |
| 13. Χωρίς στόλο | `fleet_vehicles` με `is_scenario`. | Φ11 |
| 14. `/api` χωρίς έκδοση | `/api/v1`. | Φ3 |

**Κρατάμε, με tests:** από το `backend/app/services/public_data.py`:
- `compatible_power`, `_curve_kw`, `normalize_vehicle`·
- `DC_PORT_TO_SOCKETS`, `AC_PORT_TO_SOCKETS`·
- τα όρια lat 34–42 / lon 19–30·
- το `re.escape`.

**Αλλάζουν:**
- Το `charge_minutes` ξαναγράφεται, με απώλειες και OBC.
- Τα 10 `HANDOVER_POINTS`, από `ath-airport` 37.9364/23.9445 ως `rho-airport` 36.4054/28.0862, γίνονται seed.

**Δεν μεταφέρουμε:**
- `/test/tomtom*`·
- Celery·
- Notification/Subscription/StatusSnapshot·
- το logging του API key στο `tomtom_service.py`·
- το `.env`.

### 1.4 ErgoHub (μόνο ανάγνωση· τα containers `ergohub-*` δεν τα αγγίζουμε)

| Κομμάτι | Διαδρομή | Μεταφέρεται αυτούσιο | Αλλάζει |
|---|---|---|---|
| Knowledge service | `~/Downloads/GitHub/Freelance/knowledge/` (`app/`, `eval/`, `fetch_models.py`, `models.lock`) | pgvector, BGE-M3 int8 ONNX, bge-reranker-v2-m3, `models.lock`, hybrid RRF k=60, abstention `insufficient_evidence`, ελληνικό FTS, calibration | Chunking ανά άρθρο με breadcrumb· metadata ισχύος (`as_of`, `status`)· small-to-big· νέο golden set |
| Baseline | `knowledge/eval/calibration.json` | — | Στο `Freelance`: Recall@5 0,689 (dev, 151 ερωτήσεις, 123 με απάντηση και 28 χωρίς, μέτρηση 5/12 μετά από relabel). Το PROMPT-plan αναφέρει 0,631. Το worktree `Freelance-rag` δίνει 0,608 σε 115 ερωτήσεις. Θα αναφέρουμε και τα τρία, με τη σημείωση ότι πρόκειται για άλλο corpus και άλλο golden set. |
| Assistant | `Freelance/assistant/app/` (`agent.py`, `mcp_client.py`, `citations.py`, `limits.py` κ.ά.) | Η διάταξη modules (agent, mcp_client, citations, scope, limits, history, memory, streaming, language, policy) και οι confirm cards με `MAX_CARDS=3` | Tools του Ilektron· λήξη κάρτας στα 15′· ημερήσια όρια σε $ |
| MCP | `~/Downloads/GitHub/ergohub-mcp` | Ο σκελετός του server | Streamable HTTP, `mcp>=2.3,<3`, tools του Ilektron, audit |
| UI assistant και φωνής | `Freelance/frontend/src/components/assistant` | Η δομή του widget και το streaming UI· το voice module (P1) | Εμφάνιση κατά το mockup |
| Backend φωνής | Java | — | Port σε Python (P1) |

### 1.5 Μηχάνημα και ports

- **Πόροι:** 26 GiB RAM (11 διαθέσιμα), 16 cores, 95 GB ελεύθερος δίσκος.
- **Εργαλεία:** Docker 29.10.1, Compose v5.8.1, Node v22.22.2. Το σύστημα έχει Python 3.11.2· το project τρέχει σε 3.12 μέσα από uv και Docker.
- **Ports σε χρήση:** 22, 25, 53, 631, 1716, 3389, 5173, 7070, 8000, 21604, 27017.
- **Containers:** τρέχει μόνο το `ilektron-mongo` (127.0.0.1:27017, του παλιού backend). Μένει όπως είναι, ώσπου να μου πεις κάτι άλλο.
- **Προτεινόμενο μπλοκ ports** (όλα ελεύθερα στις 16/12, όλα δεμένα στο 127.0.0.1). Το `make dev` ελέγχει ότι είναι ελεύθερα πριν ξεκινήσει.

  | Υπηρεσία | Port |
  |---|---|
  | Caddy | 8740 |
  | Vite | 5273 |
  | api | 8710 |
  | mcp | 8711 |
  | knowledge | 8712 |
  | worker metrics | 8713 |
  | OSRM | 8714 |
  | geocoder (P1) | 8715 |
  | Postgres | 5442 |
  | Redis | 6389 |
  | Mailpit UI / SMTP | 8725 / 1125 |

### 1.6 Εξωτερικές υπηρεσίες (έλεγχος 16/12/2026)

| Υπηρεσία | Τι ισχύει |
|---|---|
| Anthropic API, Sonnet 5 | $2 input / $10 output ανά MTok· cache write 5′ $2,50, 1 ώρας $4· cache read $0,20· batch $1/$5. Οι τιμές αυτές είναι πια οι κανονικές· η αύξηση σε $3/$15 δεν θα γίνει. |
| Anthropic API, Haiku 4.5 | $1/$5· cache read $0,10· batch $0,50/$2,50. |
| Anthropic API, άλλα μοντέλα στη σελίδα | Sonnet 5.5 $2/$10 · Haiku 5.5 $0,10/$0,50 για prompts ως 100k tokens · Opus 5.5 $4/$20. |
| Anthropic API, γενικοί όροι | Τα μοντέλα 4.7 και νεότερα έχουν νεότερο tokenizer, με ~30% περισσότερα tokens. Δεν υπάρχει free tier· η ελάχιστη αγορά είναι $5. Το `inference_geo: "us"` κοστίζει ×1,1· η σελίδα δεν δίνει επιλογή inference μόνο στην ΕΕ. |
| Stadia Maps | Vector style alidade_smooth. Τα EU endpoints (`tiles-eu.stadiamaps.com`, `api-eu.stadiamaps.com`) συνδέουν τους χρήστες πάντα σε servers της ΕΕ. Τα 200k δωρεάν credits ισχύουν μόνο για μη εμπορική χρήση· Starter $20/μήνα, Standard $80, Professional $250. Η διάρκεια διατήρησης της IP δεν αναφέρεται. |
| OpenFreeMap | Δωρεάν, και για εμπορική χρήση, χωρίς SLA. |
| MapTiler | 5k sessions δωρεάν· Flex $30. |
| Geofabrik | Το `greece-latest.osm.pbf` είναι 328 MB και ενημερώνεται καθημερινά. |
| OSRM | Το serving με MLD για Γερμανία ή Γαλλία θέλει 3–5 GB RAM· η Ελλάδα είναι πολύ μικρότερη. |
| Φιλοξενούμενο routing | ORS: 2.000 αιτήματα/μέρα δωρεάν. GraphHopper: 500 credits/μέρα, μετά €69/€199/€479. |
| Geocoding | Το δημόσιο Nominatim απαγορεύει φορτίο παραγωγής. |
| Open EV Data | MIT, με υποχρεωτική ορατή αναφορά «Open EV Data». Το repo αρχειοθετήθηκε στις 4/5/2025, άρα ο κατάλογος είναι παγωμένος. |
| MET Norway Locationforecast 2.0 (έλεγχος 24/12/2026) | Δωρεάν, χωρίς κλειδί· άδεια CC BY 4.0 και NLOD 2.0, που επιτρέπουν και εμπορική χρήση με αναφορά «Data from MET Norway». Υποχρεωτικό User-Agent που ταυτοποιεί την εφαρμογή και δίνει τρόπο επικοινωνίας· αλλιώς 403. Συντεταγμένες το πολύ 4 δεκαδικά (με 5+ δίνει 403). Σεβασμός του `Expires` και χρήση του `If-Modified-Since`· συνολικά κάτω από 20 αιτήματα/s. Πρόγνωση 9 ημερών· εκτός Σκανδιναβίας ενημερώνεται κάθε 6 ώρες, και το ίδιο αίτημα επιτρέπεται το πολύ κάθε 3 ώρες. Χωρίς SLA. Το όνομα του προϊόντος δεν πρέπει να υπονοεί σχέση με Yr, NRK ή MET, και δεν χρησιμοποιούμε το λογότυπο του Yr. |
| ElevenLabs | Scribe v2 $0,22/ώρα, Realtime $0,39/ώρα· TTS Flash $0,04 και v3 $0,08 ανά 1k χαρακτήρες. Δεν ξαναελέγχθηκαν: «προς επαλήθευση». |

---

## 2. Αρχιτεκτονική

### 2.1 Υπηρεσίες και ροές

```
 Browser (React 19, MapLibre)                     Claude Desktop / Claude Code
        │                                                   │ MCP (streamable HTTP, Bearer token)
        ▼                                                   ▼
 ┌──────────────────────────── Caddy :8740 ───────────────────────────────────┐
 │ /        → web (Vite :5273 σε dev, στατικό build στο demo)                 │
 │ /api/*   → api :8710      /mcp → mcp :8711      /tiles/* → αρχεία PMTiles  │
 │ CSP χωρίς inline scripts, security headers                                 │
 └────────────────────────────────────────────────────────────────────────────┘
        │                                                   │
        ▼                                                   ▼
 api (FastAPI)                                       mcp (Python SDK)
  /api/v1, auth, συναίνεση                            tools + resources, audit_log
  domain: M1 M2 M3 M4 M7                              καλεί το api με το token του χρήστη
  assistant: agent ── MCP client ───────────────────►
     ├─► Anthropic API (μόνο από εδώ)
     ├─► knowledge :8712 (BGE-M3 int8 + reranker, ONNX σε CPU)
     └─► OSRM :8714 (MLD, Ελλάδα)
        │
        ▼
 PostgreSQL 16 + PostGIS + pgvector :5442  ◄──  worker
 Redis :6389 (cache, rate limits, όρια κόστους)   ├─ M5: δυναμικό κάθε 5′, στατικό κάθε ώρα (conditional GET)
 Mailpit :8725/:1125 (email σε dev)               ├─ corpus, logos, data quality, retention
                                                  └─ metrics :8713
```

| Ροή | Βήματα |
|---|---|
| Ζωντανά δεδομένα | worker → ΜΥΦΑΗ με conditional GET → έλεγχος σχήματος και πλήθους → staging → swap σε ένα transaction → `status_events` μόνο σε αλλαγή → API με ETag → το frontend κάνει polling κάθε 60″ με `If-None-Match` (το 304 δεν κοστίζει σχεδόν τίποτα) |
| Κόστος και κατάταξη | UI ή tool → domain (M1/M2) → πίνακας χρόνων από το OSRM → απάντηση με breakdown, κλειδί κανόνα και έκδοση |
| Assistant | ερώτηση → router με Haiku (scope, γλώσσα, νομικό ή φορολογικό θέμα) → Sonnet 5 με τα tools του MCP → τα tools καλούν api και knowledge → έλεγχος citations και αριθμών → SSE στον browser → καταγραφή tokens και κόστους → έλεγχος ορίων |
| Εξωτερικός agent | Claude Code → `/mcp` με Bearer token → τα ίδια tools, το ίδιο audit |
| Γνώση | worker → επίσημα κείμενα → parser ανά τύπο → chunks με metadata ισχύος → embeddings → pgvector και FTS. Τα ζωντανά δεδομένα δεν μπαίνουν ποτέ στο vector store. |

### 2.2 Δέντρο του repo

```
ilektron/
├── apps/web/                     Vite + React 19 + TS strict
│   ├── src/app/                  router, providers, layout
│   ├── src/pages/                home, map, station, planner, vehicles, networks, account/*, org/*, legal/*, errors/*
│   ├── src/features/             map, stations, handover, assistant, auth, consent, settlements, quota
│   ├── src/components/           Button, Sticker, Slip, StatusBadge, PriceTag, …
│   ├── src/styles/               tokens.css (από το :root του mockup), fonts.css, global.css
│   ├── src/i18n/                 el.json, en.json, errors.el.json, errors.en.json
│   ├── src/lib/                  API client από το OpenAPI, problem+json, μορφοποίηση (Intl)
│   ├── public/fonts/             Fira Sans Extra Condensed, Geologica (self-hosted, με ελληνικά)
│   └── e2e/                      Playwright, axe, visual comparison
├── services/
│   ├── api/ilektron_api/         routers/, domain/{tariffs,ranking,fit,settlement,quota}/, auth/, assistant/, consent/, db/
│   ├── worker/ilektron_worker/   collector/, ocpi/, brands.py, logos.py, quality.py, retention.py, corpus/
│   ├── mcp/ilektron_mcp/         server.py, tools/, resources/, auth.py, audit.py
│   └── knowledge/ilektron_kb/    ingest/, chunking/, embed/, retrieve/, rerank/, eval/
├── packages/py-common/           settings, logging χωρίς PII, problem+json, Decimal helpers, μοντέλα OCPI
├── config/                       brands.yaml, exclusions.yaml, handover_points.yaml, cookies.yaml, policy_rules/*.yaml, vehicles_extra.yaml
├── corpus/manifest.yaml          πηγές, άδειες, sha256 (τα αρχεία στο data/, gitignored)
├── eval/golden/                  dev.jsonl, test.jsonl · eval/reports/
├── models/models.lock            (τα ONNX gitignored)
├── data/                         gitignored: ΜΥΦΑΗ raw, snapshot demo, osrm/, pmtiles/, logos/
├── infra/                        compose.yaml, compose.demo.yaml, caddy/Caddyfile, postgres/Dockerfile, osrm/prepare.sh
├── docs/                         adr/, plan/, legal/drafts/, privacy/ropa.md, mcp.md, auth-google.md
├── LOGOS.md, logos.json
├── Makefile                      dev, test, e2e, eval, sync-once, demo-offline
└── .github/workflows/ci.yml, .pre-commit-config.yaml (gitleaks), .env.example
```

### 2.3 Μοντέλο δεδομένων

| Ομάδα | Πίνακες και βασικά πεδία | Σημειώσεις |
|---|---|---|
| Συλλογή | `sync_runs` (feed, started_at, finished_at, http_status, etag, last_modified, bytes, counts, duration_ms, error, outcome) | Μία γραμμή ανά προσπάθεια· από εδώ μετριέται το KPI φρεσκάδας. |
| Δίκτυο φόρτισης | `operators` (party_id, name_raw, website, logo_sha256) · `brands` (slug, display_name, logo, source) · `locations` (ΟCPI id, name, address, city, postal_code, `geom geography(Point,4326)`, publish, is_test, operator/suboperator/owner, brand_id, opening_times, twentyfourseven, last_updated, removed_at) · `evses` (**id** bigint, location_id, ocpi_uid, ocpi_evse_id, status, status_since, capabilities, removed_at, UNIQUE(location_id, ocpi_uid)) · `connectors` (evse_id, ocpi_id, standard, format, power_type, max_voltage, max_amperage, max_electric_power, kw) · `tariffs` (ocpi_id, party_id, currency, type, elements jsonb, content_hash, last_updated) · `connector_tariffs` | Το `owner` δεν εκτίθεται ποτέ από το API. Τα χρήματα αποθηκεύονται σε `NUMERIC` και διαβάζονται ως `Decimal`. |
| Κατάσταση | `status_events` (evse_id → `evses.id`, status, observed_at, source_last_updated, sync_run_id), PARTITION BY RANGE(observed_at) ανά μήνα · `operator_heartbeats` (operator_id, last_change_at, checked_at) | Αλλαγή κλειδιού (§2.8). Διατήρηση: απόφαση 12. |
| Ποιότητα | `data_quality_issues` (kind, severity, entity_type, entity_id, details, first_seen_at, last_seen_at, resolved_at) | Οι κανόνες του M13 τρέχουν από την πρώτη μέρα. |
| Οχήματα και παράδοση | `vehicles` (brand, model, variant, usable_kwh, obc_kw, dc_max_kw, dc_curve, consumption_kwh_100km, ports, source, source_url) · `handover_points` (slug, name_el, name_en, kind, geom, altitude_m, source) · `charging_sessions` (P1: εκτίμηση έναντι πραγματικού) | Ο καιρός (M19) δεν έχει πίνακα: οι προγνώσεις μένουν στο Redis όσο ορίζει το `Expires` του MET Norway (Φ4β). |
| Κανόνες | `policy_rules` (key, version, jurisdiction, rule jsonb, legal_basis, kb_chunk_id, effective_from, effective_to, verified_at, status verified/unverified/superseded) | Κάθε υπολογισμός επιστρέφει key και version. Ένας κανόνας unverified εμφανίζεται ως «προς επαλήθευση». |
| B2B | `orgs` (name, is_scenario) · `memberships` (role) · `fleet_vehicles` (vehicle_id, powertrain, co2_g_km, list_price, contract_type, lease_months, start_date, is_scenario) · `settlement_policies` (version, target, tolerance, eta, price, service_fee, cap, vat_rate, effective_from, effective_to) · `settlements` (rental_ref, policy_id, soc_target, soc_return, quote, decision, reason, decided_by, decided_at) · `quota_reports` (year, inputs_hash, result, rule_versions) | Κάθε query περιορίζεται στον οργανισμό του χρήστη. Δεν κρατάμε πινακίδες ούτε στοιχεία πελατών. |
| Ταυτότητα | `users` · `webauthn_credentials` (credential_id, public_key, sign_count, transports, backup_eligible, backup_state, aaguid, name, last_used_at) · `oauth_identities` (provider, subject, email) · `sessions` (token_hash, created_at, last_seen_at, expires_at, revoked_at, ip_trunc) · `email_tokens` (purpose, token_hash, expires_at, used_at) · `access_tokens` (prefix, hash, scopes, org, last_used_at, revoked_at) | Τα `access_tokens` είναι τα personal tokens για το MCP (απόφαση N10). |
| Ιδιωτικότητα | `consents` (subject_pseudonym, user, policy_version, choices, at, source) · `saved_places` · `saved_vehicles` · `contact_messages` (consent_version, retention_until) · `maintenance_runs` | Η διαγραφή λογαριασμού περνά σε όλους τους πίνακες, μαζί με συνομιλίες και μνήμη. |
| Audit | `audit_log` (at, actor_kind user/mcp/system, actor, org, action, target, ip_trunc, details), μόνο προσθήκη | Καταγράφει κάθε εγγραφή, κάθε κλήση MCP και τα γεγονότα auth. |
| Γνώση | `kb_documents` (url/ELI, publisher, doc_type, title, lang, published_at, valid_from, valid_to, version, license, sha256, retrieved_at, verified_at, status, amends, amended_by) · `kb_chunks` (document, parent_chunk, breadcrumb, unit, text, lang, `embedding vector(1024)` με HNSW, `tsv` ελληνικό/αγγλικό, weight) | Metadata κατά το rag-corpus §2. |
| Eval | `eval_items` (split dev/test, question, lang, expected_chunk_ids, answerable, expected_tool, tags) · `eval_runs` (git_sha, models_lock_sha, config, metrics, cost_usd) · `eval_results` | — |
| Assistant | `conversations` (user ή anon_hash, lang, retention_until) · `messages` (role, content, citations, tool_calls, tokens in/out/cache, cost_usd, latency_ms, model) · `assistant_actions` (tool, args, status, expires_at) · `assistant_memory` (μόνο με συναίνεση) · `ai_usage_daily` | Τα όρια κόστους ελέγχονται με μετρητές στο Redis και αυτόν τον πίνακα. |

### 2.4 Endpoints

| Ομάδα | Endpoints | Πρόσβαση | Φάση |
|---|---|---|---|
| Μετα | `GET /api/v1/meta` · `GET /api/v1/sync/status` · `GET /api/v1/sources` | δημόσια | Φ3 |
| Σταθμοί | `GET /api/v1/stations` (bbox ή near, φίλτρα, cursor) · `GET /api/v1/stations/geo` (συμπαγές GeoJSON για τον χάρτη, με ETag) · `GET /api/v1/stations/summary` · `GET /api/v1/stations/{id}` · `GET /api/v1/stations/{id}/tariffs` · `GET /api/v1/stations/{id}/history` · `GET /api/v1/status?ids=` | δημόσια | Φ3 |
| Δίκτυα | `GET /api/v1/networks` · `GET /api/v1/networks/{slug}` | δημόσια | Φ3 |
| Οχήματα | `GET /api/v1/vehicles?query=&ids=` · `GET /api/v1/vehicles/{id}` | δημόσια | Φ4 |
| Αναζήτηση | `GET /api/v1/search?q=` (μόνο στα δικά μας δεδομένα) | δημόσια | Φ3 |
| Υπολογισμοί | `POST /api/v1/cost/estimate` (M1) · `POST /api/v1/stations/rank` (M2) · `POST /api/v1/itineraries/fit` (M3) | δημόσια, με rate limit | Φ2, Φ4 |
| Παράδοση | `GET /api/v1/handover/points` · `GET /api/v1/handover/points/{id}` · `POST /api/v1/handover/plan` (από το Φ4β με πεδίο `weather`) | δημόσια | Φ4, Φ4β |
| Επικοινωνία | `POST /api/v1/enquiries` | δημόσια, rate limit, συναίνεση | Φ3 |
| Συναίνεση | `GET /api/v1/consent/registry` · `POST /api/v1/consents` | δημόσια | Φ7 |
| Auth | `POST /api/v1/auth/passkeys/register/options` και `/verify` · `POST /api/v1/auth/passkeys/login/options` και `/verify` · `GET /api/v1/auth/google/start` · `GET /api/v1/auth/google/callback` · `POST /api/v1/auth/email/verify` · `POST /api/v1/auth/recovery` · `POST /api/v1/auth/logout` · `POST /api/v1/auth/logout-all` | — | Φ6 |
| Λογαριασμός | `GET/PATCH/DELETE /api/v1/me` · `GET/PATCH/DELETE /api/v1/me/passkeys/{id}` · `GET /api/v1/me/sessions` · `GET /api/v1/me/export` · `GET/POST/DELETE /api/v1/me/places` και `/me/vehicles` · `GET /api/v1/me/consents` · `GET/POST/DELETE /api/v1/me/tokens` | χρήστης | Φ6 |
| Οργανισμός | `POST /api/v1/settlements/quote` · `POST /api/v1/settlements` · `GET /api/v1/settlements/{id}` · `GET /api/v1/orgs/{org}/quota?year=` · `POST /api/v1/orgs/{org}/fleet/import` · `GET /api/v1/orgs/{org}/settlement-policies` | μέλος του οργανισμού | Φ11 |
| Assistant | `POST /api/v1/assistant/conversations` · `POST /api/v1/assistant/conversations/{id}/messages` (SSE) · `POST /api/v1/assistant/actions/{id}/confirm` και `/reject` · `GET /api/v1/assistant/usage` | ανώνυμος με όριο ή χρήστης | Φ10 |
| Admin | `GET /api/v1/admin/sync-runs`, `/data-quality`, `/eval-runs`, `/ai-cost`, `/contact-messages`, `/corpus` | admin | Φ12 (ελάχιστο) |
| Λειτουργία | `/healthz` · `/readyz` · `/metrics` (μόνο εσωτερικά) | — | Φ0 |
| Knowledge (εσωτερικό) | `POST /search` · `GET /documents/{id}` · `GET /chunks/{id}` | μόνο από api και mcp | Φ8 |

Κοινοί κανόνες για όλα τα endpoints:
- **Σφάλματα:** problem+json (RFC 9457) με σταθερό `code`, για παράδειγμα `not_found`, `validation_failed`, `rate_limited`, `policy_not_in_force`, `quota_out_of_scope`, `cost_cap_reached`, `upstream_unavailable`.
- **Τεκμηρίωση:** πλήρες OpenAPI στο `/api/v1/openapi.json`· από αυτό παράγεται ο TypeScript client.

### 2.5 MCP server

- **Τεχνικά:** επίσημο Python SDK (`mcp>=2.3,<3`), streamable HTTP στο `/mcp`.
- **Πρόσβαση:**
  - Personal token ανά χρήστη (απόφαση N10).
  - Ο ανώνυμος καλεί μόνο τα δημόσια read tools, με rate limit.
  - Κάθε κλήση γράφεται στο `audit_log`.

| Tool | Module | Πρόσβαση | Φάση |
|---|---|---|---|
| `search_stations(lat, lon, radius_km, filters)` · `get_station(id)` · `get_live_status(ids)` · `list_networks()` | δεδομένα, M5 | δημόσια | Φ9 |
| `get_tariffs(station_id)` · `estimate_session_cost(station_id, kwh, minutes, start_at)` | M1 | δημόσια | Φ9 |
| `estimate_charge(vehicle_id, from_soc, to_soc, station_id)` · `plan_handover(point_id, vehicle_id, soc_now, soc_target, ready_by)` · `search_vehicles(query)` | M2, M19 (το `plan_handover` επιστρέφει και το πεδίο `weather`) | δημόσια | Φ9 |
| `knowledge_search(query, filters)` | RAG | δημόσια | Φ9 |
| `ev_fit(vehicle_id, origin, destination, soc_start)` | M3 | δημόσια | αν προλάβουμε |
| `quote_settlement(vehicle_id, soc_target, soc_return, policy_id)` · `quota_status(org_id, year)` | M4, M7 | token και org scope | Φ11 |
| `save_place` · `create_enquiry` | εγγραφή | token, με επιβεβαίωση | Φ9 |
| `confirm_action(action_id)` (νέο) | εγγραφή | token | Φ9 |
| `tco_compare` · `bik_estimate` | M8 | — | P1 |
| `depot_sizing` | M10 | — | P2 |

- **Resources:** `ilektron://sources` (πηγές, άδειες, εκδόσεις corpus) και `ilektron://sync-status`.
- **Μόνο έτοιμα tools:** καταχωρίζουμε μόνο όσα tools έχουν υλοποιηθεί· κανένα stub.
- **Σύνδεση από Claude Code:**

  ```
  claude mcp add --transport http ilektron http://localhost:8740/mcp --header "Authorization: Bearer <token>"
  ```

- **Σύνδεση από Claude Desktop:** μέσα από το `mcp-remote` («προς επαλήθευση»). Οι οδηγίες γράφονται στο `docs/mcp.md`.

### 2.6 Χάρτης σελίδων

Τα ελληνικά είναι η προεπιλογή· τα αγγλικά βρίσκονται κάτω από το `/en/…`.

| Περιοχή | Σελίδα και route | Στο demo | Mockup |
|---|---|---|---|
| Δημόσιες | Αρχική `/` | ναι | εγκεκριμένο |
| | Χάρτης με λίστα `/map` (φίλτρα: ισχύς, socket, δίκτυο, κατάσταση τώρα, τιμή, 24ωρο) | ναι | νέο, Πέμπτη |
| | Σταθμός `/stations/:id` | ναι | νέο, Πέμπτη |
| | Planner: slip της αρχικής, πλήρης σελίδα `/planner` | slip ναι, σελίδα αν προλάβουμε | από το mockup |
| | Σημείο παράδοσης `/handover/:point` | απλή | παραλλαγή της σελίδας σταθμού |
| | Οχήματα `/vehicles`, `/vehicles/:id` · Δίκτυα `/networks`, `/networks/:slug` | αν προλάβουμε | από τα ίδια components |
| | Στόλοι `/fleets` · Οδηγοί `/drivers` | P1 (στο demo ως ενότητες της αρχικής) | — |
| | Επικοινωνία `/contact` · Κατάσταση δεδομένων `/data-status` · Πηγές και άδειες `/sources` | ναι | από τη γλώσσα του mockup |
| | Assistant `/assistant` και widget | ναι | νέο, Παρασκευή |
| Λογαριασμός | `/signin`, `/signup`, `/verify-email`, `/recover` | ναι (passkeys) | νέο, Παρασκευή |
| | `/account`, `/account/security` (passkeys, Google, sessions), `/account/privacy` (ιστορικό συναινέσεων, εξαγωγή, διαγραφή), `/account/tokens` | ναι, ελάχιστο | νέο, Παρασκευή |
| | `/account/places`, `/account/vehicles` | P1 | — |
| Οργανισμός | `/org/:org/quota`, `/org/:org/returns` | ναι, ως «Σενάριο επίδειξης» | νέο, Παρασκευή |
| | `fleet`, `contracts`, `members`, `api-keys`, `usage` | P1 | — |
| Νομικά | `/legal/privacy`, `/legal/terms`, `/legal/cookies`, `/legal/cookie-settings`, `/legal/ai` (άρθρο 50 και «Πώς δουλεύει το AI»), `/legal/accessibility` | ναι, μόνο με την ένδειξη «Σχέδιο» | κοινό πρότυπο |
| Σφάλματα | 404, 500, εκτός σύνδεσης, συντήρηση, session που έληξε, 403 | ναι | κοινό πρότυπο |
| Admin | `/admin/sync`, `/admin/eval`, `/admin/ai-cost`, `/admin/data-quality`, `/admin/messages`, `/admin/corpus` | eval, κόστος AI και συλλογή, αν προλάβουμε | απλό |

### 2.7 Κοινές τεχνικές επιλογές

#### Frontend
- **Πακέτα** (ευθυγραμμισμένα με το ErgoHub):
  - TypeScript strict·
  - React ^19.0.0, react-router-dom ^7.1.5, TanStack Query·
  - framer-motion ^12.4.2, μόνο για σκόπιμη κίνηση και με σεβασμό στο `prefers-reduced-motion`·
  - Vite ^8.3.8, Vitest ^5.1.1, TypeScript ^5.9.3·
  - @playwright/test ^1.65.1, @axe-core/playwright ^4.14.1·
  - maplibre-gl, pmtiles, supercluster, i18next.
- **Κατάσταση του χάρτη:** φίλτρα, zoom και επιλεγμένος σταθμός ζουν στο URL.

#### Design tokens (από το `:root` του `design/mockup-approved/styles.css`)
- **Χρώματα:**

  | Token | Τιμή |
  |---|---|
  | `--ink` | #000 |
  | `--white` | #fff |
  | `--signal` | #ffd000 |
  | `--asphalt` | #eeeff0 |
  | `--kerb` | #55585c |
  | `--line` | #d5d7da |
  | `--field` | #84878b |
  | `--night-line` | #2b2b2b |
  | `--night-text` | #b9bbbe |
  | σφάλμα | #a1120c |

- **Γραμματοσειρές:** Fira Sans Extra Condensed (600/700/800i/900i) και Geologica (300–600), self-hosted με ελληνικά.
- **Διάταξη:** `--gutter clamp(16px,4vw,48px)`, `.wrap` 1320px, sticky header 68px.
- **Hero:** grid 7fr/5fr.
- **Components:** `.btn--signal` με σκιά 3px· sticker με κλίση −4,5°· slip grid 300px+1fr.

#### Backend
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic.
- httpx, APScheduler.
- py_webauthn, Authlib.
- Το SDK της Anthropic.
- onnxruntime, pdfplumber, Tesseract `ell`.
- `Decimal` σε όλη τη διαδρομή.

#### Ασφάλεια
- **Headers:** CSP χωρίς inline scripts (το MapLibre θέλει `worker-src blob:`)· HSTS στην παραγωγή· Referrer-Policy· Permissions-Policy, με geolocation και μικρόφωνο μόνο όπου χρειάζονται.
- **Πρόσβαση:** CORS μόνο για τη δική μας προέλευση· rate limits ανά IP και ανά χρήστη, αυστηρότερα σε auth και assistant.
- **Κλειδιά:**
  - Γράφονται στο `~/.config/ilektron/env` (chmod 600), από τον Κωνσταντίνο.
  - Διαβάζονται ως `SecretStr`.
  - Ένα φίλτρο logging τα κρύβει· ένα test το επιβεβαιώνει.
- **Πριν από κάθε commit:** gitleaks.

#### Παρατηρησιμότητα
- Logs σε JSON, χωρίς μυστικά και χωρίς PII· οι IP κόβονται σε /24 (IPv4) ή /48 (IPv6).
- `/healthz` και `/readyz` σε κάθε υπηρεσία.
- Μετρικές Prometheus: ηλικία τελευταίου sync, διάρκεια, σφάλματα, latency, κόστος tokens.

#### Tests και CI
- **pytest:** unit, golden, contract σε αληθινά fixtures του ΜΥΦΑΗ (με αναφορά CC BY 4.0 στον φάκελο), integration σε πραγματική Postgres.
- **Frontend:** Vitest· Playwright για E2E, axe και visual comparison.
- **CI:** GitHub Actions, που θα τρέξουν όταν υπάρξει remote.

### 2.8 Αλλαγές ονομάτων σε σχέση με το features.md

| Τι | features.md | Πλάνο | Γιατί |
|---|---|---|---|
| Κλειδί του `status_events` | `evse_uid` | `evse_id`, που δείχνει στο εσωτερικό `evses.id` | 330 `uid` επαναλαμβάνονται· το uid μόνο του δεν αρκεί ως κλειδί. |
| Πεδίο OCPI `evse_id` | — | `ocpi_evse_id` | Να μη μπερδεύεται με το εσωτερικό κλειδί. |
| Tool | — | `confirm_action(action_id)` | Η επιβεβαίωση των write tools πρέπει να ισχύει και έξω από το δικό μας UI (Claude Desktop/Code). |
| Endpoints | — | `GET /api/v1/stations/geo`, `GET /api/v1/status?ids=`, `GET /api/v1/vehicles?ids=` | Ο χάρτης φορτώνει με ένα αίτημα και ETag· οι 23 κλήσεις του mockup γίνονται μία. |
| Πίνακας | — | `operator_heartbeats` | Υλοποιεί τον κανόνα stale (απόφαση N1). |
| Module | — | M19 «Καιρός και θερμοκρασία» (P1) | Προστέθηκε στις 24/12/2026 με απόφαση του Κωνσταντίνου· η θερμοκρασία αλλάζει τον χρόνο φόρτισης και την κατανάλωση (Φ4β). |

---

## 3. Φάσεις

**Πώς διαβάζεται:**
- Οι ώρες είναι ώρες δουλειάς μου με Claude Code, μαζί με τον έλεγχο. Οι εργασίες στο παρασκήνιο (προετοιμασία OSRM, embeddings, λήψεις) δεν μετράνε.
- Κάθε φάση ξεκινά από τα tests της (golden ή contract) και κλείνει με commit.

### Φ0 · Υποδομή και σκελετός · 3 ώρες · δυσκολία χαμηλή-μέτρια · demo: ναι
- **Περιεχόμενο:**
  - Compose με τις υπηρεσίες:
    - db: δικό μας Dockerfile, PostGIS 16 και pgvector·
    - redis, caddy, mailpit·
    - api, worker, mcp, knowledge·
    - osrm (με profile).
  - Το Makefile:
    - το `make dev` ελέγχει τα ports, σηκώνει το compose, τρέχει migrations και seed·
    - υπάρχουν επίσης `test`, `e2e`, `eval`, `sync-once`, `demo-offline`.
  - Python: uv workspace σε 3.12, ruff, mypy strict στο `domain/`.
  - Alembic: το baseline ενεργοποιεί `postgis`, `vector`, `pg_trgm`, `unaccent`.
  - Σκελετός του web: tokens, γραμματοσειρές, i18n.
  - Ποιότητα και τεκμηρίωση: pre-commit με gitleaks, CI, `.env.example` χωρίς τιμές, stubs για τα ADR 0001–0010.
- **Αρχεία:** `infra/compose.yaml`, `infra/postgres/Dockerfile`, `infra/caddy/Caddyfile`, `Makefile`, `pyproject.toml`, `apps/web/package.json`, `apps/web/src/styles/tokens.css`, `.pre-commit-config.yaml`, `docs/adr/*`.
- **Κίνδυνοι:**
  - Το image με PostGIS και pgvector μαζί θέλει build.
  - Συγκρούσεις ports· τις προλαβαίνει ο έλεγχος στο `make dev`.
- **Απόδειξη:**
  - Το `curl localhost:8740/api/readyz` επιστρέφει `db: ok, redis: ok`.
  - Screenshot του κενού κελύφους, με τις σωστές γραμματοσειρές.
  - Το `pre-commit run --all-files` περνά καθαρό.

### Φ1 · ΜΥΦΑΗ και collector M5 (από την πρώτη μέρα) · 7 ώρες · δυσκολία μέτρια-υψηλή · demo: ναι
- **Περιεχόμενο:**
  - **Parser OCPI 2.2:**
    - Pydantic· ανεκτικός στο `"6.0"`, στον κενό ΦΠΑ και στο BOM.
    - Contract tests σε κομμένα αληθινά fixtures.
  - **Χρονοπρογραμματισμός:**
    - Το δυναμικό αρχείο τραβιέται κάθε 5′ (απόφαση N2).
    - Το στατικό τραβιέται στην εκκίνηση και κάθε ώρα με conditional GET· αλλάζει μία φορά τη μέρα, νωρίς το πρωί.
  - **Ανθεκτικότητα:**
    - Timeouts και retries με backoff.
    - Έλεγχος σχήματος και πλήθους: απορρίπτεται αρχείο με πτώση >10% στις τοποθεσίες.
    - Swap σε ένα transaction μέσω staging· `removed_at` αντί για σβήσιμο.
    - Μία γραμμή στο `sync_runs` ανά προσπάθεια.
  - **Κατάσταση:**
    - Η τρέχουσα κατάσταση γράφεται στο `evses`.
    - Το `status_events` παίρνει γραμμή μόνο σε μετάβαση· έχει μηνιαίες partitions.
    - Ο κανόνας stale ισχύει ανά operator (απόφαση N1).
  - **Brands και λογότυπα:**
    - Το `brands.yaml` αντιστοιχίζει brands, με εξαιρέσεις για δοκιμαστικές τοποθεσίες και φυσικά πρόσωπα.
    - Τα logos κατεβαίνουν, αποθηκεύονται με sha256 και καταγράφονται στο `logos.json` και στο `LOGOS.md`.
  - **Κανόνες ποιότητας (M13):**
    - DEFAULT·
    - 24% σε ENERGY·
    - κενός ΦΠΑ·
    - FLAT με step 0·
    - μηδενική τιμή·
    - διπλό uid·
    - συντεταγμένες εκτός ορίων·
    - connector χωρίς ισχύ·
    - ΦΠΑ 4% ή 17% εκτός της λίστας νησιών από τα `policy_rules`·
    - operator χωρίς πρόσφατη ενημέρωση.
  - **Μετρικές:** `ilektron_sync_last_success_timestamp`, `ilektron_sync_duration_seconds`, `ilektron_sync_errors_total`, `ilektron_status_transitions_total`.
- **Αρχεία:** `services/worker/ilektron_worker/ocpi/{models,parse}.py`, `collector/{fetch,swap,status}.py`, `brands.py`, `logos.py`, `quality.py`, `config/brands.yaml`, τα models και τα migrations στο `packages/py-db/` (ADR 0011· αρχικά `services/api/ilektron_api/db/`).
- **Κίνδυνοι:**
  - Ο ΜΥΦΑΗ μπορεί να πέσει. Κρατάμε τα τελευταία καλά δεδομένα και το UI δείχνει «συλλογή από …».
  - Η σημασία του `last_updated` (§6).
  - Κάθε 200 φέρνει ~36 MB JSON· εκτίμηση 1–2″ parse.
- **Απόδειξη:**
  - Δύο συνεχόμενα `make sync-once`: το δεύτερο δίνει 304 και καμία εγγραφή.
  - Τα SQL counts συμφωνούν με το προφίλ (4.358 `publish=true` στο σημερινό αρχείο).
  - Περνούν τα tests του features M5:
    - ίδιο ETag σημαίνει καμία εγγραφή·
    - μία αλλαγή γράφει ένα γεγονός·
    - η stale κατάσταση εμφανίζεται ως άγνωστη·
    - η επανάληψη είναι idempotent.
  - Περνούν και τα επιπλέον tests: κομμένο αρχείο, BOM, `"6.0"`.

### Φ2 · M1 μηχανή τιμολογίων OCPI 2.2.1 · 5 ώρες · δυσκολία υψηλή · demo: ναι
- **Περιεχόμενο:**
  - **Restrictions:**
    - Ώρα και ημερομηνία· wrap όταν end < start· το `00:00` ως end σημαίνει τέλος της μέρας.
    - kWh, ρεύμα, ισχύς, διάρκεια, μέρα εβδομάδας.
    - Τοπική ώρα Europe/Athens.
    - Το min είναι inclusive, το max exclusive.
  - **Επιλογή element:** για κάθε dimension ισχύει το πρώτο element που περνά όλα τα restrictions.
  - **Κατανομή:** η ενέργεια μοιράζεται γραμμικά, εκτός αν δοθεί profile ισχύος.
  - **Στρογγυλοποίηση `step_size`:**
    - Wh για ENERGY, δευτερόλεπτα για TIME/PARKING.
    - Στρογγυλεύει προς τα πάνω το σύνολο του dimension, με το step του τελευταίου ενεργού element (ADR 0008).
  - **Ποσά:**
    - Το FLAT χρεώνεται μία φορά· ισχύουν min_price και max_price.
    - ΦΠΑ ανά component.
    - Ακριβείς ρητοί αριθμοί (`Fraction`) μέσα στο engine· ROUND_HALF_UP σε 2 δεκαδικά μόνο σε ό,τι επιστρέφεται: καθαρό, σύνολο, ΦΠΑ ως η διαφορά τους, γραμμές με άθροισμα ίσο με το καθαρό. Αρχικά «μόνο στο τελικό ποσό»· άλλαξε 25/12/2026 (ADR 0030).
  - **Έξοδος:** breakdown και `vat_declared`.
  - **Έλεγχος ερμηνείας:** σε 2–3 επίσημους τιμοκαταλόγους (DEI Blue, ERMIS/nrg, Protergia), πριν εμφανιστούν τιμές δημόσια. Καταγράφεται στο `docs/data/tariff-validation.md`.
  - **Εμφάνιση:**
    - «με ΦΠΑ x%» ή «ο ΦΠΑ δεν δηλώνεται»·
    - εύρος για τα διπλά τιμολόγια της DEI Blue.
- **Αρχεία:** `services/api/ilektron_api/domain/tariffs/{model,restrictions,engine,vat}.py`, `tests/domain/test_tariffs_golden.py`, `POST /api/v1/cost/estimate`.
- **Κίνδυνοι:**
  - Αμφισημίες του OCPI, που καταγράφονται σε ADR.
  - Ασυμφωνία με τους τιμοκαταλόγους. Τότε εμφανίζουμε «τιμή όπως δηλώνεται στον ΜΥΦΑΗ» ή κρύβουμε την τιμή μέχρι να λυθεί.
- **Απόδειξη:** περνούν τα 8 goldens του features M1, τα property tests (μονοτονία ως προς τις kWh, μη αρνητικό ποσό, σύνολο ίσο με το άθροισμα των components) και τα tests για τις μέρες αλλαγής ώρας.

  | Περίπτωση | Αναμενόμενο |
  |---|---|
  | 30 kWh × 0,45 με ΦΠΑ 6% | 14,31 € |
  | 30,2 kWh με step 1000 Wh | 31 kWh, 14,79 € |
  | ToU 0,40/0,30, 22:30–23:30 στα 20 kW | 7,00 € καθαρά, 7,42 € με ΦΠΑ |
  | κενός ΦΠΑ | μόνο καθαρό ποσό |
  | "6.0" | ίδιο με 6 |
  | ΦΠΑ 24% σε PARKING | χωρίς σημαία |
  | ΦΠΑ 24% σε ENERGY | σημαία |
  | end 00:00 | ισχύει ως τα μεσάνυχτα |

### Φ3 · Δημόσιο API v1 · 4 ώρες · δυσκολία μέτρια · demo: ναι
- **Περιεχόμενο:**
  - Τα δημόσια endpoints του §2.4.
  - problem+json, ETag και Cache-Control, cursor pagination.
  - Rate limits στο Redis· CORS μόνο για τη δική μας προέλευση.
  - Παραγωγή του TypeScript client από το OpenAPI.
  - Αναζήτηση στα δικά μας δεδομένα με trigram και unaccent, και πίνακα μεταγραφής για greeklish.
  - Η επικοινωνία με honeypot, χρονικό token και συναίνεση.
- **Αρχεία:** `services/api/ilektron_api/routers/*.py`, `problem.py`, `etag.py`, `ratelimit.py`, `apps/web/src/lib/api/schema.d.ts`.
- **Κίνδυνοι:**
  - Το GeoJSON του χάρτη είναι ~1 MB. Το λύνουν συμπαγής μορφή, brotli και ETag.
- **Απόδειξη:** tests API με httpx:
  - το `If-None-Match` δίνει 304·
  - ένα SQL query ανά endpoint, που το μετρά ένα event του SQLAlchemy·
  - σφάλματα με `code`.

### Φ4 · Οχήματα, OSRM και M2 (M3 αν προλάβουμε) · 4 ώρες (+2 για M3) · δυσκολία μέτρια-υψηλή · demo: M2 ναι
- **Οχήματα:** import του Open EV Data στο τελευταίο commit, με την αναφορά που ζητά η άδεια. Τα μοντέλα που λείπουν μπαίνουν στο `vehicles_extra.yaml`, με πηγή ανά γραμμή (απόφαση N7).
- **OSRM:**
  - Το `infra/osrm/prepare.sh` κάνει extract (car), partition και customize, και ξεκινά το `osrm-routed --algorithm mld`.
  - Η προετοιμασία ξεκινά στο παρασκήνιο από την Τετάρτη το βράδυ.
  - Η ημερομηνία του pbf εμφανίζεται ως «δεδομένα δρόμων από …».
- **M2:**
  - Τύπος: `C = €κόστος + VOT × (οδήγηση + αναμονή + φόρτιση) + λ_detour × km + λ_rel × (1 − uptime)`.
  - Ισχύς φόρτισης: `min(curve, socket, OBC για AC)`· οι απώλειες γράφονται ρητά.
  - Αναμονή: 0 όταν η κατάσταση είναι AVAILABLE και φρέσκια.
  - Βάρη ανά οργανισμό· `λ_rel = 0` όσο δεν υπάρχει ιστορικό.
  - Αποκλείονται οι ιδιωτικοί σταθμοί και όσοι είναι σε OUTOFORDER ή INOPERATIVE.
  - Η εξήγηση έρχεται από πρότυπο κειμένου.
- **M3 (αν προλάβουμε):**
  - Ενέργεια: `E = km × (kWh/100 km)/100 × (1 + 15%)`, με soc_min 10%.
  - Σταθμοί κατά μήκος της διαδρομής με `ST_DWithin`.
  - Διαδρομή με πλοίο σταματά στο λιμάνι.
- **Αρχεία:**
  - Domain: `domain/ranking/`, `domain/fit/`.
  - Worker: `worker/vehicles_import.py`.
  - Config: `config/handover_points.yaml`.
  - Endpoints: `POST /api/v1/stations/rank`, `POST /api/v1/handover/plan`, `POST /api/v1/itineraries/fit`.
- **Κίνδυνοι:**
  - Μνήμη και χρόνος για την προετοιμασία του OSRM: εκτίμηση 15–30′ και λίγα GB, «προς επαλήθευση».
  - Ο κατάλογος οχημάτων είναι παγωμένος.
- **Απόδειξη:**
  - Το `curl` στο `localhost:8714/route/v1/driving/…` επιστρέφει διαδρομή.
  - Golden M2: 18′ × 20 €/ώρα = 6,00 €, μείον 4,10 € = 1,90 €.
  - Golden M3: 77 kWh, 17 kWh/100 km, 250 km, 90%→10%· χρειάζεται 48,875 kWh, έχει 61,6 kWh, άρα χωράει.
  - E2E του planner.

### Φ4β · M19 καιρός και θερμοκρασία στον planner · 3 ώρες · δυσκολία μέτρια · demo: όχι (μετά τον planner)

Προστέθηκε στις 24/12/2026. Ξεκινά μόλις το `POST /api/v1/handover/plan` του Φ4 δίνει αποτελέσματα.

- **Γιατί:**
  - Μια κρύα μπαταρία δέχεται λιγότερα kW, και ο πολύ μεγάλος καύσωνας φέρνει επίσης περιορισμό ισχύος από το BMS.
  - Η θέρμανση ή ο κλιματισμός της καμπίνας ανεβάζουν την κατανάλωση.
  - Ο υπεύθυνος του σταθμού ενοικίασης και ο οδηγός πρέπει να το ξέρουν πριν ξεκινήσει η φόρτιση.
- **Πηγή:** MET Norway Locationforecast 2.0, endpoint `compact` (όροι στο §1.6).
  - User-Agent: `ilektron/<version> https://github.com/KonstantinosPapadogiannis/ilektron`, χωρίς προσωπικό email.
  - Η αναφορά «Δεδομένα καιρού: MET Norway», με σύνδεσμο στην άδεια, μπαίνει δίπλα στην ένδειξη και στη σελίδα «Πηγές και άδειες».
- **Πώς δουλεύει:**
  - Πρόγνωση μόνο για τη θέση και την ώρα της φόρτισης που υπολογίζει ο planner. Δεν φέρνουμε καιρό για όλους τους σταθμούς.
  - Οι συντεταγμένες στρογγυλεύονται σε 2 δεκαδικά (~1 km), ώστε κοντινοί σταθμοί να μοιράζονται το ίδιο αίτημα· ποτέ πάνω από 4.
  - Το `altitude` στέλνεται για τα σημεία παράδοσης, από το `altitude_m` του `handover_points.yaml` με πηγή· αλλού παραλείπεται.
  - Cache στο Redis ως το `Expires`· μετά, αίτημα με `If-Modified-Since`. Ποτέ ξανά το ίδιο αίτημα πριν από 3 ώρες.
  - Διαλέγουμε το βήμα της πρόγνωσης που είναι πιο κοντά στην ώρα της φόρτισης. Πέρα από τον ορίζοντα των 9 ημερών δεν δείχνουμε τίποτα.
  - Το πεδίο `weather` της απάντησης: `temp_c`, `at`, `forecast_updated_at`, `band` (cold, mild ή hot), `advice` (κλειδιά i18n), `source`.
- **Στάδιο 1, ποιοτικό (αυτή η φάση):**
  - Η ένδειξη δείχνει θερμοκρασία, ώρα και ώρα έκδοσης της πρόγνωσης.
  - Συμβουλές για κρύο:
    - Βάλτε τον σταθμό στην πλοήγηση, ώστε να ζεσταθεί η μπαταρία πριν φτάσει, αν το μοντέλο το υποστηρίζει.
    - Προθερμάνετε την καμπίνα όσο το αυτοκίνητο είναι στην πρίζα πριν την παράδοση.
  - Για ζέστη, η αντίστοιχη συμβουλή είναι ψύξη της καμπίνας στην πρίζα.
  - Ο χρόνος φόρτισης, το κόστος και η κατανάλωση **δεν αλλάζουν**. Υπάρχει μόνο η σημείωση «με χαμηλή θερμοκρασία η φόρτιση μπορεί να αργήσει».
  - Τα όρια των ζωνών είναι επιλογή προϊόντος, όχι μέτρηση: προτείνονται ≤ 5 °C για κρύο και ≥ 35 °C για ζέστη, στο `config/weather.yaml`. Εγκρίνονται μαζί με το mockup.
- **Στάδιο 2, αριθμητικό (μετά από έρευνα):**
  - Προσαρμογή της κατανάλωσης στο M3, και του χρόνου φόρτισης στο M2 αν υπάρχουν στοιχεία.
  - Συντελεστές μόνο από δημοσιευμένες μελέτες σε πραγματικούς στόλους, με πηγή ανά συντελεστή.
  - Τα αποτελέσματα εμφανίζονται ως εύρος, και κάθε συντελεστής έχει golden test.
  - Αν δεν βρεθούν αξιόπιστα στοιχεία για την ταχύτητα φόρτισης, προσαρμόζεται μόνο η κατανάλωση (§6, σημείο 25).
- **Τι δεν κάνει:**
  - Δεν στέλνει εντολές στο αυτοκίνητο, γιατί δεν υπάρχει σύνδεση telematics.
  - Δεν ισχυρίζεται ανά μοντέλο ότι υποστηρίζει προθέρμανση μπαταρίας: το Open EV Data δεν έχει αυτό το πεδίο (§6, σημείο 26).
- **Αστοχία:**
  - Αν το MET Norway δεν απαντήσει, ή δώσει 429 ή 403, ο planner δουλεύει κανονικά με την ένδειξη «Πρόγνωση καιρού μη διαθέσιμη».
  - Μια παλιά πρόγνωση δεν εμφανίζεται ποτέ ως τρέχουσα.
  - Στην offline λειτουργία χρησιμοποιείται αποθηκευμένη απάντηση με την ένδειξη «δείγμα».
- **UI:**
  - Πρώτα έρευνα: πώς δείχνουν τον καιρό οι planners φόρτισης και οι εφαρμογές πλοήγησης.
  - Μετά mockup της ένδειξης στο slip και στη σελίδα σημείου παράδοσης, για κρύο, ζέστη, κανονική θερμοκρασία και «μη διαθέσιμη».
  - Υλοποίηση μετά την έγκριση. Κείμενα σε el και en στο i18n.
- **Αρχεία:**
  - Client και cache: `ilektron_api/weather/` (client, cache, schemas).
  - Κανόνες: `domain/weather/advice.py`.
  - Config: `config/weather.yaml`.
- **Κίνδυνοι:**
  - Δεν υπάρχει SLA.
  - Η πρόγνωση για την Ελλάδα ανανεώνεται κάθε 6 ώρες.
- **Απόδειξη:**
  - Unit tests: στρογγυλοποίηση συντεταγμένων, σεβασμός του `Expires`, 304 με `If-Modified-Since`, User-Agent, fallback στα 429/403/timeout, επιλογή βήματος και όρια ζωνών.
  - Contract test με αποθηκευμένη απάντηση του `compact`.
  - Screenshots του slip για τις τέσσερις καταστάσεις σε 1440 και 390 px.
  - Το `docs/evidence/phi4b-weather/`.

### Φ5 · Δημόσιο frontend · 9 ώρες · δυσκολία υψηλή · demo: ναι
- **Περιεχόμενο:**
  - **Πρώτα έρευνα** (§9): Zapmap, Chargemap, PlugShare, Electromaps, ABRP, Octopus Electroverse, Google Maps με φίλτρα EV.
    - Γράφεται σύντομη ανάλυση στο `design/research/map-station.md`.
    - Ακολουθούν rendered mockups του χάρτη και της σελίδας σταθμού (1440 και 390 px).
    - Χτίζω μετά την έγκρισή σου.
  - **Αρχική:** ακρίβεια pixel έναντι των `design/reference-*.png`.
    - Ζωντανοί αριθμοί και η υποχρεωτική αναφορά του ΜΥΦΑΗ.
    - Τα κείμενα κατά την απόφαση N4.
  - **Χάρτης:**
    - MapLibre με PMTiles, clustering με supercluster, φίλτρα στο URL.
    - Λίστα ως ισότιμη εναλλακτική, με πλοήγηση από πληκτρολόγιο.
    - Κατάσταση με ηλικία («από 14:32»).
  - **Σελίδα σταθμού:**
    - connectors, κατάσταση και τιμές με ΦΠΑ·
    - breakdown του M1 για μια ενδεικτική συνεδρία·
    - «τιμή μη διαθέσιμη» με σύνδεσμο στον πάροχο, όπου λείπει τιμή·
    - λογότυπο με καταγεγραμμένη προέλευση.
  - **Λοιπές σελίδες:** κατάσταση δεδομένων· πηγές και άδειες.
  - **Κείμενα:** όλα σε i18n. Το αρχείο κειμένων σού δίνεται για έγκριση.
- **Αρχεία:** `apps/web/src/pages/*`, `apps/web/src/features/map/*`, `apps/web/src/styles/tokens.css`, `apps/web/e2e/*`.
- **Κίνδυνοι:**
  - Το στυλ του χάρτη να μη μοιάζει με το mockup (απόφαση 3).
  - Ο χρόνος που θέλει η ακρίβεια pixel.
  - Η CSP του MapLibre.
- **Απόδειξη:**
  - Visual comparison της αρχικής στα 1440 και 390 px έναντι των reference, με τις ρυθμίσεις λήψης του `design/tools/shot2.cjs`.
  - Το axe AA δεν βρίσκει παραβάσεις.
  - LCP < 2,5″ στο τοπικό προφίλ.
  - Screenshots χάρτη και σταθμού.

### Φ6 · Ταυτότητα και λογαριασμός · 3,5 ώρες (+2 για Google) · δυσκολία υψηλή · demo: passkeys ναι
- **Περιεχόμενο:**
  - Mockups για sign-in, sign-up και λογαριασμό, μετά από έρευνα (GitHub, Vercel, 1Password, ρυθμίσεις ασφαλείας Google).
  - **Passkeys** με py_webauthn και @simplewebauthn/browser:
    - conditional UI (`autocomplete="username webauthn"`), RP ID `localhost`, UV preferred·
    - πολλά passkeys ανά χρήστη, με μετονομασία, διαγραφή και ονόματα από το AAGUID.
  - **Επαλήθευση email και ανάκτηση:**
    - Με email link μέσα από το Mailpit· η ανάκτηση οδηγεί σε νέο passkey.
    - Rate limit και ειδοποίηση με email για κάθε νέο passkey.
  - **Google** (αν φτιάξεις τον client· τα βήματα στο `docs/auth-google.md`):
    - OIDC με Authlib, Code + PKCE.
    - Έλεγχοι: iss, aud, exp, nonce, και υποχρεωτικό `email_verified`.
    - Σύνδεση με υπάρχοντα λογαριασμό μόνο με επιβεβαίωση, ενώ ο χρήστης είναι συνδεδεμένος.
  - **Sessions:**
    - Στον server· cookie HttpOnly, SameSite=Lax, `__Host-`.
    - Rotation στο login, idle και absolute timeout.
    - «Αποσύνδεση από όλες τις συσκευές»· CSRF με έλεγχο Origin και token.
    - Audit των γεγονότων auth.
  - **Ελάχιστος λογαριασμός:** passkeys, sessions, εξαγωγή JSON, διαγραφή.
- **Αρχεία:** `services/api/ilektron_api/auth/{webauthn,google,sessions,csrf}.py`, `apps/web/src/features/auth/*`.
- **Κίνδυνοι:** το `__Host-` σε http://localhost (§6). Η εναλλακτική είναι `tls internal` στο Caddy.
- **Απόδειξη:** Playwright:
  - εγγραφή και είσοδος με τον virtual authenticator του Chromium·
  - Google με mock IdP·
  - μετά τη διαγραφή λογαριασμού δεν μένουν γραμμές σε κανέναν πίνακα.

### Φ7 · Cookies, συναίνεση και σελίδες «Σχέδιο» · 2 ώρες · δυσκολία μέτρια · demo: ναι
- **Μητρώο cookies:** το `config/cookies.yaml` (όνομα, σκοπός, κατηγορία, διάρκεια, πάροχος) παράγει τον πίνακα της πολιτικής και τις κατηγορίες του banner.
- **Banner:**
  - Με PMTiles self-hosted και χωρίς analytics υπάρχουν μόνο απαραίτητα cookies, άρα δεν εμφανίζεται banner. Η σελίδα ρυθμίσεων τα παρουσιάζει.
  - Αν επιλεγεί η Stadia, προστίθεται η κατηγορία «Εξωτερικός χάρτης», με placeholder που φορτώνει τον χάρτη μόνο μετά τη συναίνεση.
  - Τότε το «Αποδοχή» και το «Απόρριψη» είναι ισότιμα, κανένα κουτί δεν είναι προεπιλεγμένο και η ανάκληση γίνεται από τις «Ρυθμίσεις cookies» στο footer.
- **Συναίνεση:**
  - Αποθηκεύεται στον server, με έκδοση πολιτικής.
  - Ζητείται ξανά όταν αλλάξει η πολιτική.
- **Δεδομένα συσκευής:** geolocation μόνο μετά από ενέργεια του χρήστη, στρογγυλεμένη στα logs. Μικρόφωνο εκτός demo.
- **Νομικές σελίδες:** φορτώνουν τα `docs/legal/drafts/*.md` με έκδοση, ημερομηνία και ένδειξη «Σχέδιο».
- **Απόδειξη:** Playwright:
  - καμία αίτηση προς τρίτο host πριν από συναίνεση (interception σε όλα τα requests)·
  - αν υπάρχει προαιρετική κατηγορία: αποδοχή, απόρριψη, ανάκληση.

### Φ8 · Γνώση: corpus P0, retrieval, golden set, eval · 9 ώρες · δυσκολία υψηλή · demo: ναι (κέντρο)
- **Προϋπόθεση:** cold-start του ip-legal και `oss-review` για τις άδειες των πηγών.
- **Ingest των 12 εγγράφων P0** (rag-corpus §4):
  - EUR-Lex σε Formex/XHTML, ελληνικά με παράλληλο αγγλικό.
  - ΦΕΚ σε PDF με pdfplumber· fallback σε Tesseract `ell`. Ο parser αναγνωρίζει «Άρθρο N», «παρ.», «περ.».
  - Διαύγεια μέσω του OpenData API· σελίδες ΑΠΔΠΧ και ΑΑΔΕ.
  - Το ενοποιημένο άρθρο 12 του ν. 4936/2022 με το άρθρο 67 του ν. 5290/2026 φέρει την ένδειξη «ενοποίηση Ilektron, όχι επίσημη».
- **Chunking** (rag-corpus §5):
  - Μονάδες: νόμοι ανά άρθρο, εγκύκλιοι ανά ενότητα, ορισμοί ένας ανά chunk· οι αιτιολογικές σκέψεις παίρνουν μικρότερο βάρος.
  - Small-to-big· φίλτρο `as_of`.
  - Καταργημένο κείμενο δεν επιστρέφεται ποτέ ως ισχύον.
- **Retrieval:**
  - BGE-M3 int8 (pgvector HNSW) και ελληνικό FTS.
  - RRF k=60 σε 20 υποψήφια· ο bge-reranker-v2-m3 κρατά τα 5 πρώτα.
  - Abstention με κατώφλι που βαθμονομείται στο dev split.
  - Τα ONNX αντιγράφονται από το ErgoHub (μόνο ανάγνωση) με έλεγχο sha256 από το `models.lock`· αλλιώς τα κατεβάζουμε.
- **Golden set:**
  - ≥150 ερωτήσεις EL/EN από τα 21 seeds, μαζί με τις παγίδες #3, #5, #11, #13 και #14.
  - Split dev/test περίπου 100/50· το test κλειδώνει.
  - Τις ερωτήσεις τις γράφω εγώ από τις πηγές, μέσα στο session, χωρίς κλήσεις API. Εσύ ελέγχεις ένα δείγμα 20.
- **Eval:**
  - **Μετρικές retrieval:** Recall@5, MRR, nDCG@10, abstention, false abstention, latency p50/p95. Τρέχουν δωρεάν και στο CI.
  - **Μετρικές παραγωγής απάντησης** (μετά το Φ10): faithfulness με ελέγχους citation και LLM judge σε υποσύνολο, σωστή κλήση tool, κόστος ανά ερώτηση.
  - Τα αποτελέσματα γράφονται στα `eval_runs` και `eval_results` και βγαίνει αναφορά.
- **Τεκμηρίωση της βελτίωσης:** ablation στο ίδιο test split, με bootstrap 95% CI.
  - Σειρά: μόνο dense → μόνο FTS → hybrid RRF → με reranker → chunking ανά άρθρο με breadcrumb → small-to-big.
  - Σημεία αναφοράς: ErgoHub 0,631 / 0,689 / 0,608, με τη σημείωση για το άλλο corpus.
  - Στόχοι στο test split, που θα αναφερθούν όπως κι αν βγουν:

    | Μετρική | Στόχος |
    |---|---|
    | Recall@5 | ≥ 0,80 |
    | Σωστή abstention σε ερωτήσεις χωρίς απάντηση | ≥ 0,90 |
    | False abstention | ≤ 0,05 |

- **Αρχεία:**
  - Ingest: `services/knowledge/ilektron_kb/ingest/{eurlex,fek_pdf,diavgeia,html}.py`.
  - Chunking και retrieval: `chunking/legal.py`, `retrieve/hybrid.py`, `rerank.py`, `abstain.py`.
  - Eval: `eval/run.py`, `eval/golden/{dev,test}.jsonl`.
  - Πηγές: `corpus/manifest.yaml`.
- **Κίνδυνοι:**
  - Ποιότητα των PDF του ΦΕΚ και OCR.
  - Χρόνος για τις ετικέτες του golden set.
  - Ποιότητα του ελληνικού stemmer της Postgres· την κρίνει το eval.
  - Latency του reranker σε CPU.
- **Απόδειξη:** το `make eval` τυπώνει πίνακα και γράφει γραμμή στο `eval_runs`. Το CI αποτυγχάνει όταν το Recall@5 πέσει πάνω από 2 μονάδες.

### Φ9 · MCP server · 4 ώρες · δυσκολία μέτρια · demo: ναι (κέντρο)
- **Περιεχόμενο:**
  - Τα tools και τα resources του §2.5.
  - Personal tokens: hash, scopes, ανάκληση.
  - Κάρτα επιβεβαίωσης για τα write tools, με λήξη 15′ και `confirm_action`.
  - Audit σε κάθε κλήση.
  - Οδηγίες σύνδεσης στο `docs/mcp.md`.
- **Αρχεία:** `services/mcp/ilektron_mcp/{server,auth,audit}.py`, `tools/*.py`, `resources/*.py`.
- **Κίνδυνοι:** η υποστήριξη remote MCP με header στο Claude Desktop (§6).
- **Απόδειξη:**
  - Το MCP Inspector δείχνει τα tools.
  - Περνούν τα pytest με τον client του SDK, ένα ανά tool.
  - Σε session του Claude Code, η κλήση `estimate_session_cost` δίνει το ίδιο ποσό με το UI.

### Φ10 · Assistant · 7 ώρες · δυσκολία υψηλή · demo: ναι (κέντρο)
- **Προϋποθέσεις:**
  - cold-start του ai-governance-legal·
  - κλειδί Anthropic στο env, μόνο μετά από ρητή έγκριση της χρέωσης.
- **Modules** με τη διάταξη του ErgoHub:
  - **agent:** βρόχος εργαλείων, ως 6 γύροι ανά ερώτηση.
  - **mcp_client:** συνδέεται στον δικό μας server, εκ μέρους του χρήστη.
  - **citations:** κάθε κανονιστικός ισχυρισμός έχει citation σε chunk που ανακτήθηκε· κάθε αριθμός της απάντησης υπάρχει σε έξοδο tool.
  - **scope:** router με Haiku.
  - **limits:** όρια σε $ ανά ανώνυμο, ανά χρήστη και συνολικά, και προϋπολογισμός tokens ανά συνομιλία.
  - **history, streaming (SSE), language:** η απάντηση στη γλώσσα του χρήστη.
  - **memory:** μόνο με συναίνεση.
  - **policy:**
    - Το κείμενο που ανακτάται είναι δεδομένα, όχι οδηγίες.
    - Το μοντέλο δεν υπολογίζει.
    - Abstention με «δεν έχω επαρκή στοιχεία» και σύνδεσμο στην πηγή.
- **Prompt caching** στο system prompt και στα tools.
- **Νομικές και φορολογικές απαντήσεις:** κλείνουν με «Πληροφοριακή απάντηση, δεν αποτελεί νομική ή φορολογική συμβουλή.»
- **UI:**
  - Ορατή ένδειξη ότι ο χρήστης μιλά με σύστημα AI (άρθρο 50) και σύνδεσμος στο «Πώς δουλεύει το AI».
  - Mockup του widget και της σελίδας μετά από έρευνα (Perplexity, Claude.ai, Intercom Fin).
- **Καταγραφή ανά μήνυμα:** tokens (input, output, cache), κόστος, latency, μοντέλο.
- **Offline demo:** καταγραφή πραγματικών streams για το `demo-offline`, με ορατή ένδειξη «Απάντηση από καταγραφή».
- **Αρχεία:** `services/api/ilektron_api/assistant/{agent,mcp_client,citations,scope,limits,history,memory,streaming,language,policy}.py`, `apps/web/src/features/assistant/*`.
- **Κίνδυνοι:**
  - Latency με 2–3 γύρους εργαλείων.
  - Κόστος, που το ελέγχουν τα όρια.
  - Prompt injection.
- **Απόδειξη:**
  - Οι 9 ερωτήσεις του PROMPT-plan τρέχουν ως E2E με αναμενόμενα tools και αριθμούς: 3 για την ερώτηση 6, 37,72 € για την ερώτηση 7.
  - Περνά η σουίτα injection: εντολές μέσα σε chunk ή σε έξοδο tool δεν εκτελούνται· προσπάθεια πρόσβασης σε άλλο οργανισμό κόβεται στο API.
  - Το κόστος ανά ερώτηση φαίνεται στα logs και στο `/admin/ai-cost`.

### Φ11 · M4 εκκαθάριση και M7 ποσόστωση · 5 ώρες · δυσκολία μέτρια · demo: ναι
- **Προϋπόθεση:** cold-start του product-legal και `is-this-a-problem` για τα κείμενα της εκκαθάρισης.
- **policy_rules:** seed από YAML, με legal_basis και kb_chunk_id.
- **M4, εκκαθάριση:**
  - Τύπος: αν `soc_return ≥ target − tolerance`, τότε 0. Αλλιώς `kwh = usable × (target − soc_return)/100/η` και `fee = min(kwh × price + service_fee, cap)`.
  - Εφαρμόζεται η πολιτική που ίσχυε στην παραλαβή.
  - Ποτέ αυτόματη χρέωση. Το `POST /settlements` καταγράφει αποδοχή, τροποποίηση με λόγο ή ακύρωση.
- **M7, ποσόστωση:**
  - Τύπος: `required = ceil(0,25 × N)` (ερμηνεία, ADR 0009).
  - Μετρούν τα BEV και τα PHEV ως 50 g, και οι μισθώσεις ≥12 μηνών από 1/1/2026.
  - Το κατώφλι ≥4 είναι unverified. Το πρόστιμο είναι 10.000 €.
  - Ετικέτα: «Υπολογισμός για ενημέρωση· προς έλεγχο από λογιστή ή δικηγόρο.»
  - Import στόλου από CSV, με πραγματικά μοντέλα και `is_scenario=true`.
- **UI:** σελίδες ποσόστωσης και επιστροφών με την ένδειξη «Σενάριο επίδειξης», μετά από mockup.
- **Αρχεία:** `domain/settlement/`, `domain/quota/`, `config/policy_rules/*.yaml`, `apps/web/src/pages/org/*`.
- **Κίνδυνοι:** η ερμηνεία του νόμου (ceil, κατώφλι). Αντιμετώπιση: ετικέτες και `unverified` στους κανόνες.
- **Απόδειξη:** golden tests και E2E της ροής επιστροφής.

  | M4: επιστροφή (77 kWh, στόχος 80, ανοχή 5, η 0,9, 0,59 €/kWh, fee 15 €) | Αναμενόμενο |
  |---|---|
  | 35% | 37,72 € |
  | 76% | 0 |
  | 74% | 18,03 € |
  | 20% με cap 40 | 40,00 € |
  | πολιτική εκτός ισχύος | problem+json |

  | M7: περίπτωση | Αναμενόμενο |
  |---|---|
  | N=12 | 3 |
  | N=4 | 1 |
  | N=5 | 2 |
  | N=3 | εκτός πεδίου, «προς επαλήθευση» |
  | μίσθωση 11 μηνών | δεν μετρά |
  | PHEV 51 g | δεν μετρά |
  | μίσθωση του 2025 | δεν μετρά |

### Φ12 · Σταθεροποίηση και πρόβα · 4 ώρες · δυσκολία μέτρια · demo: ναι
- **Offline λειτουργία:** το `make demo-offline` (`DEMO_OFFLINE=1`) χρησιμοποιεί:
  - στιγμιότυπο ΜΥΦΑΗ με ημερομηνία, που το UI δείχνει·
  - τοπικά ONNX και τοπικό OSRM·
  - καταγεγραμμένες απαντήσεις LLM, με ετικέτα.
- **Έλεγχοι:** πλήρες Playwright, axe, visual, web vitals (LCP, CLS, INP), headers ασφαλείας, gitleaks.
- **Νομικά:** το `launch-review` του product-legal πριν από το demo.
- **Πρόβες:** δύο με χρονόμετρο και μία εγγραφή οθόνης ως εφεδρεία.
- **Απόδειξη:** αναφορά tests, screenshots και το αρχείο της εγγραφής.

### Σύνολο, ημερολόγιο και γραμμή demo

| Σύνολο | Ώρες |
|---|---|
| Γραμμή demo (Φ0–Φ12) | ~66,5 |
| Με όσα μπαίνουν αν προλάβουμε (M3, Google, σελίδες οχημάτων και δικτύων, admin) | ~74,5 |
| Διαθέσιμες ως την Κυριακή, αν δουλέψουμε πολλές ώρες | ~53 |

| Μέρα | Εγώ | Εσύ | Σημείο ελέγχου |
|---|---|---|---|
| Τετ 16/12, απόγευμα | commit του πλάνου· Φ0· ξεκινούν στο παρασκήνιο το OSRM και το extract PMTiles· αρχή του Φ1 | αποφάσεις 1–4, 12, N1, N2, N5, N8 | το `make dev` περνά |
| Πέμ 17/12 | τέλος του Φ1 (ο collector τρέχει συνεχώς από εδώ)· Φ2· Φ3· έρευνα και mockups χάρτη και σελίδας σταθμού· λήψη του corpus P0 | cold-start privacy-legal και ip-legal· έγκριση mockups ως το βράδυ· απόφαση 7 και στοιχεία υπευθύνου επεξεργασίας | goldens M1, το `sync_runs` γεμίζει |
| Παρ 18/12 | Φ5· Φ4 (M2 και planner)· Φ8 (ingest, retrieval, golden)· mockups assistant, sign-in, επιστροφών και ποσόστωσης | cold-start ai-governance-legal· έγκριση χρέωσης και κλειδί Anthropic στο env· έλεγχος 20 golden· έγκριση mockups | χάρτης με ζωντανά δεδομένα· πρώτο `make eval` |
| Σαβ 19/12 | ablations του Φ8· Φ9· Φ10· Φ11 | cold-start product-legal και commercial-legal | οι 9 ερωτήσεις περνούν ως E2E |
| Κυρ 20/12 | Φ6 (passkeys)· Φ7· Φ12 | launch review· πρόβα στις 18:00· εγγραφή εφεδρείας | demo online και offline, αναφορά tests |

**Γραμμή demo:**

| Μέσα | Αν προλάβουμε | Μετά το demo |
|---|---|---|
| M5 από την πρώτη μέρα, M1, M2 απλό, M4, M7 βασικό, RAG με eval και ablation, MCP, assistant με citations και όρια κόστους, αρχική, χάρτης, σελίδα σταθμού, passkeys, σελίδες «Σχέδιο», offline λειτουργία | M3· Google· πλήρης σελίδα planner· σελίδες οχημάτων και δικτύων· σελίδες admin | φωνή· M6, M8, M9, M11, M12, M13 πλήρες· M19 καιρός (Φ4β)· σελίδες οργανισμού πέρα από ποσόστωση και επιστροφές· OAuth 2.1 στο MCP· Photon· online |

**Σειρά περικοπών**, αν την Παρασκευή το βράδυ είμαστε πίσω:
1. Οι σελίδες οχημάτων, δικτύων και ο πλήρης planner περιορίζονται σε ό,τι χρειάζεται η αρχική.
2. Οι σελίδες admin αντικαθίστανται από αναφορές HTML του `make eval`.
3. Το ιστορικό σταθμού αφαιρείται.
4. Τα passkeys αντικαθίστανται από είσοδο με email link μέσα από το Mailpit.

Δεν κόβονται ποτέ: M5, M1, M4, M7 με τα goldens τους, RAG με eval, MCP, assistant με citations και όρια κόστους, offline λειτουργία.

---

## 4. Αποφάσεις για σένα

| # | Απόφαση | Πρόταση | Κόστος / επίπτωση | Ως πότε |
|---|---|---|---|---|
| 1 | Νέο monorepo ή παλιό repo | Νέο monorepo σε αυτό το repo (έχει ήδη 2 commits). Από το παλιό περνούν μόνο όσα λέει το §1.3, με tests. | 0 | σήμερα |
| 2 | MongoDB ή PostgreSQL/PostGIS/pgvector | PostgreSQL 16 με PostGIS και pgvector. Ένα σύστημα καλύπτει geo (`ST_DWithin` για το M3), vectors, FTS, transactions (atomic swap), partitions (`status_events`) και `NUMERIC`. Το `ilektron-mongo` μένει όπως είναι. | 0 | σήμερα |
| 3 | Tiles και βιβλιοθήκη χάρτη | MapLibre GL με PMTiles self-hosted (extract Ελλάδας από το build του Protomaps), εφόσον περάσει τη σύγκριση με το mockup. Αλλιώς Stadia alidade_smooth στα EU endpoints, πίσω από συναίνεση. Όχι Leaflet. Με PMTiles δεν υπάρχει τρίτος, άρα ούτε banner για τον χάρτη. | PMTiles: 0 €, δίσκος «προς επαλήθευση». Stadia: δωρεάν μόνο για μη εμπορική χρήση, μετά από $20/μήνα. | Πέμ πρωί |
| 4 | Routing και geocoding | OSRM self-hosted (brief §13.1). Geocoding μόνο στα δικά μας δεδομένα (σταθμοί, διευθύνσεις, πόλεις, σημεία παράδοσης) με Postgres FTS και trigram· Photon στο P1. | 0 €· λίγα GB RAM στην προετοιμασία | σήμερα |
| 5 | Όριο κόστους Anthropic και μοντέλα | **Μοντέλα:**<br>• Sonnet 5 (`claude-sonnet-5`) για τον assistant.<br>• Haiku 4.5 (`claude-haiku-4-5-20251001`) για router και judge.<br>• Αν το `GET /v1/models` (δωρεάν) επιβεβαιώσει Sonnet 5.5 ή Haiku 5.5, δοκιμάζονται στο eval πριν από οποιαδήποτε αλλαγή.<br>**Όρια:**<br>• $10/μέρα συνολικά, $1/μέρα ανά χρήστη, $0,20/μέρα ανά ανώνυμο.<br>• Ως 6 γύροι tools ανά ερώτηση.<br>• Το eval τρέχει με δικό του `--max-usd`.<br>• Όριο στο console: $50/μήνα.<br>**Αγορά credits:** προτείνω $40. | Εκτίμηση $0,02–0,05 ανά ερώτηση· ~$25–35 συνολικά ως το demo (ανάπτυξη, 3 πλήρη eval, με Batch όπου γίνεται, πρόβες). Η χρέωση γίνεται μόνο με δική σου ρητή έγκριση. | Παρ πρωί |
| 6 | ElevenLabs: πλάνο και όριο | Εκτός demo. Η φωνή μπαίνει στο P1, μετά τις 21/12: restricted key με όριο credits και το μικρότερο πλάνο που καλύπτει STT και TTS. | 0 ως το demo | μετά το demo |
| 7 | Διατήρηση δεδομένων και υπεύθυνος επεξεργασίας | **Διάρκειες διατήρησης:**<br>• Συνομιλίες: 90 μέρες.<br>• Ενέργειες του assistant: 365 μέρες.<br>• Μηνύματα επικοινωνίας: 12 μήνες.<br>• Logs auth: 12 μήνες.<br>• Logs server: 30 μέρες.<br>• Αποδείξεις συναίνεσης: όσο ισχύει η συναίνεση και 3 χρόνια μετά (το κρίνει το privacy-legal).<br>• Λογαριασμός: ως τη διαγραφή.<br>Ένα job καθαρισμού εφαρμόζει τις διάρκειες.<br>**Υπεύθυνος επεξεργασίας:** όνομα, email και διεύθυνση τα δίνεις εσύ. Ως τότε μένει placeholder και ανοιχτό ερώτημα. | Μικρό | Πέμ, πριν από το cold-start του privacy-legal |
| 8 | Online: πότε και πού | Μένουμε στο localhost ως μετά τη συνέντευξη. Μετά, host στην ΕΕ και domain, με ξεχωριστή πρόταση κόστους. | 0 τώρα | μετά το demo |
| 9 | Legal plugins | Τα 6 του claude-for-legal είναι εγκατεστημένα. Το `legal@knowledge-work-plugins` λείπει· χρειάζεται μόνο για τα `/triage-nda` (NDA πιλοτικού) και `/vendor-check`, άρα μετά το demo. Τις εντολές τις τρέχεις εσύ: `claude plugin marketplace add anthropics/knowledge-work-plugins` και `claude plugin install legal@knowledge-work-plugins`. | 0 | μετά το demo |
| 10 | Οικονομικές υποθέσεις του business | Μένουν υποθέσεις low/base/high, με τον τύπο `V_settle = R × s × (E × m + f)` → 2.300 / 12.000 / 42.600 €. Εμφανίζονται μόνο στην παρουσίαση ως σενάριο, όχι μέσα στο προϊόν. | 0 | Κυρ |
| 11 | Modules στο demo | M1 πλήρες, M2 απλό, M4 με χειροκίνητο SoC, M5 από την πρώτη μέρα, M7 βασικό ως «Σενάριο επίδειξης», M3 αν προλάβουμε. Τα P1 και P2 μένουν έξω. | — | σήμερα |
| 12 | Διατήρηση `status_events` | 13 μήνες ακατέργαστα, για σύγκριση ίδιου μήνα στο M6. Μετά κρατάμε μόνο μηνιαία aggregates· οι μηνιαίες partitions σβήνονται με job. Τον όγκο τον μετράμε την πρώτη μέρα. | δίσκος, μικρό | σήμερα |
| N1 | Κανόνας stale | **(α)** Αν καμία EVSE ενός operator δεν αλλάξει για >2 ώρες μέσα στο 07:00–23:00, όλες του δείχνουν «χωρίς πρόσφατη ενημέρωση». Τη νύχτα, μετά τις 23:00 και πριν τις 07:00, μένει «χωρίς πρόσφατη ενημέρωση» ο operator που δεν έχει αλλάξει ποτέ ή που άλλαξε τελευταία φορά πριν τις 21:00, δύο ώρες πριν από την πιο πρόσφατη 23:00 (διευκρίνιση 25/12/2026, ADR 0031).<br>**(β)** Δίπλα σε κάθε κατάσταση υπάρχει πάντα «από <ώρα>».<br>**(γ)** Το φίλτρο «διαθέσιμο τώρα» και το M2 δέχονται μόνο φρέσκο feed.<br>Τα όρια επανεξετάζονται μετά από 24 ώρες συλλογής. | — | σήμερα |
| N2 | Συχνότητα polling | 5′ με conditional GET. Σέβεται το `max-age=300`· ένα 304 δεν κοστίζει σχεδόν τίποτα· το KPI φρεσκάδας (<15′) θέλει περιθώριο. | αμελητέο | σήμερα |
| N3 | Τιμολόγια DEI Blue χωρίς διάκριση (683 connectors) | Εύρος «από–έως», με τη σημείωση «δύο τιμολόγια χωρίς διάκριση στα δεδομένα» και σύνδεσμο στον πάροχο. Το M1 υπολογίζει και τα δύο. | — | Πέμ |
| N4 | Κείμενα του mockup για το OSM | Ζωντανός αριθμός από τον ΜΥΦΑΗ και η υποχρεωτική αναφορά του. Τα νέα κείμενα στο i18n για έγκριση. | — | Πέμ |
| N5 | Styling | CSS Modules με `tokens.css`, όχι Tailwind. Το mockup είναι χειρόγραφο CSS· η αντιστοίχιση 1:1 δίνει ακρίβεια pixel στα 1440 και 390 px. | — | σήμερα |
| N6 | Operators που είναι φυσικά πρόσωπα | Δεν εμφανίζεται το όνομα· γράφεται «Ανεξάρτητος φορέας λειτουργίας». Η λίστα ελέγχεται με το χέρι στο `brands.yaml`. | — | Πέμ |
| N7 | Open EV Data παγωμένο από 4/5/2025 | Χρήση όπως είναι, με ένδειξη «κατάλογος οχημάτων έως 05/2025». Μοντέλα που λείπουν μπαίνουν στο `vehicles_extra.yaml`, με URL επίσημου φυλλαδίου ανά γραμμή. | — | Παρ |
| N8 | Μπλοκ ports | Όπως στο §1.5. | — | σήμερα |
| N9 | Αριθμός στην ιστορία §15 | Το «4.394» αντικαθίσταται από τον αριθμό της ημέρας στο `/api/v1/meta` (σήμερα 4.358 δημοσιευμένες τοποθεσίες). | — | Κυρ |
| N10 | Auth του MCP | Personal access token ανά χρήστη για το demo· OAuth 2.1 κατά το MCP spec στο P1. Το OAuth 2.1 με dynamic client registration θέλει περίπου μία μέρα. | — | Σαβ |
| N11 | Ασυμφωνία ΦΠΑ στα νησιά | Ο σταθμός δείχνει τον ΦΠΑ «όπως δηλώνεται από τον πάροχο».<br>Η ασυμφωνία:<br>• καταγράφεται στο `data_quality_issues`·<br>• φαίνεται στη σελίδα κατάστασης δεδομένων, χωρίς να κατηγορούμε πάροχο.<br>Ο assistant απαντά με τα δεδομένα και με τον κανόνα, με citation. | — | Σαβ |

---

## 5. Σενάριο demo 5 λεπτών

| Χρόνος | Οθόνη | Τι λέγεται | Τι αποδεικνύει |
|---|---|---|---|
| 0:00–0:35 | Αρχική, ζωντανή | Οι γραμμές 1–3 της ιστορίας: ποσόστωση 25% με πρόστιμο 10.000 €· τα PHEV ακριβαίνουν από 1/1/2027· άρα περισσότερα BEV και περισσότερη τριβή στην επιστροφή. | Πρόβλημα και πελάτης |
| 0:35–1:20 | Χάρτης → σταθμός στη Λέσβο | Ο ζωντανός αριθμός του ΜΥΦΑΗ· κατάσταση με ηλικία· «συλλογή από 17/12»· τιμή με ΦΠΑ από το M1· η ασυμφωνία 4% και 6% ανάμεσα στους παρόχους. | Πραγματικά δεδομένα και σεβασμός στην ποιότητά τους |
| 1:20–2:10 | Assistant, ερώτηση 6 (12 εταιρικά με leasing) | Καλεί το `quota_status`, απαντά 3, με citation στο άρθρο 12 του ν. 4936/2022 και την ετικέτα «προς έλεγχο από λογιστή ή δικηγόρο». | Tool use, citations, «το LLM δεν υπολογίζει» |
| 2:10–3:00 | Assistant ή σελίδα επιστροφής, ερώτηση 7 (35% αντί για 80%) | Το `quote_settlement` δίνει 37,72 €, με την έκδοση της πολιτικής που ίσχυε στην παραλαβή. Ακολουθούν η κάρτα επιβεβαίωσης και η φράση «προσφορά, όχι χρέωση». | Ντετερμινιστικός κώδικας με goldens· άνθρωπος στην απόφαση |
| 3:00–3:40 | Claude Code στο τερματικό | Το ίδιο MCP: `estimate_session_cost` για τον ίδιο σταθμό, το ίδιο ποσό με το UI, και η γραμμή στο `audit_log`. | Ένα σύνολο tools για UI και εξωτερικούς agents |
| 3:40–4:30 | Αναφορά eval | Recall@5, MRR και nDCG στο κλειδωμένο test split· ablation· abstention στις παγίδες (π.χ. το άρθρο 21 που δεν ψηφίστηκε)· κόστος ανά ερώτηση και όρια. | Ποιότητα με τεκμήρια, έλεγχος κόστους |
| 4:30–5:00 | Αρχική | Γραμμή 5: «Το LLM συντονίζει· οι αριθμοί βγαίνουν από κώδικα με tests και οι κανόνες από πηγές με citation.» | Κλείσιμο |

**Για τις ερωτήσεις μετά το demo** είναι έτοιμες:
- Ερώτηση 1: αεροδρόμιο, CCS >100 kW, <0,50 €/kWh.
- Ερώτηση 2: ID.4 από 20% σε 80%.
- Ερώτηση 3: AFIR άρθρο 5, με citation.
- Ερώτηση 4: παροχή σε είδος. Η απάντηση αναφέρει την απαλλαγή για BEV και για PHEV ως 50 g με τιμή ως 40.000 €, και ότι το άρθρο 21 δεν ψηφίστηκε.
- Ερώτηση 5: επιδότηση με leasing (παγίδα).
- Ερώτηση 8: ν. 5313/2026, άρθρο 10.
- Ερώτηση 9: ΦΠΑ στη Λέσβο, με τα δεδομένα και τον κανόνα.

**Εφεδρεία:**
- Το `make demo-offline` τρέχει με:
  - στιγμιότυπο ΜΥΦΑΗ με ημερομηνία, που το UI δείχνει·
  - τοπικά μοντέλα και τοπικό OSRM·
  - καταγεγραμμένες απαντήσεις LLM, με ορατή ετικέτα.
- Υπάρχει και εγγραφή οθόνης ολόκληρου του demo.

---

## 6. Προς επαλήθευση

Δεν μπόρεσα να τα επαληθεύσω. Κάθε σημείο έχει την ένδειξη «προς επαλήθευση», μαζί με τον τρόπο και τη στιγμή του ελέγχου.

**Δεδομένα**
1. Η σημασία του `last_updated` στον ΜΥΦΑΗ: αλλάζει μόνο σε αλλαγή κατάστασης ή και σε heartbeat; «προς επαλήθευση». Θα φανεί από 24 ώρες συλλογής.
2. Ποια νησιά έχουν μειωμένο ΦΠΑ το 2026 (Λήμνος, Χάλκη;) και ποιος συντελεστής ισχύει στη φόρτιση. «προς επαλήθευση», από το corpus P0 (ΑΑΔΕ), πριν απαντήσει ο assistant στην ερώτηση 9.
3. Αν τα `capabilities` του ΜΥΦΑΗ δηλώνουν πληρωμή με κάρτα, για το φίλτρο AFIR. «προς επαλήθευση», στο Φ1.
4. Η ερμηνεία των τιμολογίων έναντι 2–3 επίσημων τιμοκαταλόγων. «προς επαλήθευση», στο Φ2.
5. Το μέγεθος του extract PMTiles για την Ελλάδα και πόσο μοιάζει το στυλ με το mockup. «προς επαλήθευση», στο Φ5.
6. Μνήμη και χρόνος προετοιμασίας του OSRM για την Ελλάδα. «προς επαλήθευση», την Τετάρτη το βράδυ.
7. Διαθέσιμο extract Ελλάδας για το Photon. «προς επαλήθευση», στο P1.

**Νομικά και κανονιστικά**
8. Το κατώφλι των ≥4 οχημάτων στην ποσόστωση και η περίπτωση N=3. «προς επαλήθευση».
9. Η ερμηνεία `ceil` στο 25%. «προς επαλήθευση», με λογιστή ή δικηγόρο.
10. Το πεδίο του άρθρου 50 και του 2026/1744 για τον assistant και τη φωνή, και αν ισχύει η σήμανση συνθετικού ήχου του 50(2). «προς επαλήθευση».
11. Οι ακριβείς αριθμοί των εγγράφων ΑΠΔΠΧ και ΑΑΔΕ του corpus P0. «προς επαλήθευση».
12. Διαθεσιμότητα και όροι χρήσης του kodiko.gov.gr. «προς επαλήθευση».
13. Η άδεια του OCPI (CC BY-ND) για ingest. «προς επαλήθευση» με το `/ip-legal:oss-review`· ως τότε μόνο σύνδεσμος.
14. Οι άδειες του basemap Protomaps (δεδομένα OSM με ODbL, assets στυλ) και της λίστας AAGUID των passkeys. «προς επαλήθευση».
15. Η εξαίρεση των πολύ μικρών επιχειρήσεων από την προσβασιμότητα (2019/882, άρθρο 4(5)). «προς επαλήθευση».
16. Οι κανόνες χρήσης του λογοτύπου FIDO/passkey και του branding του Google Sign-In. «προς επαλήθευση».

**Υπηρεσίες και κόστη**
17. Τα IDs του Sonnet 5.5 και του Haiku 5.5, και αν το `claude-sonnet-5-5` του ErgoHub είναι έγκυρο. «προς επαλήθευση», με το `GET /v1/models`.
18. Anthropic: διατήρηση δεδομένων, χρήση για εκπαίδευση, DPA, διαβιβάσεις εκτός ΕΟΧ (SCCs/DPF). Δεν βρέθηκε επιλογή inference μόνο στην ΕΕ. «προς επαλήθευση».
19. ElevenLabs: τιμές, όροι, διατήρηση, DPA, και single-use token για realtime STT από τον browser. «προς επαλήθευση».
20. Stadia: διάρκεια διατήρησης της IP, αν τη χρησιμοποιήσουμε. «προς επαλήθευση».
21. Το πραγματικό κόστος ανά ερώτηση. «προς επαλήθευση»· μετριέται στο Φ10.

**Τεχνικά**
22. Cookies `__Host-` σε http://localhost. «προς επαλήθευση» με Playwright· η εναλλακτική είναι `tls internal` στο Caddy.
23. Σύνδεση του Claude Desktop σε remote MCP με Bearer header μέσα από το `mcp-remote`. «προς επαλήθευση».
24. Η ποιότητα του ελληνικού stemmer της Postgres για το FTS. «προς επαλήθευση»· την κρίνει το ablation.

**Καιρός (M19)**
25. Αν υπάρχουν δημοσιευμένα, αξιόπιστα στοιχεία για το πώς η θερμοκρασία αλλάζει την ταχύτητα φόρτισης DC, και όχι μόνο την αυτονομία. «προς επαλήθευση», με έρευνα πριν από το στάδιο 2 του Φ4β.
26. Ποια μοντέλα υποστηρίζουν προθέρμανση μπαταρίας από την πλοήγηση· το Open EV Data δεν το καταγράφει. «προς επαλήθευση»· ως τότε η συμβουλή λέει «αν το μοντέλο το υποστηρίζει».
27. Τα ονόματα των πεδίων της απάντησης του `compact`. **Επαληθεύτηκε 24/12/2026** (ADR 0029): `properties.meta.updated_at` και `properties.timeseries[].data.instant.details.air_temperature`· 89 βήματα, ωριαία και μετά ανά 6 ώρες.

**Επαληθεύτηκε σήμερα:**
- Οι χρονοσφραγίδες του ΜΥΦΑΗ είναι UTC (§1.1).
- Τον ΦΠΑ 4% τον δηλώνει μόνο η DEI Blue, σε 40 τοποθεσίες (§1.1).
- Το baseline του ErgoHub ανά worktree (§1.4).

---

## 7. Πώς το πλάνο υλοποιεί το brief/business.md

### 7.1 Personas → ροές και σελίδες

| Persona | Ροή | Σελίδες και tools | Μετρική | Στο demo |
|---|---|---|---|---|
| Πράκτορας σταθμού (ενοικίαση) | Στην επιστροφή: SoC → προσφορά εκκαθάρισης → αποδοχή ή τροποποίηση με λόγο | `/org/:org/returns`, assistant, `quote_settlement` (M4)· πίνακας ετοιμότητας M9 στο P1 | Διαφωνίες ανά 100 επιστροφές | ναι |
| Ops σταθμού | Πού και πότε φορτίζει το όχημα πριν από την παράδοση | Planner, σημείο παράδοσης, χάρτης (M2, M1) | Χρόνος ως «έτοιμο» (M9, P1) | M2 απλό |
| Πελάτης εξωτερικού (EN) | Φόρτιση κοντά στο σημείο επιστροφής, με κάρτα | Αγγλικές σελίδες σταθμού, φίλτρο AFIR (ανάλογα με τα δεδομένα, §6), assistant στα αγγλικά | Κλήσεις για φόρτιση ανά 100 ενοικιάσεις | ναι |
| Fleet manager leasing | Θέση ποσόστωσης ανά πελάτη | `/org/:org/quota`, `quota_status` (M7)· M8 στο P1 | % πελατών με γνωστή θέση ποσόστωσης | M7 βασικό |
| Οδηγός-εργαζόμενος | Παροχή σε είδος, φόρτιση στη διαδρομή, κανόνες | Assistant (ερωτήσεις 3, 4, 5, 8), `ev_fit` (M3) | % απαντήσεων με citation ή σωστή abstention | ναι· M3 αν προλάβουμε |
| Pricing και πωλήσεις | Προσφορές με TCO και ποσόστωση | `tco_compare` (P1), `quota_status` | Χρήση σε προσφορές | όχι |
| ESG | Μετρημένες kWh | M15 (P2) | % μετρημένων kWh | όχι |

### 7.2 KPIs → μετρικές και logs

| KPI (business §8) | Πηγή | Υπολογισμός | Πού φαίνεται | Φάση |
|---|---|---|---|---|
| Επιστροφές με έλλειμμα SoC | `settlements` | Επιστροφές με `fee > 0` ως ποσοστό των επιστροφών | Εβδομαδιαία αναφορά πιλοτικού | δεδομένα Φ11, αναφορά P1 |
| Διαφωνίες ανά 100 | `settlements.decision`, `reason` | Τροποποιήσεις και ακυρώσεις με λόγο «διαφωνία», ανά 100 | Ίδια | Φ11 |
| Κλήσεις για φόρτιση ανά 100 | Καταγραφή του πελάτη (baseline στο discovery) και `conversations` με θέμα φόρτισης | Σύγκριση με το baseline | Αναφορά πιλοτικού | P1 |
| Χρόνος προετοιμασίας | Γεγονότα του M9 | Διάμεσος | Πίνακας M9 | P1 |
| Ακρίβεια ETA | `charging_sessions` | Μέσο απόλυτο σφάλμα σε λεπτά | Αναφορά | P1 |
| Ποιότητα assistant | `eval_runs`, `messages` (citations, abstention), feedback | Recall@5, faithfulness, % με citation ή σωστή abstention | `/admin/eval` | Φ8, Φ10 |
| Φρεσκάδα δεδομένων | `sync_runs`, `/metrics` | Ηλικία τελευταίου επιτυχημένου sync, με στόχο <15′ | `/data-status`, `/metrics` | Φ1 |
| Ποσόστωση | `quota_reports` | % πελατών με αναφορά για το έτος | Σελίδα οργανισμού | Φ11 |
| Κόστος AI ανά συνομιλία | `messages.cost_usd` | Άθροισμα ανά συνομιλία, p50/p95 | `/admin/ai-cost` | Φ10 |

### 7.3 Πιλοτικό 90 ημερών → τι πρέπει να υπάρχει

| Φάση πιλοτικού | Τι χρειάζεται το προϊόν | Κατάσταση στο demo |
|---|---|---|
| Discovery (2 εβδομάδες) | • Εξαγωγή baseline (επιστροφές, κλήσεις).<br>• Στόχοι που κλειδώνουν.<br>• Δικό μας DPA, υπογεγραμμένο πριν από κάθε δεδομένο.<br>• Οργανισμοί και ρόλοι.<br>• Πολιτικές εκκαθάρισης ανά σταθμό με έκδοση. | Οργανισμός «Σενάριο επίδειξης»· το DPA είναι σχέδιο |
| Pilot (8 εβδομάδες) | • 3 σταθμοί (αεροδρόμιο, αστικός, νησί) και 3–5 πελάτες leasing.<br>• Εβδομαδιαία αναφορά από τα KPIs.<br>• Ρόλοι (M12), alerts (M11), ετοιμότητα (M9).<br>• Ελαχιστοποίηση: όχι διευθύνσεις πελατών, όχι GPS χωρίς DPIA. | Υπάρχουν M4 και M7· τα M9, M11, M12 είναι P1 (Q1 2027) |
| Evaluation (2 εβδομάδες) | Αναφορά KPIs έναντι του baseline, go/no-go, τιμολόγηση | Η δομή των δεδομένων υπάρχει· η αναφορά είναι P1 |

---

## 8. Νομικά κείμενα

### 8.1 Πότε τρέχει κάθε cold-start interview και τι βγάζει

- **Ποιος τρέχει τι:** τα cold-start interviews τα τρέχεις εσύ. Μετά το καθένα, τρέχω εγώ τα skills που παράγουν τα έγγραφα (εκτός αν προτιμάς να τα τρέξεις εσύ).
- **Απαντήσεις:** ισχύουν όσα λέει το legal §2. Ο υπεύθυνος επεξεργασίας μένει κενός ώσπου να τον δώσεις· δεν επινοείται.

| # | Interview | Σημείο του πλάνου | Γιατί τότε | Έγγραφα που βγάζει |
|---|---|---|---|---|
| 1 | `/privacy-legal:cold-start-interview` | Πέμ 17/12, στο τέλος του Φ1 και πριν από το Φ7 | Θέλει τις πραγματικές κατηγορίες δεδομένων και τους vendors. Ως πρώτο interview γράφει και το κοινό `company-profile.md`. | ROPA (`docs/privacy/ropa.md`) → πολιτική απορρήτου, cookies, DSAR, LIA, δικό μας DPA, DPIA (πριν από δεδομένα θέσης οχημάτων) |
| 2 | `/ip-legal:cold-start-interview` | Πέμ 17/12, πριν από το ingest του Φ8 και πριν από λογότυπα και «Πηγές και άδειες» στο Φ5 | Το OCPI είναι CC BY-ND, το Open EV Data θέλει αναφορά και τα λογότυπα θέλουν πλαίσιο. | `licenses.md` (oss-review), `name-clearance.md` (clearance για το «Ilektron») |
| 3 | `/ai-governance-legal:cold-start-interview` | Παρ 18/12, πριν από το Φ10 | Ο assistant είναι σύστημα AI με υποχρεώσεις του άρθρου 50. | `ai-assessment.md`, `ai-vendors.md`, `ai-inventory.md`, `how-ai-works.md`, προαιρετικά `ai-systems.yaml` |
| 4 | `/product-legal:cold-start-interview` | Σαβ 19/12 πρωί, πριν από τα κείμενα του M4 (Φ11) | Η εκκαθάριση αγγίζει τους καταχρηστικούς όρους (93/13, ν. 2251/1994). | `issues.md`, έλεγχος marketing claims, `launch-review.md` την Κυριακή |
| 5 | `/commercial-legal:cold-start-interview` | Σαβ 19/12, πριν από τη σελίδα όρων | Όροι B2C, B2B, API και SLA. | `terms-*.md` |
| 6 | `/regulatory-legal:cold-start-interview` | Μετά το corpus P0 (Σαβ βράδυ ή μετά το demo) | Η παρακολούθηση των κανονισμών χρειάζεται πρώτα το corpus. | Διαδικασία reg-feed-watcher και policy-diff → νέες εκδόσεις `policy_rules` και ADR |
| — | knowledge-work `legal` (δεν είναι εγκατεστημένο, απόφαση 9) | Μετά το demo | — | `/triage-nda` (NDA πιλοτικού, εκτός repo), `/vendor-check` → `vendors.md` |

### 8.2 Έγγραφα και κατάσταση ελέγχου

**Κλίμακα κατάστασης:** δεν έχει ξεκινήσει → σχέδιο από plugin → απαντήθηκαν τα ανοιχτά ερωτήματα → ελέγχθηκε από δικηγόρο → δημοσιευμένο (έκδοση, ημερομηνία).
- Σήμερα όλα τα έγγραφα είναι στο «δεν έχει ξεκινήσει».
- Κανένα δεν θα φτάσει πέρα από το «σχέδιο» πριν από το demo.

| Έγγραφο | Plugin / εντολή | Αρχείο | Πότε | Στόχος ως το demo |
|---|---|---|---|---|
| ROPA | privacy-legal, ελεύθερο αίτημα | `docs/privacy/ropa.md` | Πέμ | σχέδιο |
| Πολιτική απορρήτου | privacy-legal, ελεύθερο αίτημα και `reg-gap-analysis` | `docs/legal/drafts/privacy-policy.md` | Πέμ–Παρ | σχέδιο, σελίδα «Σχέδιο» |
| Cookies | privacy-legal, ελεύθερο αίτημα | `docs/legal/drafts/cookies.md` | Παρ | σχέδιο, σελίδα «Σχέδιο» |
| DPIA | `pia-generation` | `docs/legal/drafts/dpia.md` | πριν από δεδομένα θέσης οχημάτων | δεν έχει ξεκινήσει |
| DSAR | `dsar-response` | `docs/legal/drafts/dsar-template.md` | μετά το demo | δεν έχει ξεκινήσει |
| DPA | `dpa-review` για τα DPA των vendors· ελεύθερο αίτημα για το δικό μας | `docs/legal/drafts/dpa.md` | το δικό μας πριν από το πιλοτικό | δεν έχει ξεκινήσει |
| LIA | `use-case-triage` | `docs/legal/drafts/lia.md` | Παρ | σχέδιο |
| AI triage και AIA | ai-governance `use-case-triage`, `aia-generation` | `docs/legal/drafts/ai-assessment.md` | Παρ, πριν από το Φ10 | σχέδιο |
| AI vendors | `vendor-ai-review` | `docs/legal/drafts/ai-vendors.md` | Παρ | σχέδιο |
| AI inventory | `ai-inventory` | `docs/legal/drafts/ai-inventory.md` | Παρ | σχέδιο |
| Άρθρο 50 και «Πώς δουλεύει το AI» | `reg-gap-analysis` | `docs/legal/drafts/how-ai-works.md` | Παρ–Σαβ | σχέδιο, σελίδα «Σχέδιο» |
| Marketing claims | product-legal `marketing-claims-review` | σχόλια σε PR· ως να υπάρξει remote, `docs/legal/drafts/claims-review.md` | Σαβ | σχέδιο |
| Launch review | `launch-review` | `docs/legal/drafts/launch-review.md` | Κυρ, πριν από το demo | σχέδιο |
| Εκκαθάριση και αναφορές βλαβών | `is-this-a-problem` | `docs/legal/drafts/issues.md` | Σαβ πρωί | σχέδιο |
| Όροι B2C/B2B/API/SLA | commercial-legal `review`, `escalation-flagger` | `docs/legal/drafts/terms-*.md` | Σαβ | σχέδιο· ο B2C ως σελίδα «Σχέδιο» |
| NDA πιλοτικού | knowledge-work `/triage-nda` | εκτός repo | μετά το demo | δεν έχει ξεκινήσει |
| Έλεγχος vendors | `/vendor-check` | `docs/legal/drafts/vendors.md` | μετά το demo | δεν έχει ξεκινήσει |
| Άδειες | ip-legal `oss-review` | `docs/legal/drafts/licenses.md` και σελίδα «Πηγές και άδειες» | Πέμ | σχέδιο |
| Όνομα | `clearance` | `docs/legal/drafts/name-clearance.md` | Πέμ | σχέδιο |
| Παρακολούθηση κανονισμών | regulatory-legal `reg-feed-watcher`, `policy-diff` | `policy_rules` και ADR | μετά το corpus P0 | δεν έχει ξεκινήσει |
| Προσβασιμότητα | χωρίς plugin, πρότυπο 2018/1523 | `docs/legal/drafts/accessibility.md` | Κυρ, μετά το axe | σχέδιο |

### 8.3 Κανόνες για τα νομικά κείμενα

- **Header σε κάθε σχέδιο** (legal §4):

  ```
  > ΣΧΕΔΙΟ: προς έλεγχο από δικηγόρο. Δεν δημοσιεύεται.
  > Plugin: privacy-legal (pia-generation) · Ημερομηνία: 2026-12-.. · Inputs: docs/privacy/ropa.md, ...
  > Ανοιχτά ερωτήματα: ...
  ```

- **Ροή:** εγκατάσταση → cold-start → σχέδια → λίστα ανοιχτών ερωτημάτων → έλεγχος δικηγόρου → i18n EL/EN με έκδοση και ημερομηνία → το `consents` καταγράφει την έκδοση που αποδέχτηκε ο χρήστης.
- **Στο demo:** εμφανίζονται μόνο σελίδες με την ένδειξη «Σχέδιο».
- **Πλαίσιο:** τίποτα δεν αποτελεί νομική συμβουλή. Οι νομικές και φορολογικές απαντήσεις φέρουν τη γραμμή αποποίησης.
- **Ανοιχτά ερωτήματα** (legal §5):
  - ταυτότητα υπευθύνου και DPO·
  - hosting και διαβιβάσεις·
  - διατήρηση logs, συνομιλιών, φωνής και `status_events`·
  - αν θα αποθηκεύεται η φωνή ή μόνο το transcript·
  - αν η εκκαθάριση πρέπει να μπει στους όρους ενοικίασης του πελάτη.

---

## 9. Mockups πριν από νέες οθόνες

- **Διαδικασία για κάθε νέα οθόνη:**
  1. Έρευνα σε πραγματικά προϊόντα της κατηγορίας.
  2. Σύντομη ανάλυση στο `design/research/`.
  3. Rendered mockup (HTML σε PNG, 1440 και 390 px) στη γλώσσα του εγκεκριμένου mockup.
  4. Έγκριση από σένα.
  5. Υλοποίηση.
- **Αν απορριφθεί:** η κατεύθυνση εγκαταλείπεται ολόκληρη και δεν μπαλώνεται. Η αισθητική dark/neon/glow δεν επιστρέφει.
- **Skills:**
  - frontend-design, impeccable και ui-ux-pro-max στον σχεδιασμό·
  - accessibility-review και vercel-web-design-guidelines πριν δηλώσω μια οθόνη έτοιμη·
  - webapp-testing για τον έλεγχο στον browser.
- **Παρτίδες:**
  - **Πέμπτη:** χάρτης με λίστα, σελίδα σταθμού.
  - **Παρασκευή:** assistant (σελίδα και widget), sign-in/sign-up και λογαριασμός, επιστροφές και ποσόστωση.
  - **Μετά το Φ4:** η ένδειξη καιρού του M19 στο slip και στη σελίδα σημείου παράδοσης (Φ4β).
  - Οι σελίδες κατάστασης δεδομένων, πηγών, νομικών και σφαλμάτων προκύπτουν από τα ίδια components· τις βλέπεις ως screenshots πριν από το commit.

## 10. Επαλήθευση end-to-end

```
make dev          # όλα τα containers healthy, τα ports ελεύθερα
curl -s localhost:8740/api/readyz        # db, redis, osrm, knowledge: ok
make sync-once    # 1η φορά: 200 και πλήθη· 2η φορά: 304, καμία εγγραφή
make test         # goldens M1 (8), M2 (1), M3 (1), M4 (5), M7 (7), collector, contract OCPI, API, injection
make eval         # Recall@5, MRR, nDCG@10, abstention, latency → γραμμή στο eval_runs
make e2e          # Playwright: χάρτης και φίλτρα, σταθμός, planner, passkey, Google (mock IdP),
                  # cookies χωρίς αιτήσεις τρίτων, assistant (9 ερωτήσεις), διαγραφή λογαριασμού,
                  # axe AA, visual 1440/390 έναντι των design/reference-*.png
make demo-offline # το ίδιο demo χωρίς δίκτυο
```

- **MCP:**
  - Το `npx @modelcontextprotocol/inspector` στο `http://localhost:8740/mcp` δείχνει τα tools.
  - Από το Claude Code, το `estimate_session_cost` δίνει το ίδιο ποσό με το UI.

**Δύσκολες είσοδοι που θα δοκιμαστούν, αν και το brief δεν τις ζητά ρητά:**

| Είσοδος | Αναμενόμενη συμπεριφορά | Πού ελέγχεται |
|---|---|---|
| Κομμένο ή άδειο αρχείο ΜΥΦΑΗ | Απορρίπτεται, μένουν τα προηγούμενα δεδομένα και το UI δείχνει την ηλικία τους. | test στο Φ1 |
| Restrictions που περνούν τα μεσάνυχτα, μέρες αλλαγής ώρας (Europe/Athens) | Σωστή χρέωση. | tests M1 |
| Αναζήτηση με ή χωρίς τόνους και σε greeklish («Mytilini», «μυτιληνη») | Ίδιο αποτέλεσμα. | Φ3 |
| Ερώτηση στα αγγλικά για ελληνικό νόμο | Cross-lingual retrieval και απάντηση στα αγγλικά, με citation στο ελληνικό κείμενο. | αγγλικές ερωτήσεις του golden set |
| Κείμενο corpus ή έξοδος tool με εντολές | Αντιμετωπίζονται ως δεδομένα. | σουίτα injection |
| Σταθμός χωρίς τιμολόγιο ή με DEFAULT | «Τιμή μη διαθέσιμη», ποτέ εκτίμηση. | Φ2, Φ5 |

## 11. Μετά την έγκριση

1. Αποθηκεύω αυτό το πλάνο ως `docs/plan/2026-12-16-ilektron-plan.md` και κάνω commit με `git -c user.name="Konstantinos Papadogiannis" -c user.email="KonstantinosPapadogiannis@users.noreply.github.com" commit`, χωρίς trailer `Co-Authored-By` ή «Generated with».
2. Υλοποιώ το Φ0 και κάνω το πρώτο commit της υποδομής. Το repo υπάρχει ήδη, άρα δεν χρειάζεται `git init`.
3. Ξεκινούν στο παρασκήνιο η προετοιμασία του OSRM, το extract PMTiles και η αντιγραφή ή λήψη των ONNX.
4. Ακολουθούν οι φάσεις με τη σειρά του ημερολογίου. Κάθε φάση:
   - ξεκινά από τα tests της·
   - κλείνει με commit και απόδειξη (test, screenshot ή log).

   Push κάνω μόνο όταν υπάρξει remote, που το δημιουργείς εσύ.
5. Υλοποίηση από εμένα σε αυτό το session, χωρίς subagents (κατά το `CLAUDE.md`).

## 12. Πηγές

- **ΜΥΦΑΗ:**
  - στατικό: https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO.static.data.latest.json.zip
  - δυναμικό: https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO.dynamic.data.latest.json.zip
- **Τιμές Anthropic:** https://platform.claude.com/docs/en/about-claude/pricing
- **Stadia Maps:**
  - style: https://tiles.stadiamaps.com/styles/alidade_smooth.json
  - EU endpoints: https://tiles-eu.stadiamaps.com, https://api-eu.stadiamaps.com
  - τεκμηρίωση: https://docs.stadiamaps.com
- **Geofabrik Ελλάδα:** https://download.geofabrik.de/europe/greece.html
- **OSRM:** https://github.com/Project-OSRM/osrm-backend (issue #5265 για τη μνήμη)
- **PMTiles και Protomaps:** https://docs.protomaps.com · OpenFreeMap: https://openfreemap.org
- **Open EV Data:** https://github.com/KilowattApp/open-ev-data
- **MET Norway:**
  - Locationforecast 2.0: https://api.met.no/weatherapi/locationforecast/2.0/documentation
  - όροι χρήσης: https://api.met.no/doc/TermsOfService
  - άδεια: https://api.met.no/doc/License
  - πολιτική αδειών: https://www.met.no/en/free-meteorological-data/Licensing-and-crediting
- **OCPI:** https://github.com/ocpi/ocpi
- **Legal plugins:** https://github.com/anthropics/claude-for-legal · https://github.com/anthropics/knowledge-work-plugins
- **Πρότυπο δήλωσης προσβασιμότητας:** https://eur-lex.europa.eu/eli/dec_impl/2018/1523/oj
- **Λοιπές πηγές:** ισχύουν όπως είναι:
  - οι πηγές του `PROMPT-plan.md`: ΜΥΦΑΗ PublicData, data.gov.gr, ΚΥΑ 355033, ΑΠΔΠΧ για cookies και Συστάσεις 1/2020, EDPB 01/2020, API της Διαύγειας, Unsplash, simple-icons·
  - οι πηγές του `brief/rag-corpus.md` και του `brief/legal.md` §7.
