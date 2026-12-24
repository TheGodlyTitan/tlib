"""The Areas and Skipped tables, and which module each area covers."""

from area import Area
from constants import AREA_COLUMNS, CROSS, DEPTHS, MODELS, ROLES, SKIPPED_COLUMNS
from document import header, is_none, paths_in, table, with_table
from repo import scope_modules


def load_areas(lines: list[str]) -> list[Area]:
    """Return the areas as written, without their files."""
    return [
        Area(number, name, paths_in(names), *rest)
        for number, name, names, *rest in table(lines, "Areas", AREA_COLUMNS)
    ]


def store_areas(lines: list[str], areas: list[Area]) -> list[str]:
    """Return the document with the Areas table rebuilt."""
    return with_table(
        lines,
        "Areas",
        [
            [
                area.number,
                area.name,
                ", ".join(f"`{name}`" for name in area.names),
                area.depth,
                area.hunter,
                area.verifier,
                area.fixer,
            ]
            for area in areas
        ],
    )


def row_problems(area: Area, place: int) -> list[str]:
    """Return what is wrong with one row, before looking at its modules."""
    problems: list[str] = []
    if area.number != str(place):
        problems.append(f"must have number {place}")
    if area.depth not in DEPTHS:
        problems.append(f"Depth must be one of {", ".join(DEPTHS)}")
    for role in ROLES:
        value = getattr(area, role)
        # bug-fix names the fixer, so a hunt leaves it empty.
        if value not in MODELS and not (role == "fixer" and is_none(value)):
            problems.append(f"{role.title()} must be one of {", ".join(MODELS)}")
    return problems


def assigned(lines: list[str]) -> tuple[list[Area], list[str]]:
    """Return the areas with their files, and every problem in the tables."""
    areas = load_areas(lines)
    owner: dict[str, str] = {}
    problems: list[str]   = []
    for place, area in enumerate(areas, 1):
        label = f"area {area.name}"
        problems += [f"{label}: {p}" for p in row_problems(area, place)]
        for name in area.names:
            if name in owner:
                problems.append(f"{name}: in both {owner[name]} and {area.name}")
            owner[name] = area.name
    for names, _ in table(lines, "Skipped", SKIPPED_COLUMNS):
        for name in paths_in(names):
            if name in owner:
                problems.append(f"{name}: skipped, and in {owner[name]}")
            owner[name] = ""

    by_name = {area.name: area for area in areas}
    used: set[str] = {CROSS}
    modules = scope_modules(header(lines, "Commit"), header(lines, "Scope"))
    for module, path in modules.items():
        # The longest name wins, so one module can leave its package's area.
        parts = module.split(".")
        outer = (".".join(parts[:end]) for end in range(len(parts), 0, -1))
        found = next((name for name in outer if name in owner), None)
        if found is None:
            problems.append(f"{module}: in no area, and not skipped")
            continue
        used.add(found)
        if owner[found]:
            by_name[owner[found]].files[module] = path
    problems += [f"{name}: no such module" for name in owner if name not in used]
    return areas, problems


def fixer_of(areas: list[Area], modules: set[str]) -> str:
    """Return the strongest fixer among the areas of some modules."""
    named = {area.fixer for area in areas if modules & set(area.modules)}
    return next((model for model in MODELS if model in named), "")
