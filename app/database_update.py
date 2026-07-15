"""Defensive updater for the local reference database."""

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "data" / "palcalc-db.json"
MANIFEST = ROOT / "data" / "palcalc-db.manifest.json"
SOURCE = "https://raw.githubusercontent.com/tylercamp/palcalc/main/PalCalc.Model/db.json"


def validate(data: dict) -> None:
    for key, minimum in (("Pals", 200), ("PassiveSkills", 80), ("ActiveSkills", 100)):
        if not isinstance(data.get(key), list) or len(data[key]) < minimum:
            raise ValueError(f"{key} does not meet the minimum coverage")
    for key in ("Pals", "PassiveSkills", "ActiveSkills"):
        identifiers = [item.get("InternalName") for item in data[key]]
        if not all(isinstance(item, str) and item for item in identifiers) or len(identifiers) != len(set(identifiers)):
            raise ValueError(f"{key} has invalid or duplicate internal identifiers")


def update_if_available() -> dict:
    if os.environ.get("PALBOX_AUTO_UPDATE", "1") != "1":
        return {"checked": False, "reason": "disabled"}
    try:
        request = Request(SOURCE, headers={"User-Agent": "GlobalPalboxEditor/1.0"})
        with urlopen(request, timeout=8) as response:
            payload = response.read()
        candidate = json.loads(payload)
        validate(candidate)
        digest = hashlib.sha256(payload).hexdigest()
        current = hashlib.sha256(DATABASE.read_bytes()).hexdigest()
        result = {"checked": True, "updated": digest != current, "version": candidate.get("Version"), "sha256": digest}
        if digest != current:
            backup = DATABASE.with_name(f"palcalc-db.json.backup_{datetime.now():%Y%m%d_%H%M%S}")
            shutil.copy2(DATABASE, backup)
            with tempfile.NamedTemporaryFile("wb", delete=False, dir=DATABASE.parent) as file:
                file.write(payload)
                temporary = Path(file.name)
            temporary.replace(DATABASE)
            result["backup"] = str(backup)
        MANIFEST.write_text(json.dumps({"source": SOURCE, "checked_at": datetime.now(timezone.utc).isoformat(), **result}, indent=2), encoding="utf-8")
        return result
    except Exception as error:
        return {"checked": True, "updated": False, "error": str(error)}
