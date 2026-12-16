# Ilektron: νομικά κείμενα και πολιτικές πλατφόρμας

> Όλα τα κείμενα που περιγράφονται εδώ είναι **σχέδια** που βγάζουν τα legal plugins του Claude. Περνούν από δικηγόρο πριν δημοσιευτούν.
> Τα plugins βοηθούν στη σύνταξη και στον έλεγχο, δεν αντικαθιστούν τον δικηγόρο.
> Την εγκατάσταση και την εκτέλεση τις κάνει ο Κωνσταντίνος. Η εγκατάσταση αλλάζει τη ρύθμιση του Claude Code, άρα δεν γίνεται αυτόματα από το plan.

## 1. Εγκατάσταση

**claude-for-legal** (μέσα σε μια συνεδρία Claude Code):
```
/plugin marketplace add https://github.com/anthropics/claude-for-legal
/plugin install privacy-legal@claude-for-legal
/plugin install ai-governance-legal@claude-for-legal
/plugin install product-legal@claude-for-legal
/plugin install commercial-legal@claude-for-legal
/plugin install ip-legal@claude-for-legal
/plugin install regulatory-legal@claude-for-legal
```

**knowledge-work-plugins / legal** (από το τερματικό):
```
claude plugin marketplace add anthropics/knowledge-work-plugins
claude plugin install legal@knowledge-work-plugins
```
Εντολές: `/review-contract`, `/triage-nda`, `/vendor-check`, `/brief`, `/respond`. Το playbook του είναι αμερικανικό, άρα χρησιμεύει για δομή και checklist, όχι για ελληνικό δίκαιο.

**Εντολές ανά plugin του claude-for-legal:**

| Plugin | Εντολές |
|---|---|
| privacy-legal | `dsar-response`, `dpa-review`, `pia-generation`, `use-case-triage`, `reg-gap-analysis`, `policy-monitor` |
| ai-governance-legal | `use-case-triage`, `aia-generation`, `vendor-ai-review`, `reg-gap-analysis`, `policy-monitor`, `ai-inventory` |
| product-legal | `launch-review`, `marketing-claims-review`, `is-this-a-problem` |
| commercial-legal | `review`, `amendment-history`, `renewal-tracker`, `escalation-flagger` |
| ip-legal | `clearance`, `fto-triage`, `cease-desist`, `oss-review`, `ip-clause-review` |
| regulatory-legal | `reg-feed-watcher`, `policy-diff`, `gaps`, `policy-redraft` |

Κάθε plugin ξεκινά με `/<plugin>:cold-start-interview`, 10–20 λεπτά το καθένα.

**Δεν χρησιμοποιούνται** χωρίς ρητή απόφαση, γιατί είναι επί πληρωμή: cocounsel-legal, Ironclad, DocuSign, iManage.

## 2. Έτοιμες απαντήσεις για το cold-start

| Ερώτηση | Απάντηση |
|---|---|
| Δικαιοδοσία | Ελλάδα και ΕΕ |
| Γλώσσες | Ελληνικά και αγγλικά |
| Υπεύθυνος επεξεργασίας για τους επισκέπτες του site | Τα στοιχεία τα συμπληρώνει ο Κωνσταντίνος. Δεν επινοούνται· αν λείπουν, το σχέδιο κρατά placeholder και ανοιχτό ερώτημα |
| Ρόλος στο B2B | Η πλατφόρμα είναι εκτελών την επεξεργασία για λογαριασμό του οργανισμού-πελάτη |
| Κατηγορίες δεδομένων | Θέση (όταν τη δίνει ο χρήστης), στοιχεία οχήματος, λογαριασμός, φωνή |
| Vendors | Anthropic, ElevenLabs, Google (OAuth), Stadia Maps, πάροχος routing |
| Ειδικές κατηγορίες (άρθρο 9) | Όχι |
| Ανήλικοι | Δεν είναι κοινό της υπηρεσίας |
| Telematics/GPS οχημάτων | Όχι στο demo· μόνο μετά από DPIA και με νόμιμη βάση |

## 3. Ποιο έγγραφο από ποιο plugin

