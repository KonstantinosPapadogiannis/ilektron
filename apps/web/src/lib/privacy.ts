/**
 * The privacy note's version, sent with every enquiry and stored with it (`contact_messages.consent_version`).
 * The API accepts only the versions it lists (`CONSENT_VERSIONS` in services/api/ilektron_api/enquiries/router.py).
 * Bump it whenever the note's text changes, so each consent points at the text the sender saw.
 */
export const PRIVACY_NOTE_VERSION = "draft-2026-12-17";

/** Where the note lives (a draft page until the legal pages ship). */
export const privacyPath = (locale: "el" | "en") => (locale === "en" ? "/en/legal/privacy" : "/legal/privacy");
