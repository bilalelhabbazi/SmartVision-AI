"""Classes d'obstacles du projet (cahier des charges, § 5.1)."""

# Poids de danger C utilisé dans le score de risque
CLASS_WEIGHTS: dict[str, float] = {
    "voiture": 1.0,
    "bus": 1.0,
    "camion": 1.0,
    "moto": 1.0,
    "escalier": 1.0,
    "velo": 0.8,
    "poteau": 0.8,
    "personne": 0.6,
    "chien": 0.6,
    "chaise": 0.5,
    "porte": 0.5,
}

# Noms du modèle -> classes du projet.
# Le modèle préentraîné utilise les noms COCO en anglais ; le modèle réentraîné
# utilisera directement les noms du projet. Les autres classes sont ignorées.
MODEL_NAME_TO_CLASS: dict[str, str] = {
    "person": "personne",
    "bicycle": "velo",
    "car": "voiture",
    "motorcycle": "moto",
    "bus": "bus",
    "truck": "camion",
    "dog": "chien",
    "chair": "chaise",
    **{name: name for name in CLASS_WEIGHTS},
}

# Libellés prononcés : (singulier, pluriel)
LABELS: dict[str, tuple[str, str]] = {
    "voiture": ("Voiture", "Voitures"),
    "bus": ("Bus", "Bus"),
    "camion": ("Camion", "Camions"),
    "moto": ("Moto", "Motos"),
    "escalier": ("Escalier", "Escaliers"),
    "velo": ("Vélo", "Vélos"),
    "poteau": ("Poteau", "Poteaux"),
    "personne": ("Personne", "Personnes"),
    "chien": ("Chien", "Chiens"),
    "chaise": ("Chaise", "Chaises"),
    "porte": ("Porte", "Portes"),
}
