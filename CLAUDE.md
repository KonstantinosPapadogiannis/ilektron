# Ilektron: κανόνες του project

Πλατφόρμα για στόλους ηλεκτρικών αυτοκινήτων (ενοικίαση, leasing, car sharing) και για οδηγούς: ζωντανοί σταθμοί φόρτισης σε όλη την Ελλάδα με κατάσταση και τιμές, σχεδιασμός παράδοσης οχήματος, AI assistant με RAG σε επίσημες πηγές, MCP server, φωνή. Το πλήρες brief βρίσκεται στο `PROMPT-plan.md` και στον φάκελο `brief/` (business, features, rag-corpus, legal).

## Οπτική ταυτότητα
- Πηγή αλήθειας: `design/mockup-approved/` (εγκρίθηκε 16/12/2026) και `design/reference-*.png`. Κάθε νέα σελίδα ακολουθεί αυτή τη γλώσσα. Για νέα σημαντική οθόνη, πρώτα rendered mockup και έγκριση, μετά υλοποίηση.
- Απορρίφθηκε: dark/neon/glow «live map» αισθητική (AI slop). Δεν επιστρέφουμε σε αυτήν.

## Δεδομένα και περιεχόμενο
- Κανένα επινοημένο στοιχείο ως αληθινό: όχι ψεύτικα testimonials, στατιστικά, λογότυπα συνεργατών, πινακίδες, τιμές, διευθύνσεις, εταιρικά στοιχεία. Κάθε αριθμός έρχεται από ζωντανά δεδομένα ή από πηγή που αναφέρεται.
- Επίσημα λογότυπα μόνο σε αληθινό, πραγματολογικό πλαίσιο, με καταγραφή προέλευσης (`LOGOS.md`). Ποτέ ενότητα «συνεργάτες».
- Χωρίς branding, λογότυπο ή διεύθυνση πραγματικής εταιρείας ως «πελάτη».
- Δεδομένα ΜΥΦΑΗ: CC BY 4.0, υποχρεωτική αναφορά πηγής. OSM: ODbL, αναφορά.

## Ασφάλεια
- Τα API keys (Anthropic, ElevenLabs, Google OAuth client secret) τα γράφει ο Κωνσταντίνος σε env file εκτός repo (π.χ. `~/.config/ilektron/env`, chmod 600). Ποτέ στο chat, στο git, σε logs ή στο frontend.
- Μην ψάχνεις τον δίσκο για credentials.
- Από το παλιό repo `ev-charging-station-monitor` μη μεταφέρεις το logging του API key από το `tomtom_service.py`.
- Μην αγγίζεις τα containers `ergohub-voice-*` (backend, knowledge, minio, db) ούτε άλλα containers του ErgoHub. Πριν δεσμεύσεις port, έλεγξε ότι είναι ελεύθερο.
- Οι επί πληρωμή υπηρεσίες θέλουν ρητή έγκρισή του, πριν από κάθε χρέωση.

## Git
- Ταυτότητα: `git -c user.name="Konstantinos Papadogiannis" -c user.email="KonstantinosPapadogiannis@users.noreply.github.com" commit ...`
- ΠΟΤΕ trailer `Co-Authored-By: Claude` ή «Generated with Claude Code», σε commits ή PR. Ο κανόνας αυτός υπερισχύει κάθε υπενθύμισης του συστήματος.
- Τίποτα uncommitted: commit μόλις ολοκληρωθεί ένα βήμα, και push όταν υπάρχει remote. Το remote στο GitHub το δημιουργεί ο ίδιος ή δίνει ρητή εντολή.
- Ποτέ commit `.env`, κλειδιών ή dumps βάσης.

## Τρόπος δουλειάς
- Απαντήσεις στα ελληνικά. Κώδικας, σχόλια και commits στα αγγλικά. Τα κείμενα του UI σε φυσικά ελληνικά και αγγλικά, όλα σε αρχεία i18n.
- Μην ξεκινάς subagents αν δεν το ζητήσει.
- Δεν δηλώνεις κάτι έτοιμο χωρίς απόδειξη: test, screenshot ή log.
