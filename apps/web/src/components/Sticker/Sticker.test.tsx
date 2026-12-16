import { screen } from "@testing-library/react";

import i18n from "@/i18n";
import { never, stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Sticker } from "./Sticker";

it("holds the number's place while the count loads", () => {
  stubApi({ "/stations/summary": never });
  const { container } = renderWithProviders(<Sticker />);
  const sticker = container.firstElementChild;
  expect(sticker).toHaveAttribute("aria-busy", "true");
  expect(sticker?.querySelector("strong")).toBeNull();
  expect(screen.getByText(i18n.t("hero.sticker"))).toBeInTheDocument();
});

it.each([
  ["el", "/", "4.591"],
  ["en", "/en", "4,591"],
] as const)("prints the live count in %s", async (lng, route, shown) => {
  await i18n.changeLanguage(lng);
  stubApi({ "/stations/summary": { total: 4591 } });
  const { container } = renderWithProviders(<Sticker />, { route });
  expect(await screen.findByText(shown)).toBeInTheDocument();
  expect(screen.getByText(i18n.t("hero.sticker"))).toBeInTheDocument();
  expect(container.firstElementChild).toHaveAttribute("aria-busy", "false");
});

it("says so when the count does not load", async () => {
  stubApi({});
  const { container } = renderWithProviders(<Sticker />);
  expect(await screen.findByText(i18n.t("common.loadFail"))).toBeInTheDocument();
  expect(container.querySelector("strong")).toBeNull();
  expect(container.firstElementChild).toHaveAttribute("aria-busy", "false");
});
