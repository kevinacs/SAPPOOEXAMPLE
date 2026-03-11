import base64
import json
import os
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from src.flows.checkout.runner import run_checkout
from src.flows.dm_clients.runner import run_dm_clients
from src.flows.dm_sku.runner import run_dm_sku
from src.flows.recirculation.runner import run_recirculation


def _to_bool(v: Any, default: bool = True) -> bool:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("1", "true", "yes", "y", "on")


def _collect_artifacts(out_dir: Path) -> Dict[str, str]:
    
    files: Dict[str, str] = {}
    if not out_dir.exists():
        return files

    allowed_suffixes = {".json", ".csv", ".jsonl", ".md", ".txt"}
    for p in sorted(out_dir.iterdir()):
        if not p.is_file():
            continue
        if p.suffix.lower() not in allowed_suffixes:
            continue
        try:
            raw = p.read_bytes()
            files[p.name] = base64.b64encode(raw).decode("utf-8")
        except Exception:
            # don't break the lambda because one artifact can't be read
            continue
    return files


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    event = event or {}

    country = str(event.get("country", "CL")).upper()
    flow = str(event.get("flow", "checkout")).lower()
    env_name = str(event.get("env", os.getenv("MI_RUTA_ENV", "DEV"))).upper()

    volume = int(event.get("volume", 1))
    turn = int(event.get("turn", 1))
    start_transport = int(event.get("start_transport", 9100000))
    date_str = event.get("date") or None
    workers = int(event.get("workers", 5))
    validate_dynamo = _to_bool(event.get("validate_dynamo"), True)

    out_dir = Path("/tmp/artifacts")
    out_dir.mkdir(parents=True, exist_ok=True)

    os.environ["MI_RUTA_ENV"] = env_name
    os.environ["MI_RUTA_COUNTRY"] = country

    started = datetime.utcnow().isoformat()

    try:
        if flow == "checkout":
            run_checkout(
                country=country,
                volume=volume,
                turn=turn,
                start_transport=start_transport,
                date_str=date_str,
                workers=workers,
                out_dir=str(out_dir),
                validate_dynamo=validate_dynamo,
            )
        elif flow == "dm_clients":
            run_dm_clients(
                country=country,
                volume=volume,
                date_str=date_str,
                workers=workers,
                out_dir=str(out_dir),
                validate_dynamo=validate_dynamo,
            )
        elif flow == "dm_sku":
            run_dm_sku(
                country=country,
                volume=volume,
                date_str=date_str,
                workers=workers,
                out_dir=str(out_dir),
                validate_dynamo=validate_dynamo,
            )
        elif flow == "recirculation":
            run_recirculation(
                country=country,
                volume=volume,
                date_str=date_str,
                workers=workers,
                out_dir=str(out_dir),
                validate_dynamo=validate_dynamo,
            )
        else:
            raise ValueError(f"Unsupported flow='{flow}'")

        return {
            "ok": True,
            "country": country,
            "flow": flow,
            "env": env_name,
            "started_utc": started,
            "artifacts_dir": str(out_dir),
            "artifact_files": _collect_artifacts(out_dir),
            "handler_version": "artifacts-v2"
        }

    except Exception as e:
        traceback.print_exc()
        return {
            "ok": False,
            "country": country,
            "flow": flow,
            "env": env_name,
            "started_utc": started,
            "error": str(e),
            "artifacts_dir": str(out_dir),
            "artifact_files": _collect_artifacts(out_dir),
            "handler_version": "artifacts-v2"
        }