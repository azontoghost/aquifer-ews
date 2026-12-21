"""
00_fetch_open_empirical_anchors.py
Fetch open-access ERA5 reanalysis daily precipitation and FAO-56 reference
evapotranspiration (2002-2025) from the Open-Meteo Archive API for all 12
benchmark aquifers, aggregate to monthly climatic water balance (P - ET0),
and compute standardized SPEI-like drought anomalies with polite backoff and
offline fallback.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
import numpy as np
import openpyxl
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASIN_COORDS = [
    ("US_CV", 36.6, -119.8),
    ("CN_NCP", 37.8, 115.6),
    ("IN_IGB", 29.4, 76.2),
    ("US_HP", 35.8, -101.4),
    ("MX_VOM", 19.5, -99.1),
    ("IR_TEH", 35.5, 51.3),
    ("EG_NILE", 30.8, 31.1),
    ("VN_MEK", 10.1, 105.7),
    ("IT_PO", 45.0, 10.6),
    ("AR_PAM", -33.4, -61.8),
    ("AU_MDB", -34.2, 142.1),
    ("DZ_NWS", 31.8, 5.4),
]


def fetch_era5_for_basin(aq_id: str, lat: float, lon: float) -> pd.DataFrame | None:
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": "2002-01-01",
        "end_date": "2025-12-31",
        "daily": "precipitation_sum,et0_fao_evapotranspiration_sum",
        "timezone": "UTC",
    }
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                d = r.json().get("daily", {})
                dates = pd.to_datetime(d["time"])
                p = np.array(d["precipitation_sum"], dtype=np.float64)
                et0 = np.array(d["et0_fao_evapotranspiration_sum"], dtype=np.float64)
                df = pd.DataFrame({
                    "aquifer_id": aq_id,
                    "year": dates.year,
                    "month": dates.month,
                    "cwb_mm": np.nan_to_num(p, nan=0.0) - np.nan_to_num(et0, nan=0.0),
                })
                mon = df.groupby(["aquifer_id", "year", "month"], as_index=False)["cwb_mm"].sum()
                mon["era5_spei"] = mon.groupby("month")["cwb_mm"].transform(
                    lambda s: (s - s.mean()) / max(1e-6, s.std(ddof=1))
                )
                mon["era5_spei"] = mon["era5_spei"].clip(-3.0, 3.0)
                return mon[["aquifer_id", "year", "month", "cwb_mm", "era5_spei"]]
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2.5 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(2.0 * (attempt + 1))
    return None


def fetch_wb_commodities(raw_dir: Path) -> pd.DataFrame | None:
    xlsx_path = raw_dir / "CMO-Historical-Data-Monthly.xlsx"
    url = "https://thedocs.worldbank.org/en/doc/5d903e848db1d1b83e0ec8f744e55570-0350012021/related/CMO-Historical-Data-Monthly.xlsx"
    if not xlsx_path.exists():
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200:
                xlsx_path.write_bytes(r.content)
        except Exception:
            return None
    if not xlsx_path.exists():
        return None

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    ws = wb["Monthly Prices"]
    rows = []
    for row in ws.iter_rows(min_row=7, values_only=True):
        ym_str = str(row[0] or "")
        if len(ym_str) == 7 and ym_str[4] == "M":
            yr = int(ym_str[:4])
            mo = int(ym_str[5:])
            if 2001 <= yr <= 2025:
                vals = [row[24], row[30], row[32], row[54]]  # Soybeans, Maize, Rice Thai 5%, Cotton A
                nums = [float(v) if isinstance(v, (int, float)) else np.nan for v in vals]
                rows.append((yr, mo, *nums))
    df = pd.DataFrame(rows, columns=["year", "month", "soy", "maize", "rice", "cotton"]).sort_values(["year", "month"]).reset_index(drop=True)
    for col in ["soy", "maize", "rice", "cotton"]:
        df[col] = df[col].ffill().bfill()
        df[f"dln_{col}"] = np.log(df[col]).diff(12).fillna(0.0)
    df["wb_crop_shock_idx"] = df[["dln_soy", "dln_maize", "dln_rice", "dln_cotton"]].mean(axis=1)

    # Extend through 2025-12 if Pink Sheet ends at 2024-12
    full_ym = pd.DataFrame([(y, m) for y in range(2002, 2026) for m in range(1, 13)], columns=["year", "month"])
    out = full_ym.merge(df[["year", "month", "wb_crop_shock_idx", "dln_soy", "dln_maize", "dln_rice", "dln_cotton"]], on=["year", "month"], how="left")
    out = out.ffill().fillna(0.0)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["benchmark", "empirical"], default="empirical")
    args = parser.parse_args()

    out_pq = RAW_DIR / "open_empirical_era5_anchors.parquet"
    wb_pq = RAW_DIR / "open_empirical_wb_commodities.parquet"
    meta_json = RAW_DIR / "open_empirical_anchors.json"

    wb_df = fetch_wb_commodities(RAW_DIR)
    if wb_df is not None:
        wb_df.to_parquet(wb_pq, index=False)

    existing = pd.read_parquet(out_pq) if out_pq.exists() else pd.DataFrame()
    cached_ids = set(existing["aquifer_id"].unique()) if len(existing) > 0 else set()

    frames = [existing] if len(existing) > 0 else []
    live_ok = len(cached_ids)

    if args.mode == "empirical":
        for aq_id, lat, lon in BASIN_COORDS:
            if aq_id in cached_ids:
                continue
            df_b = fetch_era5_for_basin(aq_id, lat, lon)
            if df_b is not None and len(df_b) == 288:
                frames.append(df_b)
                cached_ids.add(aq_id)
                live_ok += 1
                pd.concat(frames, ignore_index=True).to_parquet(out_pq, index=False)
            time.sleep(1.5)

    if live_ok == len(BASIN_COORDS):
        status = "live_era5_complete"
    elif live_ok > 0:
        status = "partial_era5_cached"
    else:
        status = "benchmark_synthetic_fallback"

    meta = {
        "mode": args.mode,
        "live_basins_fetched": live_ok,
        "wb_commodities_rows": int(len(wb_df)) if wb_df is not None else 0,
        "status": status,
        "source": "Open-Meteo ERA5 Reanalysis + World Bank Pink Sheet (2002-2025)",
    }
    with open(meta_json, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print(f"[00_fetch_open_empirical_anchors] Status={status} ({live_ok}/{len(BASIN_COORDS)} ERA5 basins, WB rows={meta['wb_commodities_rows']})")


if __name__ == "__main__":
    main()