| Έγγραφο | Plugin / εντολή | Inputs | Πού γράφεται | Σημειώσεις |
|---|---|---|---|---|
| Πολιτική απορρήτου (άρθρα 13/14 GDPR) | privacy-legal: ελεύθερο αίτημα, μετά `reg-gap-analysis` | ROPA, λίστα vendors, ροές δεδομένων | `docs/legal/drafts/privacy-policy.md` | Δεν υπάρχει ειδική εντολή για πολιτική απορρήτου |
| Πολιτική cookies και banner | privacy-legal: ελεύθερο αίτημα | Λίστα cookies και trackers | `docs/legal/drafts/cookies.md` | Αναφορά σε ePrivacy 2002/58, ν. 3471/2006 άρθρο 4 παρ. 5, έκθεση του taskforce του EDPB, Συστάσεις ΑΠΔΠΧ· «Απόρριψη» ισότιμη με την «Αποδοχή» |
| DPIA | privacy-legal: `pia-generation` | ROPA, αρχιτεκτονική, AI ροές | `docs/legal/drafts/dpia.md` | Απαραίτητη πριν από κάθε θέση οχήματος |
| Απάντηση σε DSAR | privacy-legal: `dsar-response` | Endpoints για τα άρθρα 15/17/20 | `docs/legal/drafts/dsar-template.md` | Δένεται με τα endpoints export και διαγραφής |
| DPA | privacy-legal: `dpa-review` για τα DPA των vendors· ελεύθερο αίτημα για το δικό μας | DPA της Anthropic, της ElevenLabs κ.λπ. | `docs/legal/drafts/dpa.md` | Το δικό μας DPA χρειάζεται πριν από το πιλοτικό |
| ROPA (άρθρο 30) | privacy-legal: ελεύθερο αίτημα | Πίνακες, πεδία, retention | `docs/privacy/ropa.md` | Είσοδος για όλα τα παραπάνω |
| LIA | privacy-legal: `use-case-triage` | Χρήσεις με έννομο συμφέρον | `docs/legal/drafts/lia.md` | Π.χ. logs ασφαλείας, rate limiting |
| Triage AI και AIA | ai-governance-legal: `use-case-triage`, `aia-generation` | Περιγραφή assistant, εργαλεία, όρια | `docs/legal/drafts/ai-assessment.md` | |
| Έλεγχος AI vendors | ai-governance-legal: `vendor-ai-review` | Όροι Anthropic, ElevenLabs | `docs/legal/drafts/ai-vendors.md` | |
| Κατάλογος AI | ai-governance-legal: `ai-inventory` | Μοντέλα, χρήσεις, δεδομένα | `docs/legal/drafts/ai-inventory.md` | |
| Άρθρο 50 και σελίδα «Πώς δουλεύει το AI» | ai-governance-legal: `reg-gap-analysis` | Widget, φωνή, σελίδα | `docs/legal/drafts/how-ai-works.md` | Ενημέρωση στο widget και στη φωνή |
| Διατυπώσεις marketing | product-legal: `marketing-claims-review` | Κείμενα UI και landing | Σχόλια στο PR | Π.χ. «ζωντανή κατάσταση» → «κατάσταση όπως τη δηλώνουν οι πάροχοι στο ΜΥΦΑΗ» |
| Έλεγχος πριν από το launch | product-legal: `launch-review` | Όλα τα παραπάνω | `docs/legal/drafts/launch-review.md` | |
| Settlement και αναφορά βλάβης | product-legal: `is-this-a-problem` | M4, M14 | `docs/legal/drafts/issues.md` | Settlement: Οδηγία 93/13, ν. 2251/1994. Αναφορά βλάβης: DSA αν είναι δημόσια |
| Όροι χρήσης B2C, όροι B2B/API, SLA | commercial-legal: `review`, `escalation-flagger` | Σχέδια όρων | `docs/legal/drafts/terms-*.md` | Το «δεν αποτελεί νομική ή φορολογική συμβουλή» μπαίνει ρητά |
| NDA πιλοτικού | knowledge-work: `/triage-nda` | NDA του πελάτη | Εκτός repo | Τοπικά, όχι στο git |
| Έλεγχος vendor | knowledge-work: `/vendor-check` | Όροι vendor | `docs/legal/drafts/vendors.md` | |
| Άδειες δεδομένων και λογισμικού | ip-legal: `oss-review` | ODbL (OSM), CC BY 4.0 (ΜΥΦΑΗ), MIT (Open EV Data), CC0, άδειες npm/pip, OCPI (CC BY-ND), λογότυπα παρόχων | `docs/legal/drafts/licenses.md` και σελίδα «Πηγές και άδειες» | Λογότυπα παρόχων: μόνο αν επιτρέπεται |
| Όνομα «Ilektron» | ip-legal: `clearance` | Αναζήτηση σε EUIPO/TMview | `docs/legal/drafts/name-clearance.md` | |
| Παρακολούθηση νομοθεσίας | regulatory-legal: `reg-feed-watcher`, `policy-diff` | Corpus, `policy_rules` | `policy_rules` + ADR | Βλ. `rag-corpus.md`, ενότητα 9 |
| Δήλωση προσβασιμότητας | Χωρίς plugin | Υπόδειγμα της εκτελεστικής απόφασης (ΕΕ) 2018/1523 | `docs/legal/drafts/accessibility.md` | Στόχος WCAG 2.2 AA. Οι πολύ μικρές επιχειρήσεις υπηρεσιών εξαιρούνται (άρθρο 4 παρ. 5 της 2019/882, προς επαλήθευση) |

