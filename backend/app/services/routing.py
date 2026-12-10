import math
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
import networkx as nx

from app.config import get_settings


# Real-world arterial nodes in the Hyderabad Metropolitan flood-response corridor
ROAD_NODES: Dict[str, Dict[str, Any]] = {
    "N_BALANAGAR": {"name": "Balanagar / Jeedimetla Depot (W-01)", "lat": 17.4840, "lng": 78.4420},
    "N_PATANCHERU": {"name": "Patancheru Logistics Park (W-02)", "lat": 17.5326, "lng": 78.2640},
    "N_MIYAPUR": {"name": "Miyapur X Roads (NH-65)", "lat": 17.4969, "lng": 78.3548},
    "N_KUKATPALLY": {"name": "Kukatpally Y-Junction", "lat": 17.4849, "lng": 78.4138},
    "N_GACHIBOWLI": {"name": "Gachibowli ORR Interchange", "lat": 17.4401, "lng": 78.3489},
    "N_JUBILEE": {"name": "Jubilee Hills Checkpost", "lat": 17.4319, "lng": 78.4071},
    "N_AMEERPET": {"name": "Ameerpet / Punjagutta Jn", "lat": 17.4375, "lng": 78.4483},
    "N_BEGUMPET": {"name": "Begumpet / Rasoolpura Camp", "lat": 17.4435, "lng": 78.4670},
    "N_SECUNDERABAD": {"name": "Secunderabad Parade Ground", "lat": 17.4399, "lng": 78.4983},
    "N_TARNAKA": {"name": "Tarnaka / Habsiguda Corridor", "lat": 17.4280, "lng": 78.5320},
    "N_UPPAL": {"name": "Uppal Ring Road Staging Hub (W-03)", "lat": 17.4058, "lng": 78.5591},
    "N_MEHDIPATNAM": {"name": "Mehdipatnam PVNR Expressway", "lat": 17.3958, "lng": 78.4400},
    "N_TOLICHOWKI": {"name": "Tolichowki Flood Shelter", "lat": 17.3985, "lng": 78.4140},
    "N_NAMPALLY": {"name": "Nampally / Lakdikapul", "lat": 17.3880, "lng": 78.4673},
    "N_KOTI": {"name": "Koti / Abids Artery", "lat": 17.3833, "lng": 78.4845},
    "N_CHADERGHAT": {"name": "Chaderghat Musi River Bridge", "lat": 17.3735, "lng": 78.4975},
    "N_DILSUKHNAGAR": {"name": "Dilsukhnagar NH-65", "lat": 17.3688, "lng": 78.5247},
    "N_LBNAGAR": {"name": "LB Nagar Ring Road Camp", "lat": 17.3457, "lng": 78.5522},
    "N_NAGOLE": {"name": "Nagole Musi Bypass Bridge", "lat": 17.3787, "lng": 78.5583},
    "N_ARAMGHAR": {"name": "Aramghar / Attapur PVNR Jn", "lat": 17.3302, "lng": 78.4312},
    "N_SHAMSHABAD": {"name": "Shamshabad ORR South", "lat": 17.2543, "lng": 78.4013},
}


