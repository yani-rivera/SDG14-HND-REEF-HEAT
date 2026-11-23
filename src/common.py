"""Config loading, paths and provenance."""
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def p(rel):
    return (ROOT / rel).resolve()


def load_config(path="config/config.yaml"):
    with open(ROOT / path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_config_file"] = path
    return cfg


def out_dir(cfg):
    d = p(cfg["outputs"]["dir"]) / cfg["station"]["id"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_provenance(cfg, outputs, notes):
    inputs = {"config": cfg["_config_file"], "station_file": cfg["station"]["file"]}
    if cfg.get("reef_map"):
        inputs["benthic"] = cfg["reef_map"]["benthic"]
        inputs["benthic_statistics"] = cfg["reef_map"]["statistics"]
    prov = {
        "project": cfg["project"],
        "script_version": cfg["version"],
        "station": cfg["station"]["id"],
        "source_url": cfg["station"]["source_url"],
        "downloaded": cfg["station"]["downloaded"],
        "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "inputs": {k: {"path": v, "sha256": sha256(p(v))} for k, v in inputs.items()},
        "outputs": {k: {"path": str(Path(v).relative_to(ROOT)), "sha256": sha256(v)}
                    for k, v in outputs.items()},
        "notes": notes,
    }
    out = out_dir(cfg) / "provenance.json"
    out.write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    return out
