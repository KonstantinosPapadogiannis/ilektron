import { useEffect, useRef, useState, type RefObject } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useHandoverPoints } from "@/lib/api/queries";
import { formatNumber } from "@/lib/format";
import { airportCode } from "@/lib/logos";
import { BOARD_RADIUS_KM } from "@/lib/plan";
import { pointName } from "@/lib/planner";

import styles from "./PointsBoard.module.css";

interface PointsBoardProps {
  /** Asks the planner for the plan from this point. */
  onPlan: (pointId: string) => void;
}

/** The counts left to right, with the words a screen reader hears for each. */
const COUNTERS = [
  { field: "stations", cell: "points.cellAll" },
  { field: "dc_stations", cell: "points.cellDc" },
  { field: "dc_50kw_plus", cell: "points.cellFast" },
] as const;

/** Tiles per count; longer counts get more. */
const FLAP_WIDTH = 3;
/** One turn of a tile, as in the mockup. */
const TICK_MS = 70;

/** The tiles of a count, right-aligned on blank ones: 28 reads ["", "2", "8"]. */
const tiles = (n: number) => String(n).padStart(FLAP_WIDTH, " ").split("").map((d) => d.trim());

/** The rows the points will fill: some carry a code badge, and names run to different lengths, as real ones do. */
const GHOSTS = [
  { code: true, name: "" },
  { code: false, name: styles.blankB },
  { code: false, name: styles.blankC },
  { code: true, name: styles.blankD },
];

/** still: the tiles show their counts; armed: they read 0 until the board is seen; go: they turn. */
type Motion = "still" | "armed" | "go";

/** The mockup skips the turning without IntersectionObserver or when the reader asks for less motion. */
const canSpin = () =>
  typeof IntersectionObserver !== "undefined" && !globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Holds the tiles at 0 until the rows are in and the board scrolls into view, once. */
