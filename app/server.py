"""Servidor HTTP local do editor, iniciado em http://127.0.0.1:8000."""

import json
import os
import shutil
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from app import catalog, codec, storage
from app.database_update import update_if_available


ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
MAX_BACKUPS = 3
SESSION: dict = {}
STARTUP_ERROR = ""


def backups_for(destination: Path) -> list[Path]:
    return sorted(
        destination.parent.glob(f"{destination.name}.backup_*"),
        key=lambda backup: backup.stat().st_mtime,
        reverse=True,
    )


def prune_backups(destination: Path) -> list[Path]:
    backups = backups_for(destination)
    for backup in backups[MAX_BACKUPS:]:
        backup.unlink()
    return backups[:MAX_BACKUPS]


def backup_payload(destination: Path) -> list[dict]:
    return [
        {
            "name": backup.name,
            "created_at": datetime.fromtimestamp(backup.stat().st_mtime).isoformat(timespec="seconds"),
        }
        for backup in prune_backups(destination)
    ]


def create_backup(destination: Path) -> Path:
    backup = destination.with_name(f"{destination.name}.backup_{datetime.now():%Y%m%d_%H%M%S_%f}")
    shutil.copy2(destination, backup)
    return backup


def state() -> dict:
    if not SESSION:
        return {"loaded": False, "error": STARTUP_ERROR}
    return {
        "loaded": True,
        "sav_path": str(SESSION["sav_path"]),
        "json_path": str(SESSION["json_path"]),
        "storage": storage.status(SESSION["document"]),
        "pals": storage.list_pals(SESSION["document"]),
        "backups": backup_payload(SESSION["sav_path"]),
    }


def load_save(source: Path) -> dict:
    if source.name != "GlobalPalStorage.sav" or not source.is_file():
        raise ValueError("GlobalPalStorage.sav was not found in the mounted directory")
    document, save_type = codec.sav_to_document(source)
    json_path = ROOT / "converted" / f"{source.stem}.json"
    json_path.parent.mkdir(exist_ok=True)
    codec.save_document(document, json_path)
    SESSION.update(document=document, save_type=save_type, sav_path=source, json_path=json_path)
    prune_backups(source)
    return state()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def log_message(self, format, *args):
        return

    def _json(self, payload: dict, status=HTTPStatus.OK):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/catalog":
            return self._json(catalog.catalog())
        if path == "/api/state":
            return self._json(state())
        return super().do_GET()

    def do_POST(self):
        try:
            path = urlparse(self.path).path
            body = self._body()
            if not SESSION:
                raise ValueError("load the mounted save when the container starts")
            if path == "/api/reload":
                return self._json(load_save(SESSION["sav_path"]))
            if path == "/api/update":
                result = storage.update(SESSION["document"], int(body["index"]), body["values"])
                codec.save_document(SESSION["document"], SESSION["json_path"])
                return self._json({"pal": result, "state": state()})
            if path == "/api/clone":
                result = storage.clone(SESSION["document"], int(body["index"]), int(body["count"]))
                codec.save_document(SESSION["document"], SESSION["json_path"])
                return self._json({"created": result, "state": state()})
            if path == "/api/create":
                result = storage.create(SESSION["document"], str(body["character_id"]), int(body["count"]))
                codec.save_document(SESSION["document"], SESSION["json_path"])
                return self._json({"created": result, "state": state()})
            if path == "/api/delete":
                deleted = storage.delete(SESSION["document"], [int(index) for index in body["indexes"]])
                codec.save_document(SESSION["document"], SESSION["json_path"])
                return self._json({"deleted": deleted, "state": state()})
            if path == "/api/export":
                destination = SESSION["sav_path"]
                backup = None
                if destination.exists():
                    backup = create_backup(destination)
                temporary = destination.with_suffix(".sav.tmp")
                codec.document_to_sav(SESSION["document"], SESSION["save_type"], temporary)
                temporary.replace(destination)
                return self._json({"path": str(destination), "backup": str(backup) if backup else None, "state": state()})
            if path == "/api/rollback":
                name = Path(str(body["backup"])).name
                backup = next((item for item in backups_for(SESSION["sav_path"]) if item.name == name), None)
                if backup is None:
                    raise ValueError("backup not found")
                create_backup(SESSION["sav_path"])
                shutil.copy2(backup, SESSION["sav_path"])
                return self._json({"state": load_save(SESSION["sav_path"]), "restored": backup.name})
            self._json({"error": "route not found"}, HTTPStatus.NOT_FOUND)
        except (KeyError, ValueError, OSError) as error:
            self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
        except Exception as error:
            self._json({"error": f"internal failure: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)


def main():
    global STARTUP_ERROR
    update_if_available()
    default_save = os.environ.get("PALBOX_DEFAULT_SAV")
    if default_save:
        try:
            load_save(Path(default_save))
        except Exception as error:
            STARTUP_ERROR = f"could not load the mounted save: {error}"
    else:
        STARTUP_ERROR = "PALBOX_DEFAULT_SAV is not set"
    host = os.environ.get("PALBOX_HOST", "0.0.0.0")
    port = int(os.environ.get("PALBOX_PORT", "8000"))
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
