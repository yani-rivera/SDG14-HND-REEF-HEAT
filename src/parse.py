"""Read a NOAA Coral Reef Watch Regional Virtual Station text file (header + daily table)."""
import pandas as pd

COLS = {
    "SST_MIN": "sst_min", "SST_MAX": "sst_max", "SST@90th_HS": "sst_90",
    "SSTA@90th_HS": "ssta_90", "90th_HS>0": "hotspot_90",
    "DHW_from_90th_HS>1": "dhw", "BAA_7day_max": "baa",
}


def read_header(path):
    """Return header fields (name, centre, MMM, monthly means) and the table start line."""
    lines = open(path, encoding="utf-8").read().splitlines()
    head, i = {}, 0
    while i < len(lines) and not lines[i].startswith("YYYY"):
        key = lines[i].strip().rstrip(":")
        if lines[i].strip().endswith(":") and i + 1 < len(lines):
            head[key] = lines[i + 1].strip()
            i += 2
        else:
            i += 1
    if i >= len(lines):
        raise SystemExit(f"{path}: no 'YYYY MM DD' table header found")
    out = {
        "name": head.get("Name"),
        "lon": float(head["Polygon Middle Longitude"]),
        "lat": float(head["Polygon Middle Latitude"]),
        "mmm": float(head["Averaged Maximum Monthly Mean"]),
        "monthly_mean": [float(v) for v in head["Averaged Monthly Mean (Jan-Dec)"].split()],
        "first_dhw_date": head.get("First Valid DHW Date"),
    }
    return out, i


def read_table(path, start):
    df = pd.read_csv(path, sep=r"\s+", skiprows=start)
    missing = [c for c in ["YYYY", "MM", "DD", *COLS] if c not in df.columns]
    if missing:
        raise SystemExit(f"{path}: missing columns {missing}")
    df["date"] = pd.to_datetime(dict(year=df.YYYY, month=df.MM, day=df.DD))
    df = df.rename(columns=COLS)[["date", *COLS.values()]].sort_values("date")
    if df["date"].duplicated().any():
        raise SystemExit(f"{path}: duplicated dates")
    gaps = df["date"].diff().dt.days.dropna()
    df.attrs["gaps"] = int((gaps > 1).sum())
    return df.reset_index(drop=True)


def read_station(path):
    head, start = read_header(path)
    return head, read_table(path, start)
