import { homePath, localeFromPath, switchLocalePath } from "./index";

describe("localeFromPath", () => {
  it.each([
    ["/", "el"],
    ["/map", "el"],
    ["/en", "en"],
    ["/en/", "en"],
    ["/en/map", "en"],
    ["/english", "el"],
  ])("%s -> %s", (path, locale) => {
    expect(localeFromPath(path)).toBe(locale);
  });
});

describe("switchLocalePath", () => {
  it.each([
    ["/", "en", "/en"],
    ["/map", "en", "/en/map"],
    ["/en", "el", "/"],
    ["/en/map", "el", "/map"],
    ["/en/map", "en", "/en/map"],
    ["/map", "el", "/map"],
  ] as const)("%s to %s -> %s", (path, to, expected) => {
    expect(switchLocalePath(path, to)).toBe(expected);
  });
});

it("homePath", () => {
  expect(homePath("el")).toBe("/");
  expect(homePath("en")).toBe("/en");
});
