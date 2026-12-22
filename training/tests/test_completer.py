import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from completer import additions, iou


def test_recouvrement():
    assert iou((0, 0, 1, 1), (0, 0, 1, 1)) > 0.99
    assert iou((0, 0, 0.4, 0.4), (0.5, 0.5, 1, 1)) == 0


def test_garde_les_annotations_existantes():
    human = [(0.1, 0.1, 0.5, 0.9)]
    found = [("personne", (0.11, 0.1, 0.5, 0.9)), ("voiture", (0.6, 0.6, 0.9, 0.9)), ("camion", (0.6, 0.61, 0.9, 0.9))]
    new = additions(human, found)
    assert new == [("voiture", (0.6, 0.6, 0.9, 0.9))]
    assert additions(human + [b for _, b in new], found) == []      # relancer n'ajoute rien
