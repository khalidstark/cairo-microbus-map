"""Fetch OSM data for Greater Cairo via Overpass (cached to data/raw/osm). Usage: python scripts/fetch_osm.py"""
import json, os, sys, time, requests
BBOX = "29.7,31.0,30.3,31.9"  # S,W,N,E
OUT = "data/raw/osm"; os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "giw26-cairo-microbus-map/0.1 (hackathon research; contact via GitHub repo)"}
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
           "https://overpass.kumi.systems/api/interpreter"]
Q = {
 "routes": f'[out:json][timeout:300];(relation["type"="route"]["route"~"^(bus|minibus|share_taxi|trolleybus|subway|light_rail|tram|monorail|train)$"]({BBOX}););out geom;',
 "route_masters": f'[out:json][timeout:200];(relation["type"="route_master"]({BBOX}););out tags;',
 "stops": f'[out:json][timeout:300];(node["highway"="bus_stop"]({BBOX});node["public_transport"~"platform|stop_position|station"]({BBOX});node["railway"~"station|halt|subway_entrance"]({BBOX});node["amenity"="bus_station"]({BBOX}););out;',
 "roads": f'[out:json][timeout:400];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]({BBOX}););out tags geom;',
 "access": f'[out:json][timeout:300];(node["highway"="crossing"]({BBOX});node["kerb"]({BBOX});node["highway"="elevator"]({BBOX});node["wheelchair"]({BBOX});way["wheelchair"]({BBOX});way["highway"="steps"]({BBOX}););out center tags;',
 "footways": f'[out:json][timeout:400];(way["highway"~"^(footway|pedestrian|path|steps)$"]({BBOX}););out tags center;',
 "pois": f'[out:json][timeout:400];(nwr["amenity"~"school|university|college|hospital|clinic|marketplace|bank|restaurant|cafe|place_of_worship|courthouse|townhall"]({BBOX});nwr["shop"~"mall|supermarket|department_store"]({BBOX});nwr["office"]({BBOX});nwr["landuse"~"industrial|commercial"]({BBOX}););out center tags;',
}
def run(name):
    p = f"{OUT}/{name}.json"
    if os.path.exists(p): print("cached", name); return
    for attempt in range(6):
        m = MIRRORS[attempt % len(MIRRORS)]
        try:
            r = requests.post(m, data={"data": Q[name]}, headers=UA, timeout=600)
            if r.status_code == 200 and r.text.startswith("{"):
                open(p, "w").write(r.text); n = len(r.json()["elements"]); print(name, n, "via", m, flush=True); return
            print(name, "status", r.status_code, m, flush=True)
        except Exception as e: print(name, "err", e, m, flush=True)
        time.sleep(20)
if __name__ == "__main__":
    for n in (sys.argv[1:] or Q): run(n)
