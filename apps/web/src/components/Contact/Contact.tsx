import { useEffect, useRef, useState, type FormEvent } from "react";
import { Trans, useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useLocale } from "@/i18n/useLocale";
import { ApiError } from "@/lib/api/client";
import { useEnquiryToken, useSendEnquiry } from "@/lib/api/queries";
import type { EnquiryForm, FleetSize } from "@/lib/api/types";
import { PRIVACY_NOTE_VERSION, privacyPath } from "@/lib/privacy";
import forms from "@/styles/forms.module.css";

import styles from "./Contact.module.css";

const FLEET_SIZES: FleetSize[] = ["1-10", "11-50", "51-200", "200+"];
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

type Field = "name" | "email" | "consent";
type Errors = Partial<Record<Field, string>>;
/** Error keys under `contact.`, by field. */
type ErrorKey = "errName" | "errEmailEmpty" | "errEmail" | "errConsent";

const text = (data: FormData, key: string) => String(data.get(key) ?? "").trim();

/**
 * What was typed, kept for this tab only, so the reader can open the privacy note (another page) and come back
 * to the form as they left it. The consent is left out: it is ticked anew, after reading the note.
 */
const DRAFT_KEY = "ilektron:enquiry-draft";
const DRAFT_FIELDS = ["name", "company", "email", "phone", "fleet_size", "message"] as const;
type Draft = Partial<Record<(typeof DRAFT_FIELDS)[number], string>>;

// Storage can be missing or refuse (private windows, blocked site data); the form works without it.
function readDraft(): Draft {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(DRAFT_KEY) ?? "{}");
    if (!saved || typeof saved !== "object") return {};
    return Object.fromEntries(
      DRAFT_FIELDS.flatMap((f) => {
        const value = (saved as Record<string, unknown>)[f];
        return typeof value === "string" ? [[f, value]] : [];
      }),
    );
  } catch {
    return {};
  }
}

function saveDraft(form: HTMLFormElement) {
  const data = new FormData(form);
  const draft = Object.fromEntries(DRAFT_FIELDS.map((f) => [f, String(data.get(f) ?? "")]).filter(([, v]) => v));
  try {
    if (Object.keys(draft).length) sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
    else sessionStorage.removeItem(DRAFT_KEY);
  } catch {
    // Not kept; nothing else changes.
  }
}

function dropDraft() {
  try {
    sessionStorage.removeItem(DRAFT_KEY);
  } catch {
    // Nothing was kept.
  }
}

/** Checks the required fields in the order they appear, so the first error is the first field to fix. */
function validate(data: FormData): Partial<Record<Field, ErrorKey>> {
  const errors: Partial<Record<Field, ErrorKey>> = {};
  if (text(data, "name").length < 2) errors.name = "errName";
  const email = text(data, "email");
  if (!email) errors.email = "errEmailEmpty";
  else if (!EMAIL.test(email)) errors.email = "errEmail";
  if (!data.get("consent")) errors.consent = "errConsent";
  return errors;
}

