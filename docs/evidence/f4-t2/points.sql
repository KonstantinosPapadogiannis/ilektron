-- Φ4-T2: the list query of GET /v1/handover/points?radius_km=10, as router.py sends it,
-- with its parameters written in (dc_50 = DC_50KW, radius_m = 10 km). Run on the dev database.
-- §1 the indexes; §2 the plan, without per-node timers (they cost more than the query over
-- its 6,000 inner loops); §3 the query itself, five times, timed by psql.
SELECT indexname, indexdef FROM pg_indexes WHERE tablename IN ('locations', 'handover_points') ORDER BY 1;
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, TIMING OFF)
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= 50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, 10000.0)
            GROUP BY l.id
        ) st
    ) s

    ORDER BY p.position;
\timing on
SELECT count(*) AS points, sum(stations) AS stations FROM (
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= 50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, 10000.0)
            GROUP BY l.id
        ) st
    ) s

    ORDER BY p.position
) q;
SELECT count(*) AS points, sum(stations) AS stations FROM (
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= 50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, 10000.0)
            GROUP BY l.id
        ) st
    ) s

    ORDER BY p.position
) q;
SELECT count(*) AS points, sum(stations) AS stations FROM (
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= 50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, 10000.0)
            GROUP BY l.id
        ) st
    ) s

    ORDER BY p.position
) q;
SELECT count(*) AS points, sum(stations) AS stations FROM (
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= 50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, 10000.0)
            GROUP BY l.id
        ) st
    ) s

    ORDER BY p.position
) q;
SELECT count(*) AS points, sum(stations) AS stations FROM (
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= 50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, 10000.0)
            GROUP BY l.id
        ) st
    ) s

    ORDER BY p.position
) q;
