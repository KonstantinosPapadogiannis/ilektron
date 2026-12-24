import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import { CarLogo } from "@/components/CarLogo/CarLogo";
import { useLocale } from "@/i18n/useLocale";
import { useVehicleSearch } from "@/lib/api/queries";
import type { Vehicle, VehicleList } from "@/lib/api/types";
import { brandName, vehicleName } from "@/lib/fleet";
import { formatNumber } from "@/lib/format";
import {
  estimated,
  modelName,
  SEARCH_DEBOUNCE_MS,
  SEARCH_LIMIT,
  searchRows,
  type SearchRows,
} from "@/lib/vehicleSearch";
import forms from "@/styles/forms.module.css";

import styles from "./VehicleSearch.module.css";

/** The list draws the fleet table's logos at this size, to fit its 40 px slot. */
const LOGO_SCALE = 0.72;
const GROUPS = ["checked", "catalogue"] as const;

/**
 * closed; browse: the checked models, before a word is typed; loading: a search on its way (the last
 * answer's rows stay, else grey rows); results; none: nothing matched; error: the search failed.
 */
type Mode = "closed" | "browse" | "loading" | "results" | "none" | "error";

/** The highest DC power the model takes: its max figure, else its curve's peak; null without DC. */
function dcKw(v: Vehicle): number | null {
  if (v.dc_max_kw != null) return v.dc_max_kw;
  return v.dc_curve?.length ? Math.max(...v.dc_curve.map((p) => p.kw)) : null;
}

interface VehicleSearchProps {
  /** Prefix for the ids of the field's parts. */
  id: string;
  /** The checked models in name order; undefined until they load. */
  fleet: readonly Vehicle[] | undefined;
  /** The checked models are loading: the field waits, drawn with the planner's sweep. */
  pending: boolean;
  /** The checked models did not load: the field is a dashed blank. */
  failed: boolean;
  value: Vehicle | null;
  onChange: (vehicle: Vehicle) => void;
  /** More ids for the field's description, after its own help. */
  describedBy?: string;
  className?: string;
}

/**
 * The planner's vehicle field: an editable ARIA 1.2 combobox with list autocomplete over the whole
 * catalogue, ported from the approved mockup (design/mockup-planner-search/). Down and Alt+Down open
 * the checked models, typing searches the catalogue, Up and Down move, Enter chooses, Escape and Tab
 * close and put the chosen vehicle back. Closed, Enter sends the planner's form.
 */