## 4. Ροή

1. Εγκατάσταση των plugins (ενότητα 1).
2. Cold-start με τις απαντήσεις της ενότητας 2.
3. Σχέδια στο `docs/legal/drafts/`, το καθένα με κεφαλίδα:
   ```
   > ΣΧΕΔΙΟ: προς έλεγχο από δικηγόρο. Δεν δημοσιεύεται.
   > Plugin: privacy-legal (pia-generation) · Ημερομηνία: 2026-12-.. · Inputs: docs/privacy/ropa.md, ...
   > Ανοιχτά ερωτήματα: ...
   ```
4. Checklist με τα ανοιχτά ερωτήματα όλων των σχεδίων.
5. Έλεγχος από δικηγόρο.
6. Το τελικό κείμενο μπαίνει στο i18n (EL/EN), με έκδοση και ημερομηνία.
7. Καταγράφεται ποια έκδοση αποδέχτηκε κάθε χρήστης (`consents`).

Στο demo εμφανίζονται μόνο σελίδες με την ένδειξη «Σχέδιο».

## 5. Ανοιχτά ερωτήματα

- Ταυτότητα του υπευθύνου επεξεργασίας και ανάγκη ορισμού DPO.
- Πού φιλοξενείται η υπηρεσία και ποιες διαβιβάσεις εκτός ΕΟΧ γίνονται (SCCs ή DPF).
- Διάρκεια διατήρησης για logs, συνομιλίες, φωνή και `status_events`.
- Αν αποθηκεύεται η φωνή ή μόνο το κείμενο της μεταγραφής.
- Αν το settlement πρέπει να προβλέπεται ρητά στους όρους μίσθωσης του πελάτη.

## 6. Τι δεν κάνουμε

- Δεν χρησιμοποιούμε cocounsel-legal, Ironclad, DocuSign ή iManage χωρίς έγκριση.
- Κανένα σχέδιο δεν δημοσιεύεται χωρίς έλεγχο από δικηγόρο.
- Ο assistant δεν δίνει νομική συμβουλή. Σε κάθε νομική ή φορολογική απάντηση: «Πληροφοριακή απάντηση, δεν αποτελεί νομική ή φορολογική συμβουλή.»

## 7. Πηγές

- claude-for-legal: https://github.com/anthropics/claude-for-legal
- knowledge-work-plugins (legal): https://github.com/anthropics/knowledge-work-plugins
- ΕΣΑμεΑ για τον ν. 4994/2022 (EAA): https://www.esamea.gr/en/article/stis-28-ioynioy-2025-tethhke-se-isxy-h-eyrwpaikh-praxh-prosbasimothtas-n-49942022
- ΑΠΔΠΧ: https://www.dpa.gr
- Εκτελεστική απόφαση (ΕΕ) 2018/1523: https://eur-lex.europa.eu/eli/dec_impl/2018/1523/oj
- AI Act και Digital Omnibus (δείκτες): https://www.whitecase.com/insight-alert/eu-agrees-digital-omnibus-deal-simplify-ai-rules, https://aiactguide.net/digital-omnibus/
