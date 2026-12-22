import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "data"))
from preparer import OBSTACLES_PHOTO, Item, assign, group_items, original_name, stair_box, yolo_box


def test_escalier_une_boite_autour_des_marches():
    lines = ["0 100 50 300 60", "0 90 100 310 110", "1 80 200 320 210"]
    assert stair_box(lines, 400, 400) == ("escalier", 0.2, 0.125, 0.8, 0.525)
    assert stair_box(lines[:2], 400, 400) is None


def test_boite_et_contour():
    assert yolo_box("bus", [0.5, 0.5, 0.2, 0.4]) == ("bus", 0.4, 0.3, 0.6, 0.7)
    assert yolo_box("bus", [0.1, 0.2, 0.5, 0.3, 0.3, 0.9]) == ("bus", 0.1, 0.2, 0.5, 0.9)
    assert yolo_box("bus", [0.95, 0.5, 0.2, 0.2])[3] == 1.0        # ne dépasse pas l'image
    assert yolo_box("bus", [0.5, 0.5, 0.01, 0.01]) is None         # trop petite


def test_copies_et_images_du_web():
    assert original_name(Path("rue_jpg.rf.ab12.jpg")) == "rue_jpg"
    assert OBSTACLES_PHOTO.match("1_05_2_1_01_1_20210808_0000158917_jpg")
    for name in ("iStock-1441444194_jpg", "image101_jpg", "curb11_jpg", "images-12_jpeg"):
        assert not OBSTACLES_PHOTO.match(name)


def test_images_proches_dans_la_meme_partie():
    rng = np.random.default_rng(0)
    prints = rng.integers(0, 256, (200, 32), dtype=np.uint8)
    prints[1] = prints[0]
    prints[1, 0] ^= 0b111                                           # presque la même image
    items = [Item(Path(str(i)), "a", str(i)) for i in range(200)]
    items[5].series = items[6].series = "même lieu"
    items[7].train_only = True
    groups = group_items(items, prints)
    parts = assign(items, groups)
    assert groups[0] == groups[1] and groups[5] == groups[6] and groups[2] != groups[3]
    assert parts[7] == "train" and set(parts) == {"train", "val", "test"}
    assert parts == assign(items, groups)
