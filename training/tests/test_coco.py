import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "data"))
from classes_v2 import CLASSES, COCO_NAMES
from coco import choose, usable
from preparer import CLASSES as V1


def coco():
    def ann(image, cat, crowd=0):
        return {"image_id": image, "category_id": cat, "bbox": [10, 20, 50, 40], "iscrowd": crowd}
    return {
        "categories": [{"id": 1, "name": "person"}, {"id": 2, "name": "dog"}, {"id": 3, "name": "zebra"}],
        "images": [{"id": i, "width": 100, "height": 200, "license": lic} for i, lic in [(1, 4), (2, 1), (3, 5), (4, 4), (5, 4)]],
        "annotations": [ann(1, 1), ann(1, 2), ann(2, 1), ann(3, 1), ann(4, 1, crowd=1), ann(4, 1), ann(5, 3)],
    }


def test_licence_foule_et_boites():
    images = usable(coco())
    assert set(images) == {1, 3}            # 2 : licence non libre, 4 : foule, 5 : autre classe
    assert images[1][1][0] == ("personne", 0.1, 0.1, 0.6, 0.3)


def test_choix_compte_les_images_deja_prises():
    assert choose(usable(coco()), 1) == [1]     # l'image du chien montre aussi une personne


def test_les_numeros_v1_restent_valables():
    assert CLASSES[:len(V1)] == V1 and len(set(CLASSES)) == len(CLASSES)
    assert set(COCO_NAMES.values()) == {*CLASSES[:14], "tram", "canape", "lit", "chat"}
