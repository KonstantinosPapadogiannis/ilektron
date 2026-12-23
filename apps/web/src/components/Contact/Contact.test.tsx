import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import i18n from "@/i18n";
import { PRIVACY_NOTE_VERSION } from "@/lib/privacy";
import { never, problem, stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Contact } from "./Contact";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });
const section = () => screen.getByRole("region", { name: el("contact.title") });
const field = (key: string) => within(section()).getByLabelText(el(key), { exact: false });
const consent = () => within(section()).getByRole("checkbox");
const submit = () => within(section()).getByRole("button", { name: el("contact.send") });
const status = () => section().querySelector<HTMLElement>("form [aria-live]")!;
const TOKEN = { token: "1766484000.f0", not_before: "2026-12-23T10:00:03Z", expires_at: "2026-12-23T12:00:00Z" };
/** The POSTs to /enquiries, leaving out the token fetches. */
const posts = (fetchMock: ReturnType<typeof stubApi>) => fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");

async function fill(user: ReturnType<typeof userEvent.setup>) {
  await user.type(field("contact.name"), "Μαρία Κ.");
  await user.type(field("contact.email"), "maria@example.com");
  await user.click(consent());
}

it("labels every field the mockup has, plus an unchecked consent that links to the privacy note", () => {
  stubApi({});
  renderWithProviders(<Contact />);

  expect(section()).toHaveAttribute("id", "contact");
  for (const key of ["contact.name", "contact.company", "contact.email", "contact.phone", "contact.message"]) {
    expect(field(key)).toBeInTheDocument();
  }
  expect(within(section()).getByRole("group", { name: el("contact.fleet") })).toBeInTheDocument();
  expect(within(section()).getAllByRole("radio")).toHaveLength(4);
  expect(consent()).not.toBeChecked();
  expect(within(section()).getByRole("link", { name: "σημείωση απορρήτου" })).toHaveAttribute("href", "/legal/privacy");
  // The wording approved on 2026-12-23; changing it needs a new PRIVACY_NOTE_VERSION.
  expect(consent()).toHaveAccessibleName(
    "Συμφωνώ να κρατήσετε αυτά τα στοιχεία για έως 12 μήνες, μόνο για να απαντήσετε στο μήνυμά μου, όπως εξηγεί η σημείωση απορρήτου.",
  );
  // The honeypot is labelled but hidden from people and out of the tab order.
  const trap = section().querySelector<HTMLInputElement>('input[name="website"]')!;
  expect(trap).toHaveAttribute("tabindex", "-1");
  expect(trap.closest('[aria-hidden="true"]')).not.toBeNull();
});

it("ties each error to its field and focuses the first one, without sending", async () => {
  const fetchMock = stubApi({});
  const user = userEvent.setup();
  renderWithProviders(<Contact />);

  await user.click(submit());

  const name = field("contact.name");
  expect(name).toHaveAttribute("aria-invalid", "true");
  expect(name).toHaveAccessibleDescription(el("contact.errName"));
  expect(field("contact.email")).toHaveAccessibleDescription(el("contact.errEmailEmpty"));
  expect(consent()).toHaveAccessibleDescription(el("contact.errConsent"));
  expect(name).toHaveFocus();

  await user.type(name, "Μαρία Κ.");
  await user.type(field("contact.email"), "maria@");
  await user.click(submit());
  expect(name).not.toHaveAttribute("aria-invalid");
  expect(field("contact.email")).toHaveAccessibleDescription(el("contact.errEmail"));
  expect(field("contact.email")).toHaveFocus();
  expect(posts(fetchMock)).toEqual([]);
});

it("sends the enquiry with the consent version, then replaces the form with a focused note", async () => {
  const fetchMock = stubApi({ "/enquiries/token": TOKEN, "/enquiries": () => new Response(null, { status: 204 }) });
  const user = userEvent.setup();
  renderWithProviders(<Contact />);

  await fill(user);
  await user.click(within(section()).getByRole("radio", { name: "11–50" }));
  await user.click(submit());

  const note = await within(section()).findByRole("status");
  expect(note).toHaveTextContent(el("contact.sentTitle"));
  expect(note).toHaveTextContent(el("contact.sentText", { email: "maria@example.com" }));
  await waitFor(() => expect(note).toHaveFocus());
  expect(within(section()).queryByRole("button")).toBeNull();

  // What was typed is not kept once it is sent.
  expect(sessionStorage.getItem("ilektron:enquiry-draft")).toBeNull();

  expect(posts(fetchMock)).toHaveLength(1);
  const [, init] = posts(fetchMock)[0]!;
  expect(JSON.parse(String(init?.body))).toEqual({
    name: "Μαρία Κ.",
    company: null,
    email: "maria@example.com",
    phone: null,
    fleet_size: "11-50",
    message: null,
    locale: "el",
    consent: true,
    consent_version: PRIVACY_NOTE_VERSION,
    form_token: TOKEN.token,
    website: "",
  });
});