function useFlapMotion(target: RefObject<HTMLElement | null>, hasRows: boolean): Motion {
  const [motion, setMotion] = useState<Motion>(() => (canSpin() ? "armed" : "still"));

  useEffect(() => {
    const el = target.current;
    if (motion !== "armed" || !hasRows || !el) return;
    // A margin rather than the mockup's 35% threshold, which a board taller than the viewport never reaches.
    const io = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        io.disconnect();
        setMotion("go");
      },
      { rootMargin: "0px 0px -35% 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [motion, hasRows, target]);

  return motion;
}

interface FlapProps {
  digit: string;
  motion: Motion;
  /** Turns before the tile lands on its digit. */
  ticks: number;
  /** Wait before the first turn, in ms. */
  delay: number;
}

/** One split-flap tile: it turns through the digits from 1 and lands on its own. A blank tile never turns. */
function Flap({ digit, motion, ticks, delay }: FlapProps) {
  const [tick, setTick] = useState(0);
  const [landed, setLanded] = useState(false);
  const spins = motion !== "still" && digit !== "" && !landed;

  useEffect(() => {
    if (motion !== "go" || !spins) return;
    let n = 0;
    let timer: ReturnType<typeof setTimeout>;
    const step = () => {
      if (n === ticks) return setLanded(true);
      setTick(++n);
      timer = setTimeout(step, TICK_MS);
    };
    timer = setTimeout(step, delay);
    return () => clearTimeout(timer);
  }, [motion, spins, ticks, delay]);

  if (!spins) return <span className={styles.flap}>{digit}</span>;
  // Each turn is a new tile, so the flip starts over; the last digit lands without one.
  return (
    <span key={tick} className={tick ? `${styles.flap} ${styles.flipping}` : styles.flap}>
      {tick % 10}
    </span>
  );
}

/** The handover points on a departures board: chargers around each, and a plan from there. */
export function PointsBoard({ onPlan }: PointsBoardProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const points = useHandoverPoints();
  const board = useRef<HTMLDivElement>(null);

  // Nothing to list is a failure too: the board stays blank and offers the same retry.
  const failed = (points.isError && !points.data) || points.data?.length === 0;
  const rows = failed ? undefined : points.data;
  const motion = useFlapMotion(board, rows !== undefined);

  return (
    <section className={styles.points} id="points" aria-labelledby="points-title">
      <figure className={styles.photo}>
        <img src="/img/piraeus.jpg" width={2000} height={1125} loading="lazy" decoding="async" alt={t("points.photoAlt")} />
      </figure>
      <div className={`wrap ${styles.inner}`}>
        <div className={styles.intro}>
          <h2 id="points-title">{t("points.title")}</h2>
          <p>{t("points.text", { km: formatNumber(BOARD_RADIUS_KM, locale) })}</p>
        </div>

        <div ref={board} className={styles.board} role="table" aria-label={t("points.boardLabel")} aria-busy={!rows && !failed}>
          <div className={`${styles.row} ${styles.headRow}`} role="row">
            <span role="columnheader">{t("points.colPoint")}</span>
            <span role="columnheader">{t("points.colAll")}</span>
            <span role="columnheader">{t("points.colDc")}</span>
            <span role="columnheader">{t("points.colFast")}</span>
            <span role="columnheader" className="sr-only">
              {t("points.colAction")}
            </span>
          </div>

          <div role="rowgroup">
            {rows?.map((point, r) => {
              const name = pointName(point, locale);
              const code = airportCode(point.id);
              return (
                <div key={point.id} className={styles.row} role="row">
                  <span className={styles.name} role="cell">
                    {code && (
                      <span className={styles.code} aria-hidden="true">
                        {code}
                      </span>
                    )}
                    {name}
                  </span>
                  {COUNTERS.map(({ field, cell }, col) => (
                    <span key={field} className={styles.num} role="cell">
                      <span className="sr-only">{t(cell, { count: point[field] })}</span>
                      <span className={styles.tiles} aria-hidden="true">
                        {tiles(point[field]).map((digit, c) => (
                          <Flap
                            key={c}
                            digit={digit}
                            motion={motion}
                            // The mockup's timing: each row and column starts a little later, each tile turns a little longer.
                            ticks={4 + c * 2 + Math.min(r, 6)}
                            delay={r * 80 + col * 140}
                          />
                        ))}
                      </span>
                    </span>
                  ))}
                  <span role="cell">
                    <button
                      type="button"
                      className={styles.go}
                      aria-label={t("points.goLabel", { name })}
                      onClick={() => onPlan(point.id)}
                    >
                      {t("points.go")}
                    </button>
                  </span>
                </div>
              );
            })}

            {!rows && (
              <>
                <div className={styles.status} role="row">
                  <div role="cell" aria-colspan={5}>
                    <div className={styles.say} aria-live="polite">
                      {failed ? (
                        <>
                          <p className={styles.failTitle}>{t("points.failTitle")}</p>
                          <p>{t("points.failText")}</p>
                        </>
                      ) : (
                        <p>{t("points.loading")}</p>
                      )}
                    </div>
                    {failed && (
                      <button
                        type="button"
                        className={`btn ${styles.retry}`}
                        disabled={points.isFetching}
                        onClick={() => void points.refetch()}
                      >
                        {t("common.retry")}
                      </button>
                    )}
                  </div>
                </div>
                {/* The rows the points will fill. They sweep while the points are coming; failed, they stop as dashed outlines. */}
                <div className={styles.ghosts} aria-hidden="true">
                  {GHOSTS.map((ghost, i) => (
                    <div key={i} className={`${styles.row} ${styles.ghost}`}>
                      <span className={styles.name}>
                        {ghost.code && <span className={`${styles.g} ${styles.gCode}`} />}
                        <span className={`${styles.blank} ${ghost.name}`} />
                      </span>
                      {COUNTERS.map(({ field }) => (
                        <span key={field} className={styles.num}>
                          <span className={styles.tiles}>
                            {Array.from({ length: FLAP_WIDTH }, (_, c) => (
                              <span key={c} className={`${styles.flap} ${styles.g}`} />
                            ))}
                          </span>
                        </span>
                      ))}
                      <span className={`${styles.g} ${styles.gGo}`} />
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
