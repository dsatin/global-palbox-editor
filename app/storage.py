"""Operacoes validadas em GlobalPalStorage."""

import copy
import json
import uuid
from pathlib import Path


EMPTY_UUID = "00000000-0000-0000-0000-000000000000"
FULL_HEALTH_VALUE = 2_000_000_000
LIMITS = {"level": (1, 80), "rank": (1, 5), "iv_hp": (0, 100), "iv_attack": (0, 100), "iv_defense": (0, 100), "soul_hp": (0, 20), "soul_attack": (0, 20), "soul_defense": (0, 20), "soul_work": (0, 20), "trust_level": (0, 10)}
TRUST_POINTS = (0, 6000, 13000, 21000, 30000, 40000, 55000, 80000, 110000, 150000, 200000)
WORK = {"Kindling": "EPalWorkSuitability::EmitFlame", "Watering": "EPalWorkSuitability::Watering", "Planting": "EPalWorkSuitability::Seeding", "GenerateElectricity": "EPalWorkSuitability::GenerateElectricity", "Handiwork": "EPalWorkSuitability::Handcraft", "Gathering": "EPalWorkSuitability::Collection", "Lumbering": "EPalWorkSuitability::Deforest", "Mining": "EPalWorkSuitability::Mining", "MedicineProduction": "EPalWorkSuitability::ProductMedicine", "Cooling": "EPalWorkSuitability::Cool", "Transporting": "EPalWorkSuitability::Transport", "Farming": "EPalWorkSuitability::MonsterFarm"}
DATABASE = Path(__file__).resolve().parent.parent / "data" / "palcalc-db.json"


def values(document: dict) -> list[dict]:
    return document["properties"]["SaveParameterArray"]["value"]["values"]


def params(entry: dict) -> dict:
    return entry["SaveParameter"]["value"]


def scalar(prop: dict, default=None):
    if not isinstance(prop, dict):
        return default
    value = prop.get("value", default)
    return value.get("value", default) if isinstance(value, dict) and "value" in value else value


def character(entry: dict) -> str:
    return str(scalar(params(entry).get("CharacterID"), "None"))


def populated(entry: dict) -> bool:
    return character(entry) not in ("", "None")


def instance(entry: dict) -> str:
    try:
        return str(entry["InstanceId"]["value"]["InstanceId"]["value"])
    except (KeyError, TypeError):
        return EMPTY_UUID


def slot(entry: dict) -> tuple[str, int]:
    try:
        value = params(entry)["SlotId"]["value"]
        return scalar(value["ContainerId"]["value"]["ID"], EMPTY_UUID), int(scalar(value["SlotIndex"], -1))
    except (KeyError, TypeError, ValueError):
        return EMPTY_UUID, -1


def set_scalar(parameters: dict, key: str, value: int, kind: str) -> None:
    encoded = {"type": "None", "value": value} if kind == "ByteProperty" else value
    parameters[key] = {"id": None, "value": encoded, "type": kind}


def set_name(parameters: dict, key: str, value: str) -> None:
    parameters[key] = {"id": None, "value": value, "type": "NameProperty"}


def _base_character(character_id: str) -> str:
    for prefix in ("BOSS_", "Boss_", "PREDATOR_", "Predator_"):
        if character_id.startswith(prefix):
            return character_id[len(prefix):]
    return character_id


def pal_record(character_id: str) -> dict:
    base = _base_character(character_id).casefold()
    for pal in json.loads(DATABASE.read_text(encoding="utf-8"))["Pals"]:
        if str(pal["InternalName"]).casefold() == base:
            return pal
    return {}


def natural_work(character_id: str) -> dict:
    return pal_record(character_id).get("WorkSuitability") or {}


def max_full_stomach(character_id: str) -> float:
    return float(pal_record(character_id).get("MaxFullStomach") or 100)


def set_fixed_point(parameters: dict, key: str, value: int) -> None:
    parameters[key] = {
        "struct_type": "FixedPoint64",
        "struct_id": EMPTY_UUID,
        "id": None,
        "value": {"Value": {"id": None, "value": value, "type": "Int64Property"}},
        "type": "StructProperty",
    }


def set_enum(parameters: dict, key: str, enum_type: str, value: str) -> None:
    parameters[key] = {
        "id": None,
        "value": {"type": enum_type, "value": value},
        "type": "EnumProperty",
    }