/** The mockup's enquiry form, with a consent checkbox, a honeypot and a time token; writes to POST /enquiries. */
export function Contact() {
  const { t } = useTranslation();
  const locale = useLocale();
  const send = useSendEnquiry();
  useEnquiryToken();
  const [errors, setErrors] = useState<Partial<Record<Field, ErrorKey>>>({});
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [draft] = useState(readDraft);
  const form = useRef<HTMLFormElement>(null);
  const sent = useRef<HTMLDivElement>(null);

  // The form is gone once sent; focus moves to the note that replaced it, after it is drawn.
  useEffect(() => {
    if (sentTo) sent.current?.focus();
  }, [sentTo]);

  const messages: Errors = Object.fromEntries(Object.entries(errors).map(([f, k]) => [f, t(`contact.${k}`)]));

  /** The props that tie a field to its error message. */
  const invalid = (field: Field) =>
    errors[field] ? { "aria-invalid": true as const, "aria-describedby": `contact-${field}-err` } : {};

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (send.isPending) return;
    const data = new FormData(event.currentTarget);
    const found = validate(data);
    setErrors(found);
    const first = (["name", "email", "consent"] as const).find((f) => found[f]);
    if (first) {
      form.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus();
      return;
    }
    const body: EnquiryForm = {
      name: text(data, "name"),
      company: text(data, "company") || null,
      email: text(data, "email"),
      phone: text(data, "phone") || null,
      fleet_size: (data.get("fleet_size") as FleetSize | null) ?? null,
      message: text(data, "message") || null,
      locale,
      consent: true,
      consent_version: PRIVACY_NOTE_VERSION,
      website: String(data.get("website") ?? ""),
    };
    send.mutate(body, {
      onSuccess: () => {
        dropDraft();
        setSentTo(body.email);
      },
      onError: (error) => {
        // The API rejected the address the browser accepted: say so on the field, as the mockup does.
        if (error instanceof ApiError && error.status === 422 && error.code === "invalid_email") {
          setErrors({ email: "errEmail" });
          form.current?.querySelector<HTMLElement>('[name="email"]')?.focus();
        }
      },
    });
  }

  const fieldError =
    send.error instanceof ApiError && send.error.status === 422 && send.error.code === "invalid_email";
  const status = send.isPending
    ? t("contact.sending")
    : send.isError && !fieldError
      ? t(send.error instanceof ApiError && send.error.status === 429 ? "contact.errRate" : "contact.sendErr")
      : "";

  return (
    <section className={styles.contact} id="contact" aria-labelledby="contact-title">
      <div className={`wrap ${styles.inner}`}>
        <figure className={styles.photo}>
          <img
            src="/img/athens-taxi.jpg"
            width={1200}
            height={1799}
            loading="lazy"
            decoding="async"
            alt={t("contact.photoAlt")}
          />
        </figure>
        <div className={styles.body}>
          <h2 id="contact-title">{t("contact.title")}</h2>
          <p>{t("contact.text")}</p>
          {sentTo ? (
            <div ref={sent} className={styles.sent} role="status" tabIndex={-1}>
              <h3>{t("contact.sentTitle")}</h3>
              <p>{t("contact.sentText", { email: sentTo })}</p>
            </div>
          ) : (
            <form
              ref={form}
              className={styles.form}
              noValidate
              onSubmit={onSubmit}
              onChange={(e) => saveDraft(e.currentTarget)}
              aria-busy={send.isPending}
            >
              <div className={styles.grid2}>
                <div className={forms.field}>
                  <label htmlFor="contact-name">{t("contact.name")}</label>
                  <input id="contact-name" name="name" defaultValue={draft.name} autoComplete="name" required minLength={2} maxLength={120} {...invalid("name")} />
                  {messages.name && <p className={forms.error} id="contact-name-err">{messages.name}</p>}
                </div>
                <div className={forms.field}>
                  <label htmlFor="contact-company">{t("contact.company")}</label>
                  <input id="contact-company" name="company" defaultValue={draft.company} autoComplete="organization" maxLength={160} />
                </div>
                <div className={forms.field}>
                  <label htmlFor="contact-email">{t("contact.email")}</label>
                  <input id="contact-email" name="email" type="email" defaultValue={draft.email} autoComplete="email" spellCheck={false} required {...invalid("email")} />
                  {messages.email && <p className={forms.error} id="contact-email-err">{messages.email}</p>}
                </div>
                <div className={forms.field}>
                  <label htmlFor="contact-phone">
                    {t("contact.phone")} <span className={forms.opt}>{t("contact.optional")}</span>
                  </label>
                  <input id="contact-phone" name="phone" type="tel" defaultValue={draft.phone} autoComplete="tel" maxLength={40} />
                </div>
              </div>
              <fieldset className={styles.fleetsize}>
                <legend>{t("contact.fleet")}</legend>
                {FLEET_SIZES.map((size) => (
                  <label key={size}>
                    <input type="radio" name="fleet_size" value={size} defaultChecked={draft.fleet_size === size} />
                    <span>{size.replace("-", "–")}</span>
                  </label>
                ))}
              </fieldset>
              <div className={forms.field}>
                <label htmlFor="contact-message">
                  {t("contact.message")} <span className={forms.opt}>{t("contact.optional")}</span>
                </label>
                <textarea id="contact-message" name="message" rows={4} maxLength={2000} defaultValue={draft.message} />
              </div>
              {/* Honeypot: off screen and out of the tab order; people never fill it, form bots often do. */}
              <div className={styles.trap} aria-hidden="true">
                <label htmlFor="contact-website">{t("contact.honeypot")}</label>
                <input id="contact-website" name="website" type="text" tabIndex={-1} autoComplete="off" />
              </div>
              <div className={styles.consent}>
                <label>
                  <input type="checkbox" name="consent" required {...invalid("consent")} />
                  <span>
                    <Trans
                      i18nKey="contact.consent"
                      components={{ note: <Link to={privacyPath(locale)} /> }}
                    />
                  </span>
                </label>
                {messages.consent && <p className={forms.error} id="contact-consent-err">{messages.consent}</p>}
              </div>
              <div className={styles.send}>
                {/* aria-disabled, not disabled: a disabled button drops the focus to <body> mid-send. */}
                <button className="btn btn--ink" type="submit" aria-disabled={send.isPending}>
                  {send.isPending ? t("contact.sending") : t("contact.send")}
                </button>
                {/* While sending, the button says so on screen; the status says it only to screen readers. */}
                <p
                  className={send.isPending ? "sr-only" : `${styles.status} ${send.isError ? styles.statusError : ""}`}
                  role="status"
                  aria-live="polite"
                >
                  {status}
                </p>
              </div>
            </form>
          )}
        </div>
      </div>
    </section>
  );
}
