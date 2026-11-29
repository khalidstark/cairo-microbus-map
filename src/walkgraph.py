"""Street-network walking access (OSM pedestrian graph from the sibling last-mile project, read-only).
Gives network metres from any point to every mapped stop within a limit, replacing straight-line x 1.3."""
import numpy as np, pandas as pd, json
from scipy import sparse
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from pyproj import Transformer
SRC = "/Users/khalid/projects/cairo-lastmile-micromobility/data/processed/"
_T = Transformer.from_crs(4326, 32636, always_xy=True)
class Walk:
    def __init__(self, stops):
        nd = pd.read_parquet(SRC + "walk_nodes.parquet"); ed = pd.read_parquet(SRC + "walk_edges.parquet")
        idx = pd.Series(np.arange(len(nd)), index=nd.osmid.values)
        u = idx.reindex(ed.u.values).values; v = idx.reindex(ed.v.values).values; ok = ~(np.isnan(u) | np.isnan(v))
        u, v, l = u[ok].astype(int), v[ok].astype(int), ed.length.values[ok]
        self.A = sparse.coo_matrix((np.r_[l, l], (np.r_[u, v], np.r_[v, u])), shape=(len(nd), len(nd))).tocsr()
        x, y = _T.transform(nd.x.values, nd.y.values); self.tree = cKDTree(np.c_[x, y]); self.nodes = nd
        sx, sy = _T.transform([s["lon"] for s in stops], [s["lat"] for s in stops])
        self.sxy = np.c_[sx, sy]; self.sd, self.sn = self.tree.query(self.sxy)
    def snap(self, lat, lon):
        x, y = _T.transform(lon, lat); d, n = self.tree.query([x, y]); return n, d
    def stops_within(self, lat, lon, limit=1500.0):
        """-> (stop_idx array, network_m array) incl. snap legs; unreachable excluded."""
        n, ds = self.snap(lat, lon)
        D = dijkstra(self.A, indices=n, limit=limit)
        m = D[self.sn] + ds + self.sd
        i = np.nonzero(m <= limit)[0]; return i, m[i]