def initialize_vitals(parameters: dict, character_id: str) -> None:
    # The game clamps this FixedPoint64 value to the Pal's calculated maximum HP.
    set_fixed_point(parameters, "Hp", FULL_HEALTH_VALUE)
    set_fixed_point(parameters, "ShieldHP", FULL_HEALTH_VALUE)
    set_scalar(parameters, "FullStomach", max_full_stomach(character_id), "FloatProperty")
    set_scalar(parameters, "SanityValue", 100.0, "FloatProperty")
    set_scalar(parameters, "DyingTimer", 0, "IntProperty")
    set_enum(parameters, "PhysicalHealth", "EPalStatusPhysicalHealthType", "EPalStatusPhysicalHealthType::Healthful")
    set_enum(parameters, "WorkerSick", "EPalBaseCampWorkerSickType", "EPalBaseCampWorkerSickType::None")
    set_enum(parameters, "HungerType", "EPalStatusHungerType", "EPalStatusHungerType::Default")
    parameters["bAppliedDeathPenarty"] = {"value": False, "id": None, "type": "BoolProperty"}


def is_alpha(entry: dict) -> bool:
    return character(entry).startswith(("BOSS_", "Boss_"))


def is_lucky(entry: dict) -> bool:
    return bool(scalar(params(entry).get("IsRarePal"), False)) or "Rare" in params(entry).get("PassiveSkillList", {}).get("value", {}).get("values", [])


def set_alpha(entry: dict, enabled: bool) -> None:
    p = params(entry)
    base = _base_character(character(entry))
    set_name(p, "CharacterID", f"BOSS_{base}" if enabled else base)


def set_lucky(entry: dict, enabled: bool) -> None:
    p = params(entry)
    if enabled:
        set_alpha(entry, True)
    p["IsRarePal"] = {"value": enabled, "id": None, "type": "BoolProperty"}
    skills = list(dict.fromkeys(p.get("PassiveSkillList", {}).get("value", {}).get("values", [])))
    if enabled and "Rare" not in skills:
        skills.insert(0, "Rare")
    if not enabled:
        skills = [skill for skill in skills if skill != "Rare"]
    p["PassiveSkillList"] = {"array_type": "NameProperty", "id": None, "value": {"values": skills[:4]}, "type": "ArrayProperty"}


def enum_values(parameters: dict, key: str) -> list[str]:
    return [str(x).split("::")[-1] for x in parameters.get(key, {}).get("value", {}).get("values", [])]


def set_enum_values(parameters: dict, key: str, values: list[str]) -> None:
    parameters[key] = {"array_type": "EnumProperty", "id": None, "value": {"values": [f"EPalWazaID::{value}" for value in values]}, "type": "ArrayProperty"}


def trust_level(parameters: dict) -> int:
    points = max(0, int(scalar(parameters.get("FriendshipPoint"), 0)))
    return max(level for level, requirement in enumerate(TRUST_POINTS) if points >= requirement)


def work_values(parameters: dict) -> dict:
    result = {name: 0 for name in WORK}
    entries = parameters.get("GotWorkSuitabilityAddRankList", {}).get("value", {}).get("values", [])
    inverse = {value: name for name, value in WORK.items()}
    for item in entries if isinstance(entries, list) else []:
        name = inverse.get(str(scalar(item.get("WorkSuitability"), "")))
        if name:
            result[name] = int(scalar(item.get("Rank"), 0))
    return result


def set_work_values(parameters: dict, levels: dict) -> None:
    entries = []
    for name, enum in WORK.items():
        level = int(levels.get(name, 0))
        if not 0 <= level <= 10:
            raise ValueError(f"{name} must be between 0 and 10")
        if not levels.get("__natural__", {}).get(name):
            level = 0
        if level:
            entries.append({"WorkSuitability": {"id": None, "value": {"type": "EPalWorkSuitability", "value": enum}, "type": "EnumProperty"}, "Rank": {"id": None, "value": {"type": "None", "value": level}, "type": "ByteProperty"}})
    parameters["GotWorkSuitabilityAddRankList"] = {"array_type": "StructProperty", "id": None, "value": {"prop_name": "GotWorkSuitabilityAddRankList", "prop_type": "StructProperty", "values": entries, "type_name": "PalWorkSuitabilityInfo", "id": EMPTY_UUID}, "type": "ArrayProperty"}


def set_instance(entry: dict, value: str) -> None:
    entry["InstanceId"]["value"]["InstanceId"]["value"] = value


def set_slot(entry: dict, container: str, index: int) -> None:
    value = params(entry)["SlotId"]["value"]
    value["ContainerId"]["value"]["ID"]["value"] = container
    value["SlotIndex"]["value"] = index


