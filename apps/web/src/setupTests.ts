import "@testing-library/jest-dom/vitest";

import i18n from "@/i18n";

// jsdom has no WebGL, so the slip's map always falls back to the plain pin plot in tests.
vi.mock("@/lib/map/basemap", () => ({
  createBasemap: () => Promise.reject(new Error("No WebGL in jsdom")),
}));

// Tests may switch to English. Each starts in Greek, reset before it renders: resetting after
// would re-render components that are still mounted (Vitest runs afterEach hooks in reverse).
beforeEach(async () => {
  await i18n.changeLanguage("el");
  // The contact form keeps a draft per tab; each test starts with an empty one.
  sessionStorage.clear();
});