it("keeps what was typed, but not the consent, for a reader who leaves to read the privacy note", async () => {
  stubApi({});
  const user = userEvent.setup();
  const first = renderWithProviders(<Contact />);
  await fill(user);
  await user.type(field("contact.phone"), "210 000 0000");
  await user.click(within(section()).getByRole("radio", { name: "51–200" }));
  await user.type(field("contact.message"), "Δύο σημεία.");
  // The link goes to another page, which takes the home page and the form off screen.
  first.unmount();

  renderWithProviders(<Contact />);
  expect(field("contact.name")).toHaveValue("Μαρία Κ.");
  expect(field("contact.email")).toHaveValue("maria@example.com");
  expect(field("contact.phone")).toHaveValue("210 000 0000");
  expect(field("contact.company")).toHaveValue("");
  expect(within(section()).getByRole("radio", { name: "51–200" })).toBeChecked();
  expect(field("contact.message")).toHaveValue("Δύο σημεία.");
  expect(consent()).not.toBeChecked();
});

it("starts empty when the kept draft is unreadable", () => {
  stubApi({});
  sessionStorage.setItem("ilektron:enquiry-draft", "{not json");
  renderWithProviders(<Contact />);
  expect(field("contact.name")).toHaveValue("");
});

it("disables the button, keeping its focus, and says it is sending while the request runs", async () => {
  const fetchMock = stubApi({ "/enquiries/token": TOKEN, "/enquiries": never });
  const user = userEvent.setup();
  renderWithProviders(<Contact />);

  await fill(user);
  await user.click(submit());

  const button = within(section()).getByRole("button", { name: el("contact.sending") });
  expect(button).toHaveAttribute("aria-disabled", "true");
  expect(button).toHaveFocus();
  await user.click(button);
  expect(posts(fetchMock)).toHaveLength(1);
  expect(status()).toHaveTextContent(el("contact.sending"));
  expect(section().querySelector("form")).toHaveAttribute("aria-busy", "true");
});

it("keeps what was typed and announces the failure, so it can be sent again", async () => {
  let reply: Response = problem(500);
  const fetchMock = stubApi({ "/enquiries/token": TOKEN, "/enquiries": () => reply });
  const user = userEvent.setup();
  renderWithProviders(<Contact />);

  await fill(user);
  await user.click(submit());

  await waitFor(() => expect(status()).toHaveTextContent(el("contact.sendErr")));
  expect(field("contact.email")).toHaveValue("maria@example.com");
  expect(submit()).toHaveAttribute("aria-disabled", "false");

  reply = problem(429, "rate_limited");
  await user.click(submit());
  await waitFor(() => expect(status()).toHaveTextContent(el("contact.errRate")));
  expect(posts(fetchMock)).toHaveLength(2);
});

it("puts an address the API rejects on the email field", async () => {
  stubApi({ "/enquiries/token": TOKEN, "/enquiries": problem(422, "invalid_email") });
  const user = userEvent.setup();
  renderWithProviders(<Contact />);

  await fill(user);
  await act(() => user.click(submit()));

  await waitFor(() => expect(field("contact.email")).toHaveAccessibleDescription(el("contact.errEmail")));
  expect(field("contact.email")).toHaveFocus();
  expect(status()).toBeEmptyDOMElement();
});

it("fetches the time token when the form mounts", async () => {
  const fetchMock = stubApi({ "/enquiries/token": TOKEN });
  renderWithProviders(<Contact />);
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  expect(String(fetchMock.mock.calls[0]![0])).toBe("/api/v1/enquiries/token");
});

it("replaces a used or expired token once and sends again after its 3 s", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    let tokens = 0;
    const replies = [problem(422, "form_token_invalid"), new Response(null, { status: 204 })];
    const fetchMock = stubApi({
      "/enquiries/token": () => ({ ...TOKEN, token: `t${++tokens}` }),
      "/enquiries": () => replies.shift()!,
    });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderWithProviders(<Contact />);

    await fill(user);
    await user.click(submit());
    await act(() => vi.advanceTimersByTimeAsync(4_000));

    expect(await within(section()).findByRole("status")).toHaveTextContent(el("contact.sentTitle"));
    expect(posts(fetchMock).map(([, init]) => JSON.parse(String(init?.body)).form_token)).toEqual(["t1", "t2"]);
  } finally {
    vi.useRealTimers();
  }
});

it("does not resend after any other refusal", async () => {
  const fetchMock = stubApi({ "/enquiries/token": TOKEN, "/enquiries": problem(422, "consent_required") });
  const user = userEvent.setup();
  renderWithProviders(<Contact />);

  await fill(user);
  await user.click(submit());

  await waitFor(() => expect(status()).toHaveTextContent(el("contact.sendErr")));
  expect(posts(fetchMock)).toHaveLength(1);
});

it("links the English privacy note under /en", async () => {
  await i18n.changeLanguage("en");
  try {
    stubApi({});
    renderWithProviders(<Contact />, { route: "/en" });
    expect(screen.getByRole("link", { name: "privacy note" })).toHaveAttribute("href", "/en/legal/privacy");
    expect(screen.getByRole("checkbox")).toHaveAccessibleName(
      "I agree to you keeping these details for up to 12 months, only to reply to my message, as the privacy note explains.",
    );
  } finally {
    await i18n.changeLanguage("el");
  }
});
