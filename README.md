# Global Palbox Editor

Global Palbox Editor is a local web editor for Palworld 1.0
`GlobalPalStorage.sav` files. It runs in a Podman container, accesses one
explicitly mounted save directory, and never uploads save files to a remote
service.

> This project is not affiliated with Pocketpair. Palworld names, game data,
> and visual assets remain the property of their respective owners.

## Features

- Load and reload the mounted `GlobalPalStorage.sav` without restarting.
- Create, clone, edit, select, and remove Pals while preserving Palbox slots.
- Export to the mounted source SAV with retention of the three latest backups.
- Edit level, rank, Trust, gender, IVs, souls, Alpha/Lucky state, skills, and work suitability.
- Create Pals with full HP, species-specific maximum hunger, full sanity, and healthy status.
- Use an offline catalog of Pals, icons, active skills, passive effects, and work suitability.

## Requirements

- Podman 4+
- A Compose provider for Podman (`podman-compose` or Docker Compose compatibility)
- A local Palworld save directory containing `GlobalPalStorage.sav`

Stop Palworld before exporting or reloading a save. The game can overwrite the
file while it is running.

## Quick Start

```bash
cp .env.example .env
# Edit .env and set PALWORLD_SAVES_DIR.
podman compose up --build
```

Open `http://127.0.0.1:8000`. The save directory is mounted at `/saves`. The
editor automatically loads `/saves/GlobalPalStorage.sav`, or the filename set
in `PALWORLD_SAV_FILE`.

## Save Workflow

1. Make changes in the editor.
2. Select **Export SAV** to write to the mounted host save.
3. The editor creates a backup before writing and retains only the latest three.
4. Select **Reload SAV** after adding Pals with the game or another tool.
   Reload discards changes that have not been exported.
5. Select **Restore backup** to restore a retained version. The current save is
   backed up before restoration.

Generated `runtime/`, converted JSON, local virtual environments, SAV files,
backups, and `.env` are ignored and must not be added to pull requests.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

PALBOX_DEFAULT_SAV=/absolute/path/to/GlobalPalStorage.sav .venv/bin/python -m app.server
```

The local server listens on `http://127.0.0.1:8000`. Before opening a pull
request, run:

```bash
.venv/bin/python -m py_compile app/*.py convert_globalpalbox.py
git diff --check
```

## Project Layout

- `app/`: save codec, storage validation, catalog, updater, and HTTP server.
- `web/`: browser UI and local visual assets.
- `data/`: versioned offline Pal catalog and provenance manifest.
- `runtime/`: ignored cache and converted documents created at runtime.
- `compose.yaml` and `Containerfile`: Podman container configuration.

## Data Updates

The application checks the local catalog when it starts. Replacements must pass
coverage and identifier validation; the current catalog is backed up before a
replacement. See [data/README.md](data/README.md) for provenance details.

## Contributing

Keep changes scoped, avoid generated files, run the validation commands above,
and describe save-format behavior in pull requests. The PR template is at
`.github/pull_request_template.md`.

## License

This repository is **source-available**, not OSI Open Source, under the
[PolyForm Noncommercial 1.0.0](LICENSE). It permits use, modification, and
distribution for noncommercial purposes only. Commercial use requires a
separate license from the copyright holder. See [NOTICE](NOTICE) for
third-party data and asset notices.
