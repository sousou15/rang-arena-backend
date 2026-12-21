"""Stable resource identifiers from rang-arena tag v0.4 (4da0435).

The Godot server compares this catalogue with its own at start-up
(GET /characters/catalogue) and refuses to run if they differ.
"""

CATALOGUE_VERSION = "0.4"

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
    # Fixed Godot order: the six class spells in catalogue order, then four
    # distinct common spells in the order chosen by the player.
    commons = spells[6:]
    return (
        len(spells) == 10
        and tuple(spells[:6]) == CLASSES[class_id]
        and len(set(commons)) == 4
        and set(commons).issubset(COMMON_SPELLS)
    )


def canonical_spells(class_id: str, spells: list[str]) -> list[str]:
    """Reorder a valid V0.5 spell list into the fixed Godot order."""
    commons = [spell for spell in spells if spell in COMMON_SPELLS]
    return [*CLASSES[class_id], *commons]