export function VehicleSearch({
  id,
  fleet,
  pending,
  failed,
  value,
  onChange,
  describedBy,
  className,
}: VehicleSearchProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const [open, setOpen] = useState<"closed" | "browse" | "search">("closed");
  // What the reader typed; null shows the chosen vehicle's name.
  const [text, setText] = useState<string | null>(null);
  // The words searched for, SEARCH_DEBOUNCE_MS after the last key.
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(-1);
  // The last answer with rows, kept on screen while the next one loads.
  const [kept, setKept] = useState<{ query: string; data: VehicleList } | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLDivElement>(null);

  const checked = fleet ?? [];
  const typed = open === "search" ? (text ?? "").trim() : "";
  const search = useVehicleSearch(open === "search" ? query : "");
  // The answer for the words in the field, once the field has stopped changing.
  const data = open === "search" && typed === query ? search.data : undefined;
  const answer = data && searchRows(checked, data.items, query);
  const rowCount = (r: SearchRows) => r.checked.length + r.catalogue.length;

  let mode: Mode;
  if (open === "closed") mode = "closed";
  else if (open === "browse") mode = "browse";
  else if (answer) mode = rowCount(answer) ? "results" : "none";
  else if (typed === query && search.isError && !search.isFetching) mode = "error";
  else mode = "loading";

  // Stored during render, as React allows for state derived from the previous render.
  if (mode === "results" && data && kept?.data !== data) setKept({ query, data });
  if ((mode === "none" || mode === "error") && kept) setKept(null);

  let rows: SearchRows | null = null;
  if (mode === "browse") rows = { checked: [...checked], catalogue: [], more: false };
  else if (mode === "results") rows = answer ?? null;
  else if (mode === "loading" && kept) rows = searchRows(checked, kept.data.items, kept.query);
  const options = rows ? [...rows.checked, ...rows.catalogue] : [];
  const optionId = (v: Vehicle) => `${id}-o-${v.id}`;
  const current = options[active];
  const activeId = current && optionId(current);

  useEffect(() => {
    if (open !== "search" || typed === query) return;
    const timer = setTimeout(() => setQuery(typed), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [open, typed, query]);

  // The active row in view; a new answer starts at its top.
  useEffect(() => {
    const row = activeId ? document.getElementById(activeId) : null;
    if (row) row.scrollIntoView?.({ block: "nearest" });
    else if (list.current) list.current.scrollTop = 0;
  }, [activeId, mode, data, kept]);

  const labelId = `${id}-label`;
  const inputId = `${id}-input`;
  const listId = `${id}-list`;
  const helpId = `${id}-help`;
  const fmt = (n: number, digits = 0) => formatNumber(n, locale, digits);
  const count = (n: number) => t("planner.search.count", { count: n });
  const more = t("planner.search.more", { count: SEARCH_LIMIT });

  // A new answer only: moving through the list is announced by the row itself.
  let status = "";
  if (mode === "browse") status = count(checked.length);
  else if (mode === "loading") status = t("planner.search.searching");
  else if (mode === "results") status = rows?.more ? `${count(options.length)} ${more}` : count(options.length);
  else if (mode === "none") status = t("planner.search.none", { query });
  else if (mode === "error") status = t("planner.search.fail");

  function close() {
    setOpen("closed");
    setText(null);
    setQuery("");
    setKept(null);
    setActive(-1);
  }

  function browse(to = -1) {
    setOpen("browse");
    setQuery("");
    setKept(null);
    setActive(to);
  }

  function choose(v: Vehicle) {
    onChange(v);
    close();
  }

  function move(to: number) {
    if (!options.length) return;
    setActive(to < 0 ? -1 : Math.min(to, options.length - 1));
  }

  function edit(next: string) {
    setText(next);
    setActive(-1);
    if (next.trim()) setOpen("search");
    else browse();
  }

  function retry() {
    // The field takes the focus back first, so the button that goes away does not drop it.
    input.current?.focus();
    void search.refetch();
  }

  function keyDown(e: KeyboardEvent<HTMLInputElement>) {
    const isOpen = mode !== "closed";
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!isOpen) browse(e.altKey ? -1 : 0);
      else if (!e.altKey) move(active + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!isOpen) browse(checked.length - 1);
      else move(active - 1);
    } else if (e.key === "Enter") {
      if (!isOpen) return; // the planner's form sends, with the chosen vehicle
      e.preventDefault();
      if (current) choose(current);
    } else if (e.key === "Escape") {
      if (isOpen) e.preventDefault();
      close();
    } else if (e.key === "Tab") {
      if (mode === "error" && !e.shiftKey) return; // on to the retry button, inside the field
      close();
    }
  }

  const option = (v: Vehicle, index: number) => {
    const est = estimated(v);
    const kw = dcKw(v);
    return (
      <li
        key={v.id}
        role="option"
        id={optionId(v)}
        aria-selected={value?.id === v.id}
        className={`${styles.opt} ${index === active ? styles.active : ""}`}
        onClick={() => {
          choose(v);
          input.current?.focus();
        }}
      >
        <span className={styles.logo}>
          <CarLogo brand={v.brand} scale={LOGO_SCALE} />
        </span>
        <span className={styles.name}>
          <span className={styles.brand}>{brandName(v.brand)}</span>
          <span className={styles.model}>{modelName(v)}</span>
          {(v.release_year != null || est) && (
            <span className={styles.meta}>
              {v.release_year != null && <span>{v.release_year}</span>}
              {est && <span className={styles.est}>{t("fleet.curveEst")}</span>}
            </span>
          )}
        </span>
        <span className={styles.nums}>
          <span>
            {fmt(v.usable_kwh, 1)}
            <small>kWh</small>
          </span>
          {kw == null ? (
            <span className={styles.ac}>{t("common.acOnly")}</span>
          ) : (
            <span>
              {fmt(kw)}
              <small>{t("planner.search.dc")}</small>
            </span>
          )}
        </span>
      </li>
    );
  };

  return (
    <div
      className={[forms.field, styles.search, className].filter(Boolean).join(" ")}
      data-open={mode !== "closed" || undefined}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) close();
      }}
    >
      <label id={labelId} htmlFor={inputId}>
        {t("planner.car")}
      </label>
      <div className={styles.box}>
        <input
          ref={input}
          id={inputId}
          name="vehicle"
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={mode !== "closed" && options.length > 0}
          aria-controls={listId}
          aria-activedescendant={activeId}
          aria-describedby={[helpId, describedBy].filter(Boolean).join(" ")}
          aria-busy={pending}
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
          disabled={!fleet}
          placeholder={pending ? t("planner.loadingCars") : failed ? t("planner.notLoaded") : undefined}
          value={text ?? (value ? vehicleName(value) : "")}
          onChange={(e) => edit(e.target.value)}
          onFocus={(e) => e.currentTarget.select()}
          onClick={() => {
            if (mode === "closed") browse();
          }}
          onKeyDown={keyDown}
        />
        <svg className={styles.chev} width="12" height="8" viewBox="0 0 12 8" aria-hidden="true">
          <path d="M1 1.5l5 5 5-5" fill="none" stroke="#000" strokeWidth="2" />
        </svg>
      </div>
      <span id={helpId} className="sr-only">
        {t("planner.search.help")}
      </span>

      {/* A press in the list keeps the focus in the field; a click on a row then chooses it. */}
      <div
        className={styles.pop}
        hidden={mode === "closed"}
        onMouseDown={(e) => {
          if (!(e.target as Element).closest("button")) e.preventDefault();
        }}
      >
        <p className={styles.prompt} hidden={mode !== "browse"}>
          {t("planner.search.prompt")}
        </p>
        <div className={styles.skel} aria-hidden="true" hidden={!(mode === "loading" && !rows)}>
          {[0, 1, 2].map((i) => (
            <div key={i}>
              <i />
              <i />
              <i />
            </div>
          ))}
        </div>
        <div
          ref={list}
          role="listbox"
          id={listId}
          className={styles.scroll}
          aria-labelledby={labelId}
          aria-busy={mode === "loading"}
          hidden={!rows}
        >
          {rows &&
            GROUPS.map((key) => {
              const group = rows[key];
              const offset = key === "checked" ? 0 : rows.checked.length;
              return (
                group.length > 0 && (
                  <ul key={key} role="group" className={styles.group} aria-labelledby={`${id}-g-${key}`}>
                    <li role="presentation" className={styles.head} id={`${id}-g-${key}`}>
                      {t(`planner.search.${key}`)}
                    </li>
                    {group.map((v, i) => option(v, offset + i))}
                  </ul>
                )
              );
            })}
        </div>
        <p className={styles.more} hidden={!rows?.more}>
          {more}
        </p>
        {mode === "none" && (
          <div className={styles.note}>
            <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
              <circle className={styles.glass} cx="8.5" cy="8.5" r="6" />
              <path className={styles.glass} d="M13 13l5 5" />
            </svg>
            <p>
              <b>{t("planner.search.none", { query })}</b>
              {t("planner.search.noneWhy")}
            </p>
          </div>
        )}
        {mode === "error" && (
          <div className={`${styles.note} ${styles.fail}`}>
            <svg className={styles.mark} viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
              <circle cx="10" cy="10" r="10" />
              <path d="M10 4.5v7" stroke="#fff" strokeWidth="2.4" />
              <circle cx="10" cy="15" r="1.4" fill="#fff" />
            </svg>
            <p>
              <b>{t("planner.search.fail")}</b>
              {t("planner.search.failWhy", { name: value ? vehicleName(value) : "" })}
            </p>
            <button type="button" className="btn btn--line" onClick={retry}>
              {t("common.retry")}
            </button>
          </div>
        )}
      </div>
      <div className="sr-only" role="status">
        {status}
      </div>
    </div>
  );
}
