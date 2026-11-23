"""Yearly peaks and day-of-year curves from the daily table."""
import pandas as pd


def yearly_peaks(df, levels):
    names = {lv["code"]: lv["name"] for lv in levels}
    rows = []
    for year, g in df.groupby(df["date"].dt.year):
        i = g["dhw"].idxmax()
        rows.append({
            "year": int(year),
            "days": len(g),
            "peak_dhw": round(float(g.loc[i, "dhw"]), 2),
            "peak_date": g.loc[i, "date"].date().isoformat() if g.loc[i, "dhw"] > 0 else "",
            "max_alert_code": int(g["baa"].max()),
            "max_alert": names.get(int(g["baa"].max()), ""),
            "days_alert1_plus": int((g["baa"] >= 3).sum()),
            "max_sst_90": round(float(g["sst_90"].max()), 2),
        })
    return pd.DataFrame(rows)


def first_last_valid(df):
    """DHW needs 84 days of history; the file says from which date it is valid."""
    return df["date"].min().date().isoformat(), df["date"].max().date().isoformat()
