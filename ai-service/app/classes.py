"""Classes d'obstacles du projet. Liste complète et sources : docs/classes.md."""

# Poids de danger C utilisé dans le score de risque.
# Le modèle v2 les reconnaît toutes, sauf « arbre ».
CLASS_WEIGHTS: dict[str, float] = {
    # Classes qui existent dans COCO
    "voiture": 1.0,
    "bus": 1.0,
    "tram": 1.0,
    "camion": 1.0,
    "moto": 1.0,
    "velo": 0.8,
    "borne_incendie": 0.7,
    "horodateur": 0.7,
    "personne": 0.6,
    "chien": 0.6,
    "banc": 0.6,
    "chaise": 0.5,
    "table": 0.5,
    "valise": 0.5,
    "plante": 0.5,
    "canape": 0.5,
    "lit": 0.5,
    "chat": 0.5,
    # Classes ajoutées par le projet
    "escalier": 1.0,
    "trou": 1.0,
    "bordure": 0.9,
    "poteau": 0.8,
    "barriere": 0.8,
    "arbre": 0.7,
    "poubelle": 0.6,
    "cone": 0.6,
    "porte": 0.5,
}

# Noms du modèle -> classes du projet.
# Le modèle entraîné utilise les noms du projet ; les noms anglais permettent de charger
# aussi un modèle COCO. Les autres classes sont ignorées
# (les feux et les panneaux sont exclus volontairement : cahier des charges, § 5.1).
MODEL_NAME_TO_CLASS: dict[str, str] = {
    "person": "personne",
    "bicycle": "velo",
    "car": "voiture",
    "motorcycle": "moto",
    "bus": "bus",
    "train": "tram",
    "truck": "camion",
    "fire hydrant": "borne_incendie",
    "parking meter": "horodateur",
    "bench": "banc",
    "dog": "chien",
    "chair": "chaise",
    "dining table": "table",
    "suitcase": "valise",
    "potted plant": "plante",
    "couch": "canape",
    "bed": "lit",
    "cat": "chat",
    **{name: name for name in CLASS_WEIGHTS},
}

# Libellés prononcés : (singulier, pluriel)
LABELS: dict[str, tuple[str, str]] = {
    "voiture": ("Voiture", "Voitures"),
    "bus": ("Bus", "Bus"),
    "tram": ("Tram ou train", "Trams ou trains"),
    "camion": ("Camion", "Camions"),
    "moto": ("Moto", "Motos"),
    "velo": ("Vélo", "Vélos"),
    "borne_incendie": ("Borne d'incendie", "Bornes d'incendie"),
    "horodateur": ("Horodateur", "Horodateurs"),
    "personne": ("Personne", "Personnes"),
    "chien": ("Chien", "Chiens"),
    "banc": ("Banc", "Bancs"),
    "chaise": ("Chaise", "Chaises"),
    "table": ("Table", "Tables"),
    "valise": ("Valise", "Valises"),
    "plante": ("Plante", "Plantes"),
    "canape": ("Canapé", "Canapés"),
    "lit": ("Lit", "Lits"),
    "chat": ("Chat", "Chats"),
    "escalier": ("Escalier", "Escaliers"),
    "trou": ("Trou ou plaque", "Trous ou plaques"),
    "bordure": ("Bordure de trottoir", "Bordures de trottoir"),
    "poteau": ("Poteau", "Poteaux"),
    "barriere": ("Barrière", "Barrières"),
    "arbre": ("Arbre", "Arbres"),
    "poubelle": ("Poubelle", "Poubelles"),
    "cone": ("Cône", "Cônes"),
    "porte": ("Porte", "Portes"),
}

assert CLASS_WEIGHTS.keys() == LABELS.keys()
