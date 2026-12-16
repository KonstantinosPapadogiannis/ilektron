import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";

import { App } from "@/app/App";
import i18n from "@/i18n";

function PathProbe() {
  return <output data-testid="path">{useLocation().pathname}</output>;
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      <PathProbe />
    </MemoryRouter>,
  );
}

afterEach(async () => {
  await i18n.changeLanguage("el");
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

it("credits every data source in the footer", () => {
  renderAt("/");
  const footer = screen.getByRole("contentinfo");
  for (const name of ["ΜΥΦΑΗ", "Open EV Data", "OpenStreetMap"]) {
    expect(footer).toHaveTextContent(name);
  }
  expect(footer).toHaveTextContent("CC BY 4.0");
});
