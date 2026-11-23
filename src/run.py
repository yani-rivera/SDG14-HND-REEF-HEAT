"""Run the reef heat pipeline: parse station file -> CSVs -> page -> provenance.

Usage: python src/run.py [--config config/config.yaml]
"""
import argparse

from common import load_config, out_dir, p, write_provenance
from parse import read_station
from summary import first_last_valid, yearly_peaks
from web import build


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/config.yaml")
    args = ap.parse_args()

    cfg = load_config(args.config)
    head, df = read_station(p(cfg["station"]["file"]))
    od = out_dir(cfg)
    enc = cfg["outputs"]["encoding"]

    daily = od / "daily_heat.csv"
    df.assign(date=df["date"].dt.date).to_csv(daily, index=False, encoding=enc)
    peaks = yearly_peaks(df, cfg["alert_levels"])
    yearly = od / "yearly_peaks.csv"
    peaks.to_csv(yearly, index=False, encoding=enc)
    page, map_qc = build(cfg, head, df, od / "index.html")

    pages = cfg["outputs"].get("pages_copy")
    if pages:
        dst = p(pages); dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(page.read_bytes())

    first, last = first_last_valid(df)
    rec = peaks.loc[peaks["peak_dhw"].idxmax()]
    notes = {
        "station_name": head["name"],
        "centre_lat_lon": [head["lat"], head["lon"]],
        "max_monthly_mean_c": head["mmm"],
        "first_valid_dhw_date_raw": head["first_dhw_date"],
        "period": [first, last],
        "rows": len(df),
        "gaps": df.attrs.get("gaps", 0),
        "record_peak": {"year": int(rec["year"]), "dhw": float(rec["peak_dhw"]), "date": rec["peak_date"]},
        "reef_map_qc": map_qc,
        "caveat": "Regional satellite heat stress (90th percentile HotSpot); not observed bleaching.",
    }
    write_provenance(cfg, {"daily": daily, "yearly": yearly, "page": page}, notes)
    print(f"{head['name']}: {len(df)} days {first} → {last}; record {rec['peak_dhw']} °C-weeks on {rec['peak_date']}")
    print(peaks.tail(6)[["year", "peak_dhw", "peak_date", "max_alert", "days_alert1_plus"]].to_string(index=False))


if __name__ == "__main__":
    main()
