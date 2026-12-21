"""Stable resource identifiers from rang-arena tag v0.4 (4da0435)."""

CLASSES: dict[str, tuple[str, ...]] = {
    "flambeur": ("flambade", "sang_brulant", "aura_sang", "ruee", "rage", "fournaise"),
    "lieur": ("eclat", "grace", "rayon", "halo", "lueur", "jugement"),
    "siphon": ("ponction", "aspiration", "carapace", "onde", "etau", "garde"),
    "lumpen": ("dard", "bave", "peau", "miasmes", "venin", "crachat"),
    "farba": ("chaos", "dissonance", "pesanteur", "echo", "distorsion", "voile"),
}
COMMON_SPELLS = ("rondache", "pas", "souffle", "bandage", "tir", "vigilance")
COLOR_SLOTS = tuple(f"color_{i}" for i in range(1, 6))


def default_colors() -> dict[str, str]:
    # White is a neutral tint for the currently provisional material system.
    return dict.fromkeys(COLOR_SLOTS, "#FFFFFF")


def default_spells(class_id: str) -> list[str]:
    return [*CLASSES[class_id], *COMMON_SPELLS[:4]]


def spells_valid(class_id: str, spells: list[str]) -> bool:
    selected = set(spells)
    return (
        len(spells) == len(selected) == 10
        and set(CLASSES[class_id]).issubset(selected)
        and len(selected.intersection(COMMON_SPELLS)) == 4
    )
