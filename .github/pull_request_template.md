## Summary

Describe the user-visible behavior and save-format impact.

## Validation

- [ ] `python -m py_compile app/*.py convert_globalpalbox.py`
- [ ] `git diff --check`
- [ ] Container build completed
- [ ] Load, export, and reload behavior checked when save logic changed

## Save Safety

- [ ] Generated files, SAV files, backups, `.env`, and `runtime/` are not included.
- [ ] The change preserves valid Global Palbox slot structure.
