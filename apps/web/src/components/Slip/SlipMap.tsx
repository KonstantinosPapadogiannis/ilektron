import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import type { HandoverPlan } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import type { Basemap, LonLat } from "@/lib/map/basemap";
import { plotPoints, stationLatLon, stationName } from "@/lib/plan";

import styles from "./Slip.module.css";

/** The search a plan request runs, drawn while it is out. */
export interface MapSearch {
  /** Set when the origin is a handover point; its position is known once a plan from it has come back. */
  pointId?: string;
  /** Set when the origin is the device's position. */
  at?: LonLat;
  km: number;
}

interface SlipMapProps {
  plan: HandoverPlan | undefined;
  search: MapSearch | null;
  originLabel: string;
  /** Rank of the row under the pointer or focus, whose pin stands out. */
  active: number | null;
  onActive: (rank: number | null) => void;
}

/**
 * A pin inside the element MapLibre moves. MapLibre writes its own transform on that element, so
 * the pin keeps its rotation and its scale when active.
 */
function marker(className: string, title: string, label = "") {
  const element = document.createElement("span");
  element.setAttribute("aria-hidden", "true");
  // MapLibre stacks markers in insertion order; set on the origin, this keeps it above nearby pins.
  if (className.includes(styles.pinOrigin!)) element.style.zIndex = "1";
  const pin = document.createElement("span");
  pin.className = className;
  pin.title = title;
  pin.textContent = label;
  element.append(pin);
  return { element, pin };
}

/**
 * The plan on our own basemap (ADR 0003). Without WebGL or the tiles, the pins keep their true
 * relative positions on a plain plot. The list carries the same information, so the pins are
 * hidden from screen readers.
 */
export function SlipMap({ plan, search, originLabel, active, onActive }: SlipMapProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const canvas = useRef<HTMLDivElement>(null);
  const [basemap, setBasemap] = useState<Basemap | null>(null);
  const [failed, setFailed] = useState(false);
  const pins = useRef<HTMLElement[]>([]);
  const onActiveRef = useRef(onActive);
  /** Handover points have no coordinates in /handover/points; a plan's origin tells us where one is. */
  const origins = useRef(new Map<string, LonLat>());

  useEffect(() => {
    onActiveRef.current = onActive;
  });

  useEffect(() => {
    const container = canvas.current;
    if (!container) return;
    let created: Basemap | undefined;
    let cancelled = false;
    const text = {
      title: t("slip.mapKeys"),
      zoomIn: t("slip.mapZoomIn"),
      zoomOut: t("slip.mapZoomOut"),
      scrollWindows: t("slip.mapScrollWindows"),
      scrollMac: t("slip.mapScrollMac"),
      touch: t("slip.mapTouch"),
    };
    import("@/lib/map/basemap")
      .then(({ createBasemap }) => createBasemap(container, locale, text))
      .then((map) => {
        if (cancelled) map.remove();
        else {
          created = map;
          setBasemap(map);
        }
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
      created?.remove();
      setBasemap(null);
    };
  }, [locale, t]);

  const searchKey = search ? `${search.pointId ?? search.at?.join(",")}@${search.km}` : null;

  useEffect(() => {
    if (!basemap) return;
    const off: (() => void)[] = [];
    pins.current = [];

    if (plan) {
      basemap.clearRing();
      const origin: LonLat = [plan.origin.lon, plan.origin.lat];
      if (plan.origin.id) origins.current.set(plan.origin.id, origin);
      off.push(basemap.place(marker(`${styles.pin} ${styles.pinOrigin}`, originLabel).element, origin));
      const stations = plan.options.map((o, i) => {
        const [lat, lon] = stationLatLon(o.station);
        const name = stationName(o.station, locale) ?? t("slip.stationFallback");
        const { element, pin } = marker(
          `${styles.pin} ${o.current === "DC" ? styles.pinDc : styles.pinAc}`,
          `${name} · ${formatNumber(o.minutes, locale)} ${t("units.min")}`,
          String(i + 1),
        );
        pin.addEventListener("mouseenter", () => onActiveRef.current(i));
        pin.addEventListener("mouseleave", () => onActiveRef.current(null));
        pins.current.push(pin);
        off.push(basemap.place(element, [lon, lat]));
        return [lon, lat] as LonLat;
      });
      basemap.frame([origin, ...stations]);
    } else if (search) {
      const center = search.at ?? (search.pointId ? origins.current.get(search.pointId) : undefined);
      if (center) {
        const north = basemap.ring(center, search.km);
        off.push(basemap.place(marker(`${styles.pin} ${styles.pinOrigin}`, originLabel).element, center));
        const label = marker(styles.ringLabel ?? "", "", `${formatNumber(search.km, locale)} ${t("units.km")}`);
        off.push(basemap.place(label.element, north));
        basemap.frame([center], search.km);
      } else basemap.clearRing();
    } else basemap.clearRing();

    return () => off.forEach((remove) => remove());
    // searchKey stands for `search`, which is a new object on every render.
  }, [basemap, plan, searchKey, originLabel, locale, t]);

  useEffect(() => {
    pins.current.forEach((pin, i) => {
      pin.classList.toggle(styles.pinActive!, active === i);
      // The active pin comes to the front, above the origin too.
      if (pin.parentElement) pin.parentElement.style.zIndex = active === i ? "2" : "";
    });
  }, [active, basemap, plan]);

  const plot =
    failed && plan
      ? plotPoints([[plan.origin.lat, plan.origin.lon], ...plan.options.map((o) => stationLatLon(o.station))])
      : null;

  return (
    <div className={styles.map} role="region" aria-label={t("slip.mapLabel")}>
      <div ref={canvas} className={`${styles.canvas} ${basemap ? styles.canvasReady : ""}`} />
      {plan && plot && (
        <div className={styles.plot} style={{ "--ratio": plot.ratio } as CSSProperties} aria-hidden="true">
          <span className={`${styles.pin} ${styles.pinOrigin}`} style={at(plot.points[0]!)} title={originLabel} />
          {plan.options.map((o, i) => {
            const name = stationName(o.station, locale) ?? t("slip.stationFallback");
            return (
              <span
                key={i}
                className={`${styles.pin} ${o.current === "DC" ? styles.pinDc : styles.pinAc} ${active === i ? styles.pinActive : ""}`}
                style={{ ...at(plot.points[i + 1]!), zIndex: active === i ? plan.options.length + 1 : plan.options.length - i }}
                title={`${name} · ${formatNumber(o.minutes, locale)} ${t("units.min")}`}
                onMouseEnter={() => onActive(i)}
                onMouseLeave={() => onActive(null)}
              >
                {i + 1}
              </span>
            );
          })}
        </div>
      )}
      <p className={styles.credit}>
        <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
          {t("slip.mapCredit")}
        </a>
      </p>
    </div>
  );
}

const at = ({ x, y }: { x: number; y: number }): CSSProperties => ({ left: `${x}%`, top: `${y}%` });