def summary(index: int, entry: dict) -> dict:
    p = params(entry)
    return {"index": index, "character_id": character(entry), "nickname": scalar(p.get("NickName"), ""), "level": scalar(p.get("Level"), 1), "rank": scalar(p.get("Rank"), 1), "trust_level": trust_level(p), "iv_hp": scalar(p.get("Talent_HP"), 0), "iv_attack": scalar(p.get("Talent_Shot"), 0), "iv_defense": scalar(p.get("Talent_Defense"), 0), "soul_hp": scalar(p.get("Rank_HP"), 0), "soul_attack": scalar(p.get("Rank_Attack"), 0), "soul_defense": scalar(p.get("Rank_Defence"), 0), "soul_work": scalar(p.get("Rank_CraftSpeed"), 0), "gender": str(scalar(p.get("Gender"), "")).split("::")[-1], "passives": p.get("PassiveSkillList", {}).get("value", {}).get("values", []), "active_skills": enum_values(p, "EquipWaza"), "mastered_skills": enum_values(p, "MasteredWaza"), "work": work_values(p), "natural_work": natural_work(character(entry)), "alpha": is_alpha(entry), "lucky": is_lucky(entry), "instance_id": instance(entry), "slot": slot(entry)[1]}


def status(document: dict) -> dict:
    entries = values(document)
    filled = [(i, x) for i, x in enumerate(entries) if populated(x)]
    used = {slot(x)[1] for _, x in filled if slot(x)[1] >= 0}
    return {"capacity": len(entries), "used": len(filled), "free_entries": len(entries) - len(filled), "free_slots": len(entries) - len(used), "available": min(len(entries) - len(filled), len(entries) - len(used))}


def list_pals(document: dict) -> list[dict]:
    return [summary(i, entry) for i, entry in enumerate(values(document)) if populated(entry)]


def _empty_slot_template(entries: list[dict]) -> dict | None:
    return next((copy.deepcopy(entry) for entry in entries if not populated(entry)), None)


def _reset_created_entry(entry: dict, character_id: str) -> None:
    p = params(entry)
    set_name(p, "CharacterID", character_id)
    set_name(p, "UniqueNPCID", "None")
    # Clear any cosmetic skin inherited from the clone source; otherwise the game
    # renders the created Pal with the source Pal's skin regardless of CharacterID.
    set_name(p, "SkinName", "None")
    p["SkinAppliedCharacterId"] = {"struct_type": "Guid", "struct_id": EMPTY_UUID, "id": None, "value": EMPTY_UUID, "type": "StructProperty"}
    set_enum(p, "Gender", "EPalGenderType", "EPalGenderType::Male")
    set_scalar(p, "NickName", "", "StrProperty")
    set_scalar(p, "FilteredNickName", "", "StrProperty")
    set_instance(entry, str(uuid.uuid4()))
    for field, value in (("Level", 1), ("Rank", 1), ("Talent_HP", 0), ("Talent_Shot", 0), ("Talent_Defense", 0), ("Rank_HP", 0), ("Rank_Attack", 0), ("Rank_Defence", 0), ("Rank_CraftSpeed", 0)):
        set_scalar(p, field, value, "ByteProperty")
    p["PassiveSkillList"] = {"array_type": "NameProperty", "id": None, "value": {"values": []}, "type": "ArrayProperty"}
    set_enum_values(p, "EquipWaza", [])
    set_enum_values(p, "MasteredWaza", [])
    p["IsRarePal"] = {"value": False, "id": None, "type": "BoolProperty"}
    set_scalar(p, "FriendshipPoint", 0, "IntProperty")
    initialize_vitals(p, character_id)


