import { useMemo, useRef, useState } from "react";

import { Contact } from "@/components/Contact/Contact";
import { Drivers } from "@/components/Drivers/Drivers";
import { Fleet } from "@/components/Fleet/Fleet";
import { Hero } from "@/components/Hero/Hero";
import { Networks } from "@/components/Networks/Networks";
import { Planner, type PlannerHandle, type PlanTrigger } from "@/components/Planner/Planner";
import { PointsBoard } from "@/components/PointsBoard/PointsBoard";
import { Slip, type SlipPhase } from "@/components/Slip/Slip";
import { useFleetVehicles, useHandoverPlan, useHandoverPoints } from "@/lib/api/queries";
import { PLAN_RADIUS_KM, planRequest, WIDE_RADIUS_KM } from "@/lib/plan";
import type { PlanQuery } from "@/lib/planner";

export function Home() {
  const planner = useRef<PlannerHandle>(null);
  const slip = useRef<HTMLElement>(null);
  const [query, setQuery] = useState<PlanQuery | null>(null);
  const [radiusKm, setRadiusKm] = useState(PLAN_RADIUS_KM);
  const [locating, setLocating] = useState(false);

  const request = useMemo(() => (query ? planRequest(query, radiusKm) : null), [query, radiusKm]);
  const plan = useHandoverPlan(request);
  const points = useHandoverPoints();
  const vehicles = useFleetVehicles();
  const listsFailed = (points.isError && !points.data) || (vehicles.isError && !vehicles.data);

  const phase: SlipPhase = locating
    ? "locating"
    : plan.isFetching
      ? "computing"
      : plan.isError
        ? "error"
        : plan.data
          ? "done"
          : listsFailed
            ? "listsFailed"
            : "waiting";

  function onPlan(next: PlanQuery, trigger: PlanTrigger) {
    setQuery(next);
    setRadiusKm(PLAN_RADIUS_KM);
    // A plan the user asked for brings the slip into view; the one made on load does not.
    if (trigger === "user") {
      slip.current?.scrollIntoView?.({ block: "start" });
      slip.current?.focus({ preventScroll: true });
    }
  }

  return (
    <>
      <Hero>
        <Planner
          ref={planner}
          autoPlan
          busy={plan.isFetching}
          onPlan={onPlan}
          onLocatingChange={setLocating}
        />
      </Hero>
      <Slip
        ref={slip}
        phase={phase}
        query={query}
        radiusKm={radiusKm}
        plan={plan.data}
        error={plan.error}
        onRetry={() => void plan.refetch()}
        onRetryLists={() => {
          if (points.isError && !points.data) void points.refetch();
          if (vehicles.isError && !vehicles.data) void vehicles.refetch();
        }}
        onWiden={() => setRadiusKm(WIDE_RADIUS_KM)}
      />
      {/* A point picked on the board or a model picked in the fleet list goes through the planner,
          so the form shows what the slip plans. */}
      <PointsBoard onPlan={(point) => planner.current?.plan({ point })} />
      <Fleet onPlan={(vehicle) => planner.current?.plan({ vehicle })} />
      <Networks />
      <Drivers />
      <Contact />
    </>
  );
}
