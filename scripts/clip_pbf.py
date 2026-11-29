"""Clip Geofabrik Egypt PBF to the study bbox (highway ways only) with pyosmium; output data/raw/pbf/cairo.osm.pbf."""
import osmium
W, S, E, N = 30.9, 29.7, 31.9, 30.3
src = "data/raw/pbf/egypt-latest.osm.pbf"
ways, nodes = [], set()
fp = osmium.FileProcessor(src, osmium.osm.NODE | osmium.osm.WAY).with_locations()
for w in fp:
    if not w.is_way() or "highway" not in w.tags: continue
    try:
        ok = any(W <= n.lon <= E and S <= n.lat <= N for n in w.nodes if n.location.valid())
    except Exception: ok = False
    if ok: ways.append(w.id); nodes.update(n.ref for n in w.nodes)
print(len(ways), len(nodes), flush=True)
wset = set(ways)
wr = osmium.SimpleWriter("data/raw/pbf/cairo.osm.pbf", overwrite=True)
for n in osmium.FileProcessor(src, osmium.osm.NODE):
    if n.id in nodes: wr.add_node(n)
for w in osmium.FileProcessor(src, osmium.osm.WAY).with_filter(osmium.filter.KeyFilter("highway")):
    if w.id in wset: wr.add_way(w)
wr.close(); print("done")