def update(document: dict, index: int, payload: dict) -> dict:
    entry = values(document)[index]
    if not populated(entry):
        raise ValueError("selected slot is empty")
    original = copy.deepcopy(entry)
    p = params(entry)
    for field, (minimum, maximum) in LIMITS.items():
        if field in payload:
            value = int(payload[field])
            if not minimum <= value <= maximum:
                raise ValueError(f"{field} must be between {minimum} and {maximum}")
            if field == "trust_level":
                set_scalar(p, "FriendshipPoint", TRUST_POINTS[value], "IntProperty")
            else:
                key = {"level": "Level", "rank": "Rank", "iv_hp": "Talent_HP", "iv_attack": "Talent_Shot", "iv_defense": "Talent_Defense", "soul_hp": "Rank_HP", "soul_attack": "Rank_Attack", "soul_defense": "Rank_Defence", "soul_work": "Rank_CraftSpeed"}[field]
                set_scalar(p, key, value, "ByteProperty")
    if "nickname" in payload:
        set_scalar(p, "NickName", str(payload["nickname"])[:32], "StrProperty")
        set_scalar(p, "FilteredNickName", str(payload["nickname"])[:32], "StrProperty")
    if "gender" in payload:
        value = str(payload["gender"]).lower()
        if value not in ("male", "female"):
            raise ValueError("gender must be male or female")
        p["Gender"] = {"id": None, "value": {"type": "EPalGenderType", "value": f"EPalGenderType::{value.title()}"}, "type": "EnumProperty"}
    if "passives" in payload:
        skills = list(dict.fromkeys(payload["passives"]))
        if len(skills) > 4:
            raise ValueError("a Pal can have at most 4 passives")
        p["PassiveSkillList"] = {"array_type": "NameProperty", "id": None, "value": {"values": skills}, "type": "ArrayProperty"}
    if "alpha" in payload:
        set_alpha(entry, bool(payload["alpha"]))
    if "lucky" in payload:
        set_lucky(entry, bool(payload["lucky"]))
    if "active_skills" in payload:
        skills = list(dict.fromkeys(payload["active_skills"]))
        if len(skills) > 3:
            raise ValueError("a Pal can equip at most 3 active skills")
        set_enum_values(p, "EquipWaza", skills)
        mastered = list(dict.fromkeys(payload.get("mastered_skills", enum_values(p, "MasteredWaza")) + skills))
        set_enum_values(p, "MasteredWaza", mastered)
    if "mastered_skills" in payload:
        set_enum_values(p, "MasteredWaza", list(dict.fromkeys(payload["mastered_skills"])))
    if "work" in payload:
        requested = dict(payload["work"])
        requested["__natural__"] = natural_work(character(entry))
        set_work_values(p, requested)
    if entry != original:
        set_instance(entry, str(uuid.uuid4()))
    return summary(index, entry)


def clone(document: dict, source: int, count: int) -> list[dict]:
    if count < 1:
        raise ValueError("quantity must be at least 1")
    entries = values(document)
    original = entries[source]
    if not populated(original):
        raise ValueError("source Pal does not exist")
    info = status(document)
    if count > info["available"]:
        raise ValueError(f"requested {count}, but only {info['available']} safe slots are available")
    container, _ = slot(original)
    if container == EMPTY_UUID:
        raise ValueError("source Pal has no valid container")
    empty = [i for i, entry in enumerate(entries) if not populated(entry)]
    used = {slot(entry)[1] for entry in entries if populated(entry) and slot(entry)[0] == container}
    free_slots = [i for i in range(len(entries)) if i not in used]
    result = []
    for target, storage_slot in zip(empty[:count], free_slots[:count]):
        entry = copy.deepcopy(original)
        set_instance(entry, str(uuid.uuid4()))
        set_slot(entry, container, storage_slot)
        entries[target] = entry
        result.append(summary(target, entry))
    return result


def create(document: dict, character_id: str, count: int) -> list[dict]:
    if count < 1:
        raise ValueError("quantity must be at least 1")
    source = next((i for i, entry in enumerate(values(document)) if populated(entry)), None)
    if source is None:
        entries = values(document)
        info = status(document)
        if count > info["available"]:
            raise ValueError(f"requested {count}, but only {info['available']} safe slots are available")
        targets = [index for index, entry in enumerate(entries) if not populated(entry)][:count]
        for index in targets:
            _reset_created_entry(entries[index], character_id)
        return [summary(index, entries[index]) for index in targets]
    created = clone(document, source, count)
    for item in created:
        entry = values(document)[item["index"]]
        _reset_created_entry(entry, character_id)
        item.update(summary(item["index"], entry))
    return created


def delete(document: dict, indexes: list[int]) -> int:
    entries = values(document)
    template = _empty_slot_template(entries)
    deleted = 0
    for index in sorted(set(indexes)):
        if not 0 <= index < len(entries):
            raise ValueError("slot is outside the storage")
        entry = entries[index]
        if not populated(entry):
            continue
        if template is not None:
            container, storage_slot = slot(entry)
            empty = copy.deepcopy(template)
            set_slot(empty, container, storage_slot)
            entries[index] = empty
        else:
            p = params(entry)
            set_name(p, "CharacterID", "None")
            set_name(p, "UniqueNPCID", "None")
            set_scalar(p, "NickName", "", "StrProperty")
            set_scalar(p, "FilteredNickName", "", "StrProperty")
            set_instance(entry, EMPTY_UUID)
            p["PassiveSkillList"] = {"array_type": "NameProperty", "id": None, "value": {"values": []}, "type": "ArrayProperty"}
            set_enum_values(p, "EquipWaza", [])
            set_enum_values(p, "MasteredWaza", [])
            p["IsRarePal"] = {"value": False, "id": None, "type": "BoolProperty"}
            set_scalar(p, "FriendshipPoint", 0, "IntProperty")
        deleted += 1
    return deleted
