"""WorldPop 2020 100 m -> clip to bbox -> 500 m cells (sum). Output data/processed/popgrid.parquet (cell centroid + pop)."""
import numpy as np, pandas as pd, rasterio
from rasterio.windows import from_bounds
with rasterio.open("data/raw/pop/egy_ppp_2020.tif") as ds:
    w = from_bounds(30.9, 29.7, 31.9, 30.3, ds.transform); a = ds.read(1, window=w, masked=True).filled(0).astype("float64"); tr = ds.window_transform(w)
    a[a < 0] = 0; print(a.shape, a.sum(), ds.res)
f = 5; H, W = (a.shape[0] // f) * f, (a.shape[1] // f) * f
b = a[:H, :W].reshape(H // f, f, W // f, f).sum(axis=(1, 3))
rows, cols = np.nonzero(b > 0.5)
xs = tr.c + (cols * f + f / 2) * tr.a; ys = tr.f + (rows * f + f / 2) * tr.e
df = pd.DataFrame({"lon": xs, "lat": ys, "pop": b[rows, cols], "cell_deg": f * tr.a})
df.to_parquet("data/processed/popgrid.parquet"); print(len(df), df["pop"].sum(), df.cell_deg.iloc[0])
