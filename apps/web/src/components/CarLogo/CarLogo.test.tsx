import { render } from "@testing-library/react";

import { CAR_TINTS, slotMargin, tintFilterId } from "@/lib/logos";

import { CarLogo, LogoTints } from "./CarLogo";

const img = (container: HTMLElement) => container.querySelector("img");

describe("CarLogo", () => {
  it("draws the make's file at its measured box, decorative, without the global max-width", () => {
    const { container } = render(<CarLogo brand="Renault" />);
    const logo = img(container);
    expect(logo).toHaveAttribute("src", "/logos/cars/renault.svg");
    expect(logo).toHaveAttribute("alt", "");
    expect(logo).toHaveAttribute("loading", "lazy");
    // The class that sets max-width: none, so a logo wider than its slot is not squeezed.
    expect(logo).toHaveClass("logo");
    expect(logo).not.toHaveClass("light", "multiply");
    expect(logo).toHaveStyle({ width: "24.5px", height: "32px" });
  });

  it("finds the make by its maker's spelling too", () => {
    expect(img(render(<CarLogo brand="Škoda" />).container)).toHaveAttribute("src", "/logos/cars/skoda.svg");
    expect(img(render(<CarLogo brand="Mercedes" />).container)).toHaveAttribute("src", "/logos/cars/mercedes.svg");
  });

  it("scales the box and the slot alike, with negative margins only where the logo is larger", () => {
    // Tesla's 48 × 48 box at 0.72 is 35 × 35, in a 40.32 × 23.04 slot: taller, not wider.
    const logo = img(render(<CarLogo brand="Tesla" scale={0.72} />).container);
    expect(logo).toHaveStyle({ width: "35px", height: "35px", marginTop: "-5.98px", marginLeft: "0px" });
    expect(slotMargin({ w: 35, h: 35 }, 0.72)).toBe("-5.98px 0px");
  });

  it("marks the logos drawn black on light grounds, and the ones drawn on white", () => {
    expect(img(render(<CarLogo brand="Tesla" />).container)).toHaveClass("logo", "light");
    expect(img(render(<CarLogo brand="Peugeot" />).container)).toHaveClass("logo", "multiply");
  });

  it("fills a tinted logo with its maker's colour, through the page's filter", () => {
    const logo = img(render(<CarLogo brand="Hyundai" />).container);
    // jsdom writes the url quoted, the browser as given.
    expect(logo?.getAttribute("style")).toMatch(new RegExp(`filter: url\\("?#${tintFilterId("#002C5F")}"?\\)`));
    expect(img(render(<CarLogo brand="Renault" />).container)?.getAttribute("style")).not.toContain("filter");
  });

  it("draws nothing for a make with no logo on file", () => {
    expect(render(<CarLogo brand="Test Make" />).container).toBeEmptyDOMElement();
  });
});

describe("LogoTints", () => {
  it("renders one hidden filter for every tint, with the id CarLogo points at", () => {
    const { container } = render(<LogoTints />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("aria-hidden", "true");
    const filters = [...container.querySelectorAll("filter")];
    expect(filters.map((f) => f.id)).toEqual(CAR_TINTS.map(tintFilterId));
    expect(filters.map((f) => f.querySelector("feFlood")?.getAttribute("flood-color"))).toEqual([...CAR_TINTS]);
    expect(CAR_TINTS.length).toBeGreaterThan(0);
  });
});
