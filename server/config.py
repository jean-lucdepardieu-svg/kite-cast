"""Shared constants for the KiteCast history backend.

These are ported verbatim from the CONFIG/constants block of ``windmap.html`` so the
backend records the exact same spots, sources and units the map already shows. Keep the
two in sync: spot ids here MUST match the marker keys the page uses (official ids, ``cv-*``
cove ids, Synoptic STIDs) so ``/api/history?spot=<id>`` joins cleanly to a marker.
"""

import os

# Synoptic public token (PWS layer). Set it in the environment so it is not committed:
#   export SYNOPTIC_TOKEN=your_token
SYNOPTIC_TOKEN = os.environ.get("SYNOPTIC_TOKEN", "")

# Fairfield County, CT framing (decimal degrees).
COUNTY_BBOX = {"minLat": 40.98, "maxLat": 41.55, "minLng": -73.73, "maxLng": -73.03}

# How long history is retained, and how often the page/poller refresh.
RETENTION_HOURS = 24
POLL_MINUTES = 5

# Unit conversions (match windmap.html).
MS_TO_KN = 1.94384
KMH_TO_KN = 0.539957

# Verified official stations. ``src`` selects the fetcher; buoys (ndbc) are offline and
# carry no live value, so the poller skips them — same as the map.
OFFICIAL_STATIONS = [
    {"id": "KBDR", "name": "Sikorsky Memorial Airport (Stratford/Bridgeport)",
     "lat": 41.1635, "lng": -73.1262, "kind": "official", "src": "nws"},
    {"id": "KDXR", "name": "Danbury Municipal Airport",
     "lat": 41.3715, "lng": -73.4822, "kind": "official", "src": "nws"},
    {"id": "8467150", "name": "Bridgeport, CT — NOAA PORTS",
     "lat": 41.1740, "lng": -73.1810, "kind": "official", "src": "coops"},
    {"id": "44040", "name": "Western Long Island Sound (NDBC)",
     "lat": 40.9560, "lng": -73.5800, "kind": "offline", "src": "ndbc"},
    {"id": "44039", "name": "Central Long Island Sound (NDBC)",
     "lat": 41.1380, "lng": -72.6550, "kind": "offline", "src": "ndbc"},
    {"id": "44022", "name": "Execution Rocks (NDBC, W. Long Island Sound)",
     "lat": 40.8830, "lng": -73.7280, "kind": "offline", "src": "ndbc"},
]

# Coastal cove wind-vector points, ordered west -> east. Source: Open-Meteo.
COVES = [
    {"id": "cv-captain-harbor",    "name": "Captain Harbor",            "town": "Greenwich",            "lat": 41.0010, "lng": -73.6259},
    {"id": "cv-cos-cob",           "name": "Cos Cob Harbor",            "town": "Greenwich",            "lat": 41.0250, "lng": -73.5958},
    {"id": "cv-greenwich-cove",    "name": "Greenwich Cove",            "town": "Greenwich",            "lat": 41.0176, "lng": -73.5746},
    {"id": "cv-stamford-harbor",   "name": "Stamford Harbor",           "town": "Stamford",             "lat": 41.0383, "lng": -73.5467},
    {"id": "cv-westcott-cove",     "name": "Westcott Cove",             "town": "Stamford",             "lat": 41.0354, "lng": -73.5185},
    {"id": "cv-holly-pond",        "name": "Holly Pond",                "town": "Stamford/Darien",      "lat": 41.0440, "lng": -73.4990},
    {"id": "cv-five-mile-river",   "name": "Five Mile River",           "town": "Darien/Norwalk",       "lat": 41.0650, "lng": -73.4450},
    {"id": "cv-wilson-cove",       "name": "Wilson Cove",               "town": "Norwalk",              "lat": 41.0708, "lng": -73.4303},
    {"id": "cv-norwalk-harbor",    "name": "Norwalk Harbor",            "town": "Norwalk",              "lat": 41.0901, "lng": -73.4092},
    {"id": "cv-saugatuck",         "name": "Saugatuck Harbor",          "town": "Westport",             "lat": 41.1050, "lng": -73.3680},
    {"id": "cv-sherwood",          "name": "Sherwood Mill Pond",        "town": "Westport",             "lat": 41.1158, "lng": -73.3289},
    {"id": "cv-southport",         "name": "Southport Harbor",          "town": "Fairfield",            "lat": 41.1247, "lng": -73.2881},
    {"id": "cv-ash-creek",         "name": "Ash Creek",                 "town": "Fairfield/Bridgeport", "lat": 41.1426, "lng": -73.2323},
    {"id": "cv-black-rock",        "name": "Black Rock Harbor",         "town": "Bridgeport",           "lat": 41.1487, "lng": -73.2201},
    {"id": "cv-bridgeport-harbor", "name": "Bridgeport Harbor",         "town": "Bridgeport",           "lat": 41.1567, "lng": -73.1797},
    {"id": "cv-lewis-gut",         "name": "Lewis Gut / Great Meadows", "town": "Stratford",            "lat": 41.1600, "lng": -73.1300},
    {"id": "cv-housatonic",        "name": "Housatonic River mouth",    "town": "Stratford",            "lat": 41.1650, "lng": -73.1070},
]

# A descriptive User-Agent is REQUIRED by api.weather.gov; requests without one are
# rejected. Include a contact per NWS guidance.
NWS_USER_AGENT = "KiteCast/1.0 (Fairfield County wind map; contact: admin@example.com)"
