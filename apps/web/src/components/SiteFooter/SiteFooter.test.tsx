import { screen, within } from "@testing-library/react";

import i18n from "@/i18n";
import { renderWithProviders } from "@/test/providers";

import { SiteFooter } from "./SiteFooter";

it("credits every source of data and photos, with its licence page", () => {
  renderWithProviders(<SiteFooter />);
  const footer = screen.getByRole("contentinfo");
  for (const [name, href] of [
    ["ΜΥΦΑΗ", "https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/"],
    ["Open EV Data", "https://github.com/KilowattApp/open-ev-data"],
    ["OpenStreetMap", "https://www.openstreetmap.org/copyright"],
    ["Protomaps", "https://protomaps.com"],
    ["Φωτογραφίες Unsplash", "https://unsplash.com/license"],
  ]) {
    expect(within(footer).getByRole("link", { name })).toHaveAttribute("href", href);
  }
  expect(footer).toHaveTextContent("CC BY 4.0");
  expect(footer).toHaveTextContent(i18n.t("footer.live"));
});

it("points the product links at the page in its language", async () => {
  await i18n.changeLanguage("en");
  renderWithProviders(<SiteFooter />, { route: "/en" });
  expect(screen.getByRole("link", { name: "Charging plan" })).toHaveAttribute("href", "/en#plan");
});
