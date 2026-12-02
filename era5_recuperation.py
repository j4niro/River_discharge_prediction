import glob
import os
import time
import numpy as np
import pandas as pd
import requests

# Grille ERA5 (pas de 0.25°) pour W=-6.75, S=45.75, E=0.75, N=50.5
lats = np.arange(45.75, 50.5 + 0.01, 0.25)
lons = np.arange(-6.75, 0.75 + 0.01, 0.25)
grid = [(round(float(lat), 2), round(float(lon), 2)) for lat in lats for lon in lons]

BATCH_SIZE = 20
BATCH_DIR = "batches_era5_openmeteo"
os.makedirs(BATCH_DIR, exist_ok=True)

url = "https://archive-api.open-meteo.com/v1/archive"

for i in range(0, len(grid), BATCH_SIZE):
    batch_file = os.path.join(BATCH_DIR, f"batch_{i:03d}.csv")

    # 1. Ignorer les lots déjà sauvegardés lors d'une exécution précédente
    if os.path.exists(batch_file):
        continue

    batch = grid[i:i + BATCH_SIZE]
    params = {
        "latitude": ",".join(str(p[0]) for p in batch),
        "longitude": ",".join(str(p[1]) for p in batch),
        "start_date": "1980-01-01",
        "end_date": "2025-12-31",
        "daily": "precipitation_sum",
        "models": "era5",
        "timezone": "UTC",
    }

    while True:
        response = requests.get(url, params=params)
        if response.status_code == 429:
            print("Limite de débit atteinte, pause de 60 secondes...")
            time.sleep(60)
            continue
        response.raise_for_status()
        break

    data = response.json()
    if isinstance(data, dict):
        data = [data]

    batch_dfs = [
        pd.DataFrame({
            "date": point["daily"]["time"],
            "latitude": point["latitude"],
            "longitude": point["longitude"],
            "precip_mm": point["daily"]["precipitation_sum"],
        })
        for point in data
    ]

    # 2. Écriture sécurisée (via fichier .tmp pour éviter tout fichier corrompu en cas d'arrêt)
    tmp_file = batch_file + ".tmp"
    pd.concat(batch_dfs, ignore_index=True).to_csv(tmp_file, index=False)
    os.replace(tmp_file, batch_file)

    print(f"Sauvegardé : {min(i + BATCH_SIZE, len(grid))}/{len(grid)} points")
    time.sleep(2)

# 3. Fusion automatique une fois les 31 lots téléchargés
print("Fusion des fichiers en cours...")
all_files = sorted(glob.glob(os.path.join(BATCH_DIR, "batch_*.csv")))
df_zone = pd.concat((pd.read_csv(f) for f in all_files), ignore_index=True)
df_zone.to_csv("era5_precip_1980_2025.csv", index=False)
print(f"Terminé : {len(df_zone)} lignes enregistrées dans era5_precip_1980_2025.csv")