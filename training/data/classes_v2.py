"""Classes du modèle v2. Les 18 premières gardent leur numéro : les annotations v1 restent valables."""
CLASSES = ["voiture", "bus", "camion", "moto", "velo", "borne_incendie", "horodateur", "personne", "chien", "banc",
           "chaise", "table", "valise", "plante",
           "escalier", "poteau", "porte", "poubelle",
           "bordure", "barriere", "cone", "trou",
           "tram", "canape", "lit", "chat"]

# Classes COCO utiles, avec leur nom COCO
COCO_NAMES = {"car": "voiture", "bus": "bus", "truck": "camion", "motorcycle": "moto", "bicycle": "velo",
              "fire hydrant": "borne_incendie", "parking meter": "horodateur", "person": "personne", "dog": "chien",
              "bench": "banc", "chair": "chaise", "dining table": "table", "suitcase": "valise",
              "potted plant": "plante", "train": "tram", "couch": "canape", "bed": "lit", "cat": "chat"}
