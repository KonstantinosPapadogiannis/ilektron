import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import type { HandoverPlan, PlanOption } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import type { Basemap, LonLat } from "@/lib/map/basemap";
import { plotPoints, stationLatLon, stationName } from "@/lib/plan";

import styles from "./Slip.module.css";

/** The search a plan request runs, drawn while it is out: around the handover point or the device. */
export interface MapSearch {
  at: LonLat;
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

  useEffect(() => {
    onActiveRef.current = onActive;
  });

  /** A pin's title: the row's name and its charging minutes. */
  const pinTitle = (o: PlanOption) =>
    `${stationName(o.station) ?? t("slip.stationFallback")} · ${formatNumber(o.charge.minutes, locale)} ${t("units.min")}`;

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

  const searchKey = search ? `${search.at.join(",")}@${search.km}` : null;

  useEffect(() => {
    if (!basemap) return;
    const off: (() => void)[] = [];
    pins.current = [];

    if (plan) {
      basemap.clearRing();
      const origin: LonLat = [plan.origin.lon, plan.origin.lat];
      off.push(basemap.place(marker(`${styles.pin} ${styles.pinOrigin}`, originLabel).element, origin));
      const stations = plan.options.map((o, i) => {
        const [lat, lon] = stationLatLon(o.station);
        const { element, pin } = marker(
          `${styles.pin} ${o.connector.current === "DC" ? styles.pinDc : styles.pinAc}`,
          pinTitle(o),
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
      const north = basemap.ring(search.at, search.km);
      off.push(basemap.place(marker(`${styles.pin} ${styles.pinOrigin}`, originLabel).element, search.at));
      const label = marker(styles.ringLabel ?? "", "", `${formatNumber(search.km, locale)} ${t("units.km")}`);
      off.push(basemap.place(label.element, north));
      basemap.frame([search.at], search.km);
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
          {plan.options.map((o, i) => (
            <span
              key={i}
              className={`${styles.pin} ${o.connector.current === "DC" ? styles.pinDc : styles.pinAc} ${active === i ? styles.pinActive : ""}`}
              style={{ ...at(plot.points[i + 1]!), zIndex: active === i ? plan.options.length + 1 : plan.options.length - i }}
              title={pinTitle(o)}
              onMouseEnter={() => onActive(i)}
              onMouseLeave={() => onActive(null)}
            >
              {i + 1}
            </span>
          ))}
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
