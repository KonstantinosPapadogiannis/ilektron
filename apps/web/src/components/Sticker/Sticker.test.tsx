import { screen, waitFor } from "@testing-library/react";

import i18n from "@/i18n";
import { never, stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Sticker } from "./Sticker";

it("stays off the photo while the count loads", () => {
  stubApi({ "/stations/summary": never });
  const { container } = renderWithProviders(<Sticker />);
  expect(container).toBeEmptyDOMElement();
});

it.each([
  ["el", "/", "4.591"],
  ["en", "/en", "4,591"],
] as const)("prints the live count in %s", async (lng, route, shown) => {
  await i18n.changeLanguage(lng);
  stubApi({ "/stations/summary": { total_stations: 4591 } });
  renderWithProviders(<Sticker />, { route });
  expect(await screen.findByText(shown)).toBeInTheDocument();
  expect(screen.getByText(i18n.t("hero.sticker"))).toBeInTheDocument();
});

it("never appears when the count does not load", async () => {
  const fetchMock = stubApi({});
  const { container } = renderWithProviders(<Sticker />);
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  // Let the failed query settle before looking.
  await new Promise((r) => setTimeout(r, 0));
  expect(container).toBeEmptyDOMElement();
  expect(screen.queryByText(i18n.t("common.loadFail"))).toBeNull();
});
