import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data")]
import assembler_v2 as v2
from classes_v2 import CLASSES
from completer import images_for
from visual_genome import boxes_of, class_of


def test_noms_ambigus_seulement_dans_une_rue():
    assert class_of("curb", False) == "bordure" and class_of("yellow curb", False) == "bordure"
    assert class_of("traffic cone", False) == "cone"
    assert class_of("cone", True) == "cone" and class_of("cone", False) is None        # glace, urinoir…
    assert class_of("fence", True) == "barriere" and class_of("fence", False) is None
    assert class_of("bollard", False) == "poteau" and class_of("post", False) is None
    for name in ("ice cream cone", "door handle", "curb cut sign", "ski pole", "bed post", "posts"):
        assert class_of(name, True) is None


def test_objet_annote_deux_fois():
    def obj(name, x):
        return {"names": [name], "x": x, "y": 10, "w": 40, "h": 40}
    boxes = boxes_of([obj("street", 0), obj("cone", 10), obj("cone", 12), obj("cone", 55)], 100, 100)
    assert [b[0] for b in boxes] == ["cone", "cone"]


@pytest.fixture
def dataset(tmp_path):
    def add(root, part, name, text=""):
        for kind in ("images", "labels"):
            (root / kind / part).mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (8, 8)).save(root / "images" / part / f"{name}.jpg")
        (root / "labels" / part / f"{name}.txt").write_text(text)
    for part in v2.PARTS:
        add(tmp_path / "jeu", part, f"open-images_{part}", "15 0.5 0.5 0.2 0.2\n")
        add(tmp_path / "ajouts", part, f"macao_{part}", "15 0.5 0.5 0.1 0.4\n")
    add(tmp_path / "jeu", "train", "obstacles_1")
    add(tmp_path / "jeu", "train", "navigation_7", "7 0.5 0.5 0.2 0.2\n")
    add(tmp_path / "jeu", "test", "coco_000000000009", "7 0.5 0.5 0.2 0.2\n")
    (tmp_path / "ajouts/cones_v1.json").write_text(json.dumps({"navigation_7": [["cone", 0.1, 0.1, 0.3, 0.3]]}))
    return tmp_path


def test_assemblage(dataset, monkeypatch):
    jeu = dataset / "jeu"
    assert v2.remove(jeu, "obstacles") == 1
    for _ in range(2):                                      # relancer ne change rien
        v2.add_prepared(jeu, dataset / "ajouts")
    assert len(list(jeu.glob("images/train/macao_*"))) == v2.REPEAT_BOLLARDS
    assert len(list(jeu.glob("images/test/macao_*"))) == 1  # jamais répétées dans val et test
    assert (jeu / "labels/train/navigation_7.txt").read_text().count(f"{CLASSES.index('cone')} ") == 1

    monkeypatch.setattr(v2.coco, "fetch", lambda url: (jeu / "images/test/macao_test.jpg").read_bytes())
    box = [["bordure", 0.1, 0.1, 0.9, 0.3]]
    v2.add_visual_genome(jeu, [{"id": 1, "url": "http://x/1.jpg", "coco": None, "boxes": box},
                               {"id": 2, "url": "http://x/2.jpg", "coco": 9, "boxes": box},
                               {"id": 3, "url": "http://x/3.jpg", "coco": 10, "boxes": box}])
    assert len(list(jeu.glob("images/*/vg_*"))) == 1        # 9 : enrichie, 10 : licence non libre
    assert "18 " in (jeu / "labels/test/coco_000000000009.txt").read_text()
    v2.summary(jeu)
    (jeu / "labels/val/macao_val.txt").unlink()
    with pytest.raises(SystemExit):
        v2.summary(jeu)


def test_echec_du_telechargement_signale(dataset, monkeypatch):
    def fail(url):
        raise OSError("coupure")
    monkeypatch.setattr(v2.coco, "fetch", fail)
    with pytest.raises(SystemExit):
        v2.add_visual_genome(dataset / "jeu", [{"id": 1, "url": "http://x", "coco": None, "boxes": []}])


def test_le_maitre_ne_touche_pas_val_et_test(dataset):
    parts = {p.parent.name for p in images_for(dataset / "jeu", master=True)}
    assert parts == {"train"}
    assert not any(p.name.startswith("coco_") for p in images_for(dataset / "jeu", master=False))


def test_images_d_une_meme_video_ensemble():
    from rues import series_of
    assert series_of("frame_00CCCC3150_jpg") == series_of("frame_00CCCC4200_jpg") != series_of("frame_00YY3150_jpg")
    assert series_of("10-frame_000600 (1)_jpg") == series_of("12-frame_000900 (1)_jpg")
    assert series_of("10-frame_000600 (1)_jpg") != series_of("10-frame_000600 (11)_jpg")
    assert series_of("photo_5839315138123599390_y_jpg") == series_of("photo_5839315138123599391_y_jpg")
