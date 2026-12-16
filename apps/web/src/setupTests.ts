import "@testing-library/jest-dom/vitest";

import i18n from "@/i18n";

// Tests may switch to English. Each starts in Greek, reset before it renders: resetting after
// would re-render components that are still mounted (Vitest runs afterEach hooks in reverse).
beforeEach(async () => {
  await i18n.changeLanguage("el");
});