# Hyderabad arterial road segments with realistic intermediate curve coordinates
ROAD_SEGMENTS: List[Dict[str, Any]] = [
    {
        "segment_id": "SEG-PAT-MIY",
        "u": "N_PATANCHERU",
        "v": "N_MIYAPUR",
        "road_name": "NH-65 Mumbai Highway (Patancheru-Miyapur)",
        "speed_kmh": 58.0,
        "flood_risk": 0.12,
        "geometry": [[17.5326, 78.2640], [17.5155, 78.3095], [17.4969, 78.3548]],
    },
    {
        "segment_id": "SEG-PAT-GAC",
        "u": "N_PATANCHERU",
        "v": "N_GACHIBOWLI",
        "road_name": "Nehru Outer Ring Road (ORR West)",
        "speed_kmh": 72.0,
        "flood_risk": 0.08,
        "geometry": [[17.5326, 78.2640], [17.4880, 78.2990], [17.4401, 78.3489]],
    },
    {
        "segment_id": "SEG-MIY-KUK",
        "u": "N_MIYAPUR",
        "v": "N_KUKATPALLY",
        "road_name": "NH-65 Miyapur-Kukatpally Corridor",
        "speed_kmh": 44.0,
        "flood_risk": 0.22,
        "geometry": [[17.4969, 78.3548], [17.4910, 78.3845], [17.4849, 78.4138]],
    },
    {
        "segment_id": "SEG-MIY-GAC",
        "u": "N_MIYAPUR",
        "v": "N_GACHIBOWLI",
        "road_name": "Kondapur-HITEC Arterial Rd",
        "speed_kmh": 46.0,
        "flood_risk": 0.18,
        "geometry": [[17.4969, 78.3548], [17.4685, 78.3525], [17.4401, 78.3489]],
    },
    {
        "segment_id": "SEG-KUK-BAL",
        "u": "N_KUKATPALLY",
        "v": "N_BALANAGAR",
        "road_name": "Balanagar-Kukatpally Link Rd",
        "speed_kmh": 42.0,
        "flood_risk": 0.2,
        "geometry": [[17.4849, 78.4138], [17.4852, 78.4280], [17.4840, 78.4420]],
    },
    {
        "segment_id": "SEG-KUK-AME",
        "u": "N_KUKATPALLY",
        "v": "N_AMEERPET",
        "road_name": "NH-65 Erragadda-Ameerpet Stretch",
        "speed_kmh": 38.0,
        "flood_risk": 0.28,
        "geometry": [[17.4849, 78.4138], [17.4610, 78.4310], [17.4375, 78.4483]],
    },
    {
        "segment_id": "SEG-BAL-BEG",
        "u": "N_BALANAGAR",
        "v": "N_BEGUMPET",
        "road_name": "Bowenpally-Begumpet NH-44",
        "speed_kmh": 45.0,
        "flood_risk": 0.34,
        "geometry": [[17.4840, 78.4420], [17.4640, 78.4550], [17.4435, 78.4670]],
    },
    {
        "segment_id": "SEG-BAL-SEC",
        "u": "N_BALANAGAR",
        "v": "N_SECUNDERABAD",
        "road_name": "Bowenpally-Trimulgherry Bypass",
        "speed_kmh": 46.0,
        "flood_risk": 0.2,
        "geometry": [[17.4840, 78.4420], [17.4660, 78.4740], [17.4399, 78.4983]],
    },
    {
        "segment_id": "SEG-GAC-JUB",
        "u": "N_GACHIBOWLI",
        "v": "N_JUBILEE",
        "road_name": "Durgam Cheruvu / Jubilee Hills Rd",
        "speed_kmh": 44.0,
        "flood_risk": 0.16,
        "geometry": [[17.4401, 78.3489], [17.4355, 78.3785], [17.4319, 78.4071]],
    },
    {
        "segment_id": "SEG-GAC-TOL",
        "u": "N_GACHIBOWLI",
        "v": "N_TOLICHOWKI",
        "road_name": "Old Mumbai Highway (Raidurg-Tolichowki)",
        "speed_kmh": 42.0,
        "flood_risk": 0.38,
        "geometry": [[17.4401, 78.3489], [17.4190, 78.3820], [17.3985, 78.4140]],
    },
    {
        "segment_id": "SEG-GAC-SHA",
        "u": "N_GACHIBOWLI",
        "v": "N_SHAMSHABAD",
        "road_name": "ORR South-West Expressway",
        "speed_kmh": 75.0,
        "flood_risk": 0.08,
        "geometry": [[17.4401, 78.3489], [17.3470, 78.3680], [17.2543, 78.4013]],
    },
    {
        "segment_id": "SEG-JUB-AME",
        "u": "N_JUBILEE",
        "v": "N_AMEERPET",
        "road_name": "Banjara Hills / Yusufguda Rd",
        "speed_kmh": 36.0,
        "flood_risk": 0.22,
        "geometry": [[17.4319, 78.4071], [17.4350, 78.4275], [17.4375, 78.4483]],
    },
    {
        "segment_id": "SEG-JUB-TOL",
        "u": "N_JUBILEE",
        "v": "N_TOLICHOWKI",
        "road_name": "Film Nagar-Shaikpet Corridor",
        "speed_kmh": 35.0,
        "flood_risk": 0.35,
        "geometry": [[17.4319, 78.4071], [17.4150, 78.4105], [17.3985, 78.4140]],
    },
    {
        "segment_id": "SEG-AME-BEG",
        "u": "N_AMEERPET",
        "v": "N_BEGUMPET",
        "road_name": "Greenlands-Begumpet Flyover Rd",
        "speed_kmh": 40.0,
        "flood_risk": 0.3,
        "geometry": [[17.4375, 78.4483], [17.4410, 78.4580], [17.4435, 78.4670]],
    },
    {
        "segment_id": "SEG-AME-NAM",
        "u": "N_AMEERPET",
        "v": "N_NAMPALLY",
        "road_name": "Khairatabad-Lakdikapul Tank Bund West",
        "speed_kmh": 38.0,
        "flood_risk": 0.25,
        "geometry": [[17.4375, 78.4483], [17.4125, 78.4575], [17.3880, 78.4673]],
    },
    {
        "segment_id": "SEG-BEG-SEC",
        "u": "N_BEGUMPET",
        "v": "N_SECUNDERABAD",
        "road_name": "SP Road (Begumpet-Paradise)",
        "speed_kmh": 42.0,
        "flood_risk": 0.24,
        "geometry": [[17.4435, 78.4670], [17.4418, 78.4825], [17.4399, 78.4983]],
    },
    {
        "segment_id": "SEG-SEC-TAR",
        "u": "N_SECUNDERABAD",
        "v": "N_TARNAKA",
        "road_name": "Secunderabad-Mettuguda-Tarnaka Rd",
        "speed_kmh": 42.0,
        "flood_risk": 0.18,
        "geometry": [[17.4399, 78.4983], [17.4340, 78.5150], [17.4280, 78.5320]],
    },
    {
        "segment_id": "SEG-SEC-KOT",
        "u": "N_SECUNDERABAD",
        "v": "N_KOTI",
        "road_name": "Tank Bund / Musheerabad-RTC X Roads",
        "speed_kmh": 38.0,
        "flood_risk": 0.26,
        "geometry": [[17.4399, 78.4983], [17.4115, 78.4910], [17.3833, 78.4845]],
    },
    {
        "segment_id": "SEG-TAR-UPP",
        "u": "N_TARNAKA",
        "v": "N_UPPAL",
        "road_name": "NH-163 Habsiguda-Uppal Corridor",
        "speed_kmh": 46.0,
        "flood_risk": 0.16,
        "geometry": [[17.4280, 78.5320], [17.4165, 78.5455], [17.4058, 78.5591]],
    },
    {
        "segment_id": "SEG-UPP-NAG",
        "u": "N_UPPAL",
        "v": "N_NAGOLE",
        "road_name": "Inner Ring Rd East (Uppal-Nagole)",
        "speed_kmh": 48.0,
        "flood_risk": 0.3,
        "geometry": [[17.4058, 78.5591], [17.3920, 78.5588], [17.3787, 78.5583]],
    },
    {
        "segment_id": "SEG-UPP-CHA",
        "u": "N_UPPAL",
        "v": "N_CHADERGHAT",
        "road_name": "Ramanthapur-Amberpet-Chaderghat Rd",
        "speed_kmh": 36.0,
        "flood_risk": 0.45,
        "geometry": [[17.4058, 78.5591], [17.3905, 78.5280], [17.3735, 78.4975]],
    },
    {
        "segment_id": "SEG-NAG-LBN",
        "u": "N_NAGOLE",
        "v": "N_LBNAGAR",
        "road_name": "Inner Ring Rd (Nagole-LB Nagar)",
        "speed_kmh": 50.0,
        "flood_risk": 0.22,
        "geometry": [[17.3787, 78.5583], [17.3620, 78.5555], [17.3457, 78.5522]],
    },
    {
        "segment_id": "SEG-NAG-DIL",
        "u": "N_NAGOLE",
        "v": "N_DILSUKHNAGAR",
        "road_name": "Nagole-Kothapet-Dilsukhnagar Rd",
        "speed_kmh": 38.0,
        "flood_risk": 0.28,
        "geometry": [[17.3787, 78.5583], [17.3735, 78.5415], [17.3688, 78.5247]],
    },
    {
        "segment_id": "SEG-TOL-MEH",
        "u": "N_TOLICHOWKI",
        "v": "N_MEHDIPATNAM",
        "road_name": "Tolichowki-Mehdipatnam Main Rd",
        "speed_kmh": 32.0,
        "flood_risk": 0.55,
        "geometry": [[17.3985, 78.4140], [17.3970, 78.4270], [17.3958, 78.4400]],
    },
    {
        "segment_id": "SEG-MEH-NAM",
        "u": "N_MEHDIPATNAM",
        "v": "N_NAMPALLY",
        "road_name": "Masab Tank-Lakdikapul Rd",
        "speed_kmh": 36.0,
        "flood_risk": 0.28,
        "geometry": [[17.3958, 78.4400], [17.3920, 78.4535], [17.3880, 78.4673]],
    },
    {
        "segment_id": "SEG-MEH-ARA",
        "u": "N_MEHDIPATNAM",
        "v": "N_ARAMGHAR",
        "road_name": "PVNR Expressway / Attapur Bridge",
        "speed_kmh": 60.0,
        "flood_risk": 0.22,
        "geometry": [[17.3958, 78.4400], [17.3630, 78.4355], [17.3302, 78.4312]],
    },
    {
        "segment_id": "SEG-NAM-KOT",
        "u": "N_NAMPALLY",
        "v": "N_KOTI",
        "road_name": "Abids-Koti Central Artery",
        "speed_kmh": 34.0,
        "flood_risk": 0.25,
        "geometry": [[17.3880, 78.4673], [17.3855, 78.4760], [17.3833, 78.4845]],
    },
    {
        "segment_id": "SEG-KOT-CHA",
        "u": "N_KOTI",
        "v": "N_CHADERGHAT",
        "road_name": "Koti-Chaderghat Musi Crossing",
        "speed_kmh": 30.0,
        "flood_risk": 0.65,
        "geometry": [[17.3833, 78.4845], [17.3785, 78.4910], [17.3735, 78.4975]],
    },
    {
        "segment_id": "SEG-CHA-DIL",
        "u": "N_CHADERGHAT",
        "v": "N_DILSUKHNAGAR",
        "road_name": "NH-65 Malakpet-Dilsukhnagar Stretch",
        "speed_kmh": 36.0,
        "flood_risk": 0.42,
        "geometry": [[17.3735, 78.4975], [17.3712, 78.5110], [17.3688, 78.5247]],
    },
    {
        "segment_id": "SEG-DIL-LBN",
        "u": "N_DILSUKHNAGAR",
        "v": "N_LBNAGAR",
        "road_name": "NH-65 Kothapet-LB Nagar Rd",
        "speed_kmh": 42.0,
        "flood_risk": 0.34,
        "geometry": [[17.3688, 78.5247], [17.3575, 78.5385], [17.3457, 78.5522]],
    },
    {
        "segment_id": "SEG-ARA-LBN",
        "u": "N_ARAMGHAR",
        "v": "N_LBNAGAR",
        "road_name": "Inner Ring Rd South (Aramghar-LB Nagar)",
        "speed_kmh": 50.0,
        "flood_risk": 0.2,
        "geometry": [[17.3302, 78.4312], [17.3340, 78.4920], [17.3457, 78.5522]],
    },
    {
        "segment_id": "SEG-ARA-SHA",
        "u": "N_ARAMGHAR",
        "v": "N_SHAMSHABAD",
        "road_name": "NH-44 Airport Corridor",
        "speed_kmh": 62.0,
        "flood_risk": 0.14,
        "geometry": [[17.3302, 78.4312], [17.2925, 78.4160], [17.2543, 78.4013]],
    },
    {
        "segment_id": "SEG-SHA-LBN",
        "u": "N_SHAMSHABAD",
        "v": "N_LBNAGAR",
        "road_name": "ORR South-East (Shamshabad-LB Nagar Link)",
        "speed_kmh": 68.0,
        "flood_risk": 0.1,
        "geometry": [[17.2543, 78.4013], [17.2910, 78.4850], [17.3457, 78.5522]],
    },
]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng / 2) ** 2
    )
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def polyline_distance_km(coords: List[List[float]]) -> float:
    total = 0.0
    for i in range(len(coords) - 1):
        total += haversine_km(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
    return round(total, 2)


def get_road_segment_by_id(segment_id: str) -> Optional[Dict[str, Any]]:
    for seg in ROAD_SEGMENTS:
        if seg["segment_id"] == segment_id:
            return seg
    return None


def list_road_segments_catalog() -> List[Dict[str, Any]]:
    catalog = []
    for seg in ROAD_SEGMENTS:
        geom = seg["geometry"]
        mid = geom[len(geom) // 2]
        catalog.append(
            {
                "segment_id": seg["segment_id"],
                "road_name": seg["road_name"],
                "from_node": ROAD_NODES[seg["u"]]["name"],
                "to_node": ROAD_NODES[seg["v"]]["name"],
                "length_km": polyline_distance_km(geom),
                "mid_lat": mid[0],
                "mid_lng": mid[1],
                "geometry": geom,
            }
        )
    return catalog


def _nearest_node(lat: float, lng: float) -> str:
    best_id = "N_KOTI"
    best_dist = float("inf")
    for node_id, node in ROAD_NODES.items():
        d = haversine_km(lat, lng, node["lat"], node["lng"])
        if d < best_dist:
            best_dist = d
            best_id = node_id
    return best_id


def _point_near_zone(lat: float, lng: float, zone: Dict[str, Any]) -> bool:
    dist = haversine_km(lat, lng, zone["center_lat"], zone["center_lng"])
    return dist <= max(0.3, float(zone.get("radius_km", 1.2)))


def _segment_hazards(
    geom: List[List[float]],
    affected_zones: List[Dict[str, Any]],
) -> List[str]:
    hazards: List[str] = []
    for zone in affected_zones:
        for pt in geom:
            if _point_near_zone(pt[0], pt[1], zone):
                label = f"{zone['name']} ({zone['severity']})"
                if label not in hazards:
                    hazards.append(label)
                break
    return hazards


def _build_networkx_graph(
    blocked_segment_ids: Set[str],
    active_disruptions: List[Dict[str, Any]],
    affected_zones: List[Dict[str, Any]],
) -> nx.Graph:
    graph = nx.Graph()
    for node_id, meta in ROAD_NODES.items():
        graph.add_node(node_id, **meta)

    for seg in ROAD_SEGMENTS:
        seg_id = seg["segment_id"]
        if seg_id in blocked_segment_ids:
            continue

        geom = seg["geometry"]
        is_spatially_blocked = False
        for dis in active_disruptions:
            d_rad = max(0.25, float(dis.get("radius_km", 0.4)))
            for pt in geom:
                if haversine_km(pt[0], pt[1], dis["latitude"], dis["longitude"]) <= d_rad:
                    is_spatially_blocked = True
                    break
            if is_spatially_blocked:
                break
        if is_spatially_blocked:
            continue

        dist_km = polyline_distance_km(geom)
        speed = seg["speed_kmh"]
        base_minutes = (dist_km / max(15.0, speed)) * 60.0

        hazards = _segment_hazards(geom, affected_zones)
        zone_penalty = 0.0
        for zone in affected_zones:
            for pt in geom:
                if _point_near_zone(pt[0], pt[1], zone):
                    sev = zone.get("severity", "MEDIUM")
                    zone_penalty += {"CRITICAL": 18.0, "HIGH": 10.0, "MEDIUM": 5.0, "LOW": 2.0}.get(sev, 4.0)
                    break

        flood_penalty = seg["flood_risk"] * 4.0
        weight = base_minutes + flood_penalty + zone_penalty

        graph.add_edge(
            seg["u"],
            seg["v"],
            segment_id=seg_id,
            road_name=seg["road_name"],
            distance_km=dist_km,
            base_minutes=base_minutes,
            weight=weight,
            flood_risk=seg["flood_risk"],
            hazards=hazards,
            geometry=geom,
        )
    return graph


async def _try_osrm_route(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    url = f"{settings.osrm_base_url.rstrip('/')}/route/v1/driving/{origin_lng},{origin_lat};{dest_lng},{dest_lat}"
    try:
        async with httpx.AsyncClient(timeout=settings.external_api_timeout_seconds) as client:
            resp = await client.get(url, params={"overview": "full", "geometries": "geojson"})
            resp.raise_for_status()
            payload = resp.json()
            routes = payload.get("routes") or []
            if not routes:
                return None
            r0 = routes[0]
            coords_lng_lat = r0["geometry"]["coordinates"]
            waypoints = [[float(c[1]), float(c[0])] for c in coords_lng_lat]
            return {
                "waypoints": waypoints,
                "distance_km": round(float(r0["distance"]) / 1000.0, 2),
                "duration_min": round(float(r0["duration"]) / 60.0, 1),
            }
    except Exception:
        return None


async def calculate_risk_aware_route(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    active_disruptions: Optional[List[Dict[str, Any]]] = None,
    affected_zones: Optional[List[Dict[str, Any]]] = None,
    prefer_osrm: bool = True,
) -> Dict[str, Any]:
    """
    Calculate a risk-aware road route across Hyderabad's arterial road network.
    """
    disruptions = active_disruptions or []
    zones = affected_zones or []
    blocked_ids = {d["road_segment_id"] for d in disruptions if d.get("road_segment_id")}

    graph = _build_networkx_graph(blocked_ids, disruptions, zones)
    start_node = _nearest_node(origin_lat, origin_lng)
    end_node = _nearest_node(dest_lat, dest_lng)

    nx_path_nodes: List[str] = []
    try:
        nx_path_nodes = nx.shortest_path(graph, source=start_node, target=end_node, weight="weight")
    except nx.NetworkXNoPath:
        relaxed_graph = _build_networkx_graph(blocked_ids, [], zones)
        try:
            nx_path_nodes = nx.shortest_path(relaxed_graph, source=start_node, target=end_node, weight="weight")
            graph = relaxed_graph
        except nx.NetworkXNoPath:
            nx_path_nodes = [start_node, end_node]

    waypoints: List[List[float]] = []
    segment_ids: List[str] = []
    hazards_encountered: List[str] = []
    total_dist_km = 0.0
    total_duration_min = 0.0
    risk_acc = 0.0
    edge_count = 0

    if haversine_km(origin_lat, origin_lng, ROAD_NODES[start_node]["lat"], ROAD_NODES[start_node]["lng"]) > 0.08:
        waypoints.append([origin_lat, origin_lng])

    for idx in range(len(nx_path_nodes) - 1):
        u = nx_path_nodes[idx]
        v = nx_path_nodes[idx + 1]
        if not graph.has_edge(u, v):
            continue
        edge = graph[u][v]
        segment_ids.append(edge["segment_id"])
        geom = edge["geometry"]
        u_coord = [ROAD_NODES[u]["lat"], ROAD_NODES[u]["lng"]]
        if haversine_km(geom[0][0], geom[0][1], u_coord[0], u_coord[1]) > haversine_km(
            geom[-1][0], geom[-1][1], u_coord[0], u_coord[1]
        ):
            ordered_geom = list(reversed(geom))
        else:
            ordered_geom = list(geom)

        for pt in ordered_geom:
            if not waypoints or waypoints[-1] != pt:
                waypoints.append(pt)

        total_dist_km += edge["distance_km"]
        total_duration_min += edge["base_minutes"]
        risk_acc += edge["flood_risk"] * 40.0 + len(edge["hazards"]) * 14.0
        edge_count += 1
        for h in edge["hazards"]:
            if h not in hazards_encountered:
                hazards_encountered.append(h)

    if len(nx_path_nodes) == 1:
        node = ROAD_NODES[start_node]
        waypoints.append([node["lat"], node["lng"]])

    if haversine_km(waypoints[-1][0], waypoints[-1][1], dest_lat, dest_lng) > 0.08:
        total_dist_km += haversine_km(waypoints[-1][0], waypoints[-1][1], dest_lat, dest_lng)
        total_duration_min += 2.5
        waypoints.append([dest_lat, dest_lng])

    routing_provider = "networkx_hazard_avoidance"

    if prefer_osrm and not disruptions:
        osrm_res = await _try_osrm_route(origin_lat, origin_lng, dest_lat, dest_lng)
        if osrm_res and len(osrm_res["waypoints"]) >= 2:
            osrm_safe = True
            for dis in disruptions:
                for pt in osrm_res["waypoints"]:
                    if haversine_km(pt[0], pt[1], dis["latitude"], dis["longitude"]) <= float(dis.get("radius_km", 0.4)):
                        osrm_safe = False
                        break
                if not osrm_safe:
                    break
            if osrm_safe:
                waypoints = osrm_res["waypoints"]
                total_dist_km = osrm_res["distance_km"]
                total_duration_min = max(4.0, osrm_res["duration_min"] * 1.15)
                routing_provider = "osrm"

    avg_risk = min(95.0, round(risk_acc / max(1, edge_count), 1))
    if avg_risk >= 55.0:
        risk_level = "HIGH"
    elif avg_risk >= 25.0:
        risk_level = "MODERATE"
    else:
        risk_level = "LOW"

    advisory_note = (
        "Risk-aware planning recommendation"
        + (f" avoiding {len(disruptions)} active disruption(s)" if disruptions else "")
        + "; field conditions remain dynamic and are not guaranteed safe."
    )

    return {
        "waypoints": waypoints,
        "road_segment_ids": segment_ids,
        "distance_km": round(max(0.5, total_dist_km), 2),
        "estimated_duration_min": round(max(4.0, total_duration_min), 1),
        "risk_score": avg_risk,
        "risk_level": risk_level,
        "hazards_encountered": hazards_encountered,
        "routing_provider": routing_provider,
        "advisory_note": advisory_note,
    }


def route_impacted_by_disruption(
    road_segment_ids: List[str],
    waypoints: List[List[float]],
    disruption: Dict[str, Any],
) -> bool:
    if disruption.get("road_segment_id") and disruption["road_segment_id"] in (road_segment_ids or []):
        return True
    rad = max(0.3, float(disruption.get("radius_km", 0.4)))
    for pt in waypoints or []:
        if haversine_km(pt[0], pt[1], disruption["latitude"], disruption["longitude"]) <= rad:
            return True
    return False


def interpolate_position_along_polyline(
    waypoints: List[List[float]],
    progress_pct: float,
) -> Tuple[float, float]:
    if not waypoints:
        return 17.3850, 78.4867
    if len(waypoints) == 1 or progress_pct <= 0.0:
        return waypoints[0][0], waypoints[0][1]
    if progress_pct >= 100.0:
        return waypoints[-1][0], waypoints[-1][1]

    seg_lengths: List[float] = []
    total = 0.0
    for i in range(len(waypoints) - 1):
        d = haversine_km(waypoints[i][0], waypoints[i][1], waypoints[i + 1][0], waypoints[i + 1][1])
        seg_lengths.append(d)
        total += d

    if total <= 0.0:
        return waypoints[0][0], waypoints[0][1]

    target = total * (progress_pct / 100.0)
    accum = 0.0
    for i, seg_len in enumerate(seg_lengths):
        if accum + seg_len >= target and seg_len > 0:
            ratio = (target - accum) / seg_len
            lat = waypoints[i][0] + ratio * (waypoints[i + 1][0] - waypoints[i][0])
            lng = waypoints[i][1] + ratio * (waypoints[i + 1][1] - waypoints[i][1])
            return round(lat, 6), round(lng, 6)
        accum += seg_len

    return waypoints[-1][0], waypoints[-1][1]
