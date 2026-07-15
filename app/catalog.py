"""Catalogo local de Pals e habilidades."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "data" / "palcalc-db.json"


def load() -> dict:
    return json.loads(DATABASE.read_text(encoding="utf-8"))


def catalog() -> dict:
    data = load()
    pals = []
    for pal in data["Pals"]:
        names = pal.get("LocalizedNames") or {}
        internal = pal["InternalName"]
        icon_id = internal.removeprefix("BOSS_").removeprefix("PREDATOR_")
        pals.append({
            "id": internal,
            "name": names.get("en") or pal["Name"],
            "icon": f"/assets/pals/T_{icon_id}_icon_normal.webp",
            "elements": [x for x in (pal.get("ElementType1"), pal.get("ElementType2")) if x and x != "None"],
            "work": pal.get("WorkSuitability", {}),
        })
    passives = []
    for item in data["PassiveSkills"]:
        if not item.get("IsStandardPassiveSkill"):
            continue
        rank = int(item.get("Rank") or 0)
        icon_rank = min(4, max(1, abs(rank)))
        icon_name = f"T_icon_skillstatus_rank_arrow_{icon_rank:02d}{'_negative' if rank < 0 else ''}.webp"
        passives.append({
            "id": item["InternalName"],
            "name": (item.get("LocalizedNames") or {}).get("en") or item["Name"],
            "description": (item.get("LocalizedDescriptions") or {}).get("en") or item.get("Description", ""),
            "rank": rank,
            "icon": f"/assets/passives/{icon_name}",
            "random": item.get("RandomInheritanceAllowed", False),
        })
    active = []
    for item in data["ActiveSkills"]:
        names = item.get("LocalizedNames") or {}
        element = item.get("ElementInternalName") or "Neutral"
        icon_element = {"Fire": "Flame", "Ice": "Frost", "Thunder": "Electric", "Electricity": "Electric", "Earth": "Earth", "Ground": "Earth", "Leaf": "Grass", "Grass": "Grass", "Aqua": "Water", "Water": "Water", "Dark": "Dark", "Dragon": "Dragon", "Normal": "Neutral", "Neutral": "Neutral"}.get(element, "Neutral")
        active.append({"id": item["InternalName"], "name": names.get("en") or item["Name"], "element": element, "power": item.get("Power"), "cooldown": item.get("CooldownSeconds"), "icon": f"/assets/skill-fruits/T_itemicon_Consume_SkillCard_{icon_element}.webp"})
    return {"pals": sorted(pals, key=lambda x: x["name"]), "passives": sorted(passives, key=lambda x: x["name"]), "active_skills": sorted(active, key=lambda x: x["name"])}
