"""Greece's box, as the old planner bounded an origin (ev-charging-station-monitor).

Every visible station lies inside it (4,345 of 4,345 on 24/12/2026), so a place
outside is a mistake, not a trip. The two ranges do not overlap: a pair sent as
lat,lon where lon,lat is asked for, or the other way round, always falls outside.
"""

MIN_LAT, MAX_LAT = 34.0, 42.0
MIN_LON, MAX_LON = 19.0, 30.0
