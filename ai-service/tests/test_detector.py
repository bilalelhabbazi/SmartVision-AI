from pathlib import Path

import numpy as np
from PIL import Image

from app.classes import CLASS_WEIGHTS
from app.config import settings
from app.detector import Detector, decode, letterbox, nms


def test_nms_garde_la_meilleure_boite_et_les_boites_separees():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 11, 11], [50, 50, 60, 60]], dtype=np.float32)
    scores = np.array([0.8, 0.9, 0.7], dtype=np.float32)
    assert nms(boxes, scores, 0.45) == [1, 2]


def test_letterbox_conserve_les_proportions():
    tensor, scale, pad_x, pad_y = letterbox(Image.new("RGB", (1280, 640), "white"), 640)
    assert tensor.shape == (1, 3, 640, 640)
    assert scale == 0.5 and pad_x == 0 and pad_y == 160
    assert np.all(tensor[0, :, 0, 0] == np.float32(114 / 255))    # bande de remplissage
    assert np.all(tensor[0, :, 320, 320] == np.float32(1.0))      # image


def fake_output(rows, n_classes=3):
    """Sortie brute YOLO (1, 4 + classes, N) à partir de (cx, cy, w, h, classe, score)."""
    out = np.zeros((1, 4 + n_classes, len(rows)), dtype=np.float32)
    for j, (cx, cy, w, h, cls, score) in enumerate(rows):
        out[0, :4, j] = (cx, cy, w, h)
        out[0, 4 + cls, j] = score
    return out


def test_decode_ignore_les_classes_non_retenues_et_remet_a_l_echelle():
    out = fake_output([
        (320, 320, 100, 100, 0, 0.9),   # classe 0 retenue
        (100, 100, 50, 50, 1, 0.95),    # classe 1 ignorée
        (500, 320, 40, 40, 2, 0.1),     # sous le seuil
    ])
    dets = decode(out, class_ids=np.array([0, 2]), class_names=["personne", "chien"],
                  conf_threshold=0.25, iou_threshold=0.45, max_detections=100,
                  scale=0.5, pad_x=0, pad_y=160, width=1280, height=640)
    assert len(dets) == 1
    d = dets[0]
    assert d.cls == "personne" and abs(d.confidence - 0.9) < 1e-6
    assert d.bbox == (540.0, 220.0, 740.0, 420.0)


def test_decode_nms_par_classe():
    out = fake_output([
        (320, 320, 100, 100, 0, 0.9),
        (322, 322, 100, 100, 0, 0.8),   # doublon de la même classe : supprimé
        (321, 321, 100, 100, 1, 0.7),   # même endroit, autre classe : conservé
    ], n_classes=2)
    dets = decode(out, np.array([0, 1]), ["personne", "velo"], 0.25, 0.45, 100,
                  1.0, 0, 0, 640, 640)
    assert sorted(d.cls for d in dets) == ["personne", "velo"]


BUS = Path(__file__).parent / "assets" / "bus.jpg"


def test_le_modele_connait_toutes_les_classes_sauf_arbre():
    detector = Detector(settings.model_path, 2)
    assert set(detector.class_names) == set(CLASS_WEIGHTS) - {"arbre"}
    found = detector.detect(Image.open(BUS).convert("RGB"), 0.25, 0.45, 100)
    assert {"bus", "personne"} <= {d.cls for d in found}


def test_taille_choisie_a_chaque_appel():
    detector = Detector(settings.model_path, 2)
    session, seen = detector.session, []

    class Spy:
        def run(self, names, inputs):
            seen.append(next(iter(inputs.values())).shape)
            return session.run(names, inputs)

    detector.session = Spy()
    image = Image.open(BUS).convert("RGB")
    large = detector.detect(image, 0.25, 0.45, 100)
    small = detector.detect(image, 0.25, 0.45, 100, 512)
    assert seen == [(1, 3, 640, 640), (1, 3, 512, 512)]
    # Les boîtes restent dans le repère de l'image d'origine, quelle que soit la taille
    boxes = [next(d.bbox for d in found if d.cls == "bus") for found in (large, small)]
    assert max(abs(a - b) for a, b in zip(*boxes)) < 0.03 * image.height
