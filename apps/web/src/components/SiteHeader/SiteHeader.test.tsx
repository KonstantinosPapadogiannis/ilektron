import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router-dom";

import { App } from "@/app/App";
import i18n from "@/i18n";
import { stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

function PathProbe() {
  return <output data-testid="path">{useLocation().pathname}</output>;
}

function renderAt(path: string) {
  return renderWithProviders(
    <>
      <App />
      <PathProbe />
    </>,
    { route: path },
  );
}

// The home page asks the API for its data; none of the endpoints exist yet.
beforeEach(() => {
  stubApi({});
});

it("renders the Greek shell at /", () => {
  renderAt("/");
  expect(screen.getByRole("banner")).toBeInTheDocument();
  expect(screen.getByRole("contentinfo")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "EL" })).toHaveAttribute("aria-pressed", "true");
  expect(document.documentElement.lang).toBe("el");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(i18n.t("home.h1a", { lng: "el" }));
});

it("switches to English and keeps the page", async () => {
  renderAt("/");
  await userEvent.click(screen.getByRole("button", { name: "EN" }));
  expect(screen.getByTestId("path")).toHaveTextContent("/en");
  expect(screen.getByRole("button", { name: "EN" })).toHaveAttribute("aria-pressed", "true");
  expect(document.documentElement.lang).toBe("en");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(i18n.t("home.h1a", { lng: "en" }));
});

it("shows a localized 404 for unknown paths", () => {
  renderAt("/en/nowhere");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Page not found");
});

it("points the skip link at the charging slip on the home page only", () => {
  const { unmount } = renderAt("/en/");
  const toPlan = screen.getByRole("link", { name: i18n.t("home.skipToPlan", { lng: "en" }) });
  expect(toPlan).toHaveAttribute("href", "#plan");
  expect(document.getElementById("plan")).toHaveAttribute("tabindex", "-1");
  unmount();

  renderAt("/nowhere");
  expect(screen.getByRole("link", { name: i18n.t("skip", { lng: "el" }) })).toHaveAttribute("href", "#main");
  expect(document.getElementById("plan")).toBeNull();
});

it("names the wordmark link with the word it shows, so a spoken «ilektron» finds it", () => {
  renderAt("/");
  const mark = screen.getByRole("link", { name: "ilektron, αρχική" });
  // The dotless ı is drawn by CSS; the text underneath is the plain word.
  expect(mark).toHaveTextContent(/^ilektron$/);
});
