import glob
import os
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
import xarray as xr

# 1. Charger et fusionner les 31 lots
batch_files = sorted(glob.glob(os.path.join("batches_era5_openmeteo", "batch_*.csv")))
df = pd.concat((pd.read_csv(f) for f in batch_files), ignore_index=True)
df["time"] = pd.to_datetime(df["date"])

# 2. Regrouper par maille ERA5 unique (au cas où deux points auraient été recalés sur la même maille)
df = df.groupby(["time", "latitude", "longitude"], as_index=False)["precip_mm"].mean()
piv = df.pivot(index="time", columns=["latitude", "longitude"], values="precip_mm")

# 3. Réaligner sur la grille régulière exacte (20 latitudes x 31 longitudes)
target_lats = np.round(np.arange(45.75, 50.5 + 0.01, 0.25), 2)
target_lons = np.round(np.arange(-6.75, 0.75 + 0.01, 0.25), 2)
grid_lat, grid_lon = np.meshgrid(target_lats, target_lons, indexing="ij")

src_coords = np.array(piv.columns.tolist())
target_coords = np.column_stack([grid_lat.ravel(), grid_lon.ravel()])
_, idx = cKDTree(src_coords).query(target_coords)

data_3d = piv.to_numpy()[:, idx].reshape(len(piv), len(target_lats), len(target_lons))

# 4. Construire et sauvegarder le NetCDF propre
ds = xr.Dataset(
    {"precipitation": (["time", "latitude", "longitude"], data_3d)},
    coords={
        "time": piv.index,
        "latitude": target_lats,
        "longitude": target_lons,
    },
)
ds["latitude"].attrs = {"units": "degrees_north", "standard_name": "latitude"}
ds["longitude"].attrs = {"units": "degrees_east", "standard_name": "longitude"}
ds["precipitation"].attrs = {"units": "mm", "long_name": "Daily total precipitation"}

ds.to_netcdf("era5_precip_1980_2025.nc")
print("Dimensions :", dict(ds.sizes))
print("Valeurs manquantes :", int(ds["precipitation"].isnull().sum()))