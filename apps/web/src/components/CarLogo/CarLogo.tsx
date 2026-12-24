import { CAR_TINTS, carLogo, scaledBox, slotMargin, tintFilterId } from "@/lib/logos";

import styles from "./CarLogo.module.css";

interface CarLogoProps {
  brand: string;
  /** Drawn smaller than the fleet table's slot, box and slot alike: the planner's list uses 0.72. */
  scale?: number;
  className?: string;
}

/** The make's logo, decorative next to its name (alt=""); nothing for a make with no logo on file. */
export function CarLogo({ brand, scale = 1, className }: CarLogoProps) {
  const logo = carLogo(brand);
  if (!logo) return null;
  const { w, h } = scaledBox(logo, scale);
  return (
    <img
      className={[styles.logo, logo.light && styles.light, logo.multiply && styles.multiply, className]
        .filter(Boolean)
        .join(" ")}
      src={logo.src}
      alt=""
      style={{
        width: w,
        height: h,
        margin: slotMargin({ w, h }, scale),
        filter: logo.tint && `url(#${tintFilterId(logo.tint)})`,
      }}
      loading="lazy"
      decoding="async"
    />
  );
}

/**
 * The fills for the logos drawn in their maker's colour, once a page: each keeps the file's shape (its
 * alpha) and floods it with the colour, so the file itself stays as delivered.
 */
export function LogoTints() {
  return (
    <svg className={styles.tints} width="0" height="0" aria-hidden="true">
      {CAR_TINTS.map((hex) => (
        <filter key={hex} id={tintFilterId(hex)} colorInterpolationFilters="sRGB">
          <feFlood floodColor={hex} />
          <feComposite in2="SourceAlpha" operator="in" />
        </filter>
      ))}
    </svg>
  );
}
