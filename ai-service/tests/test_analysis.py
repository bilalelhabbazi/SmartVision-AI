import pytest

from app.analysis import Detection, analyze, choose_alert, risk_level, risk_score, zone_of

W, H = 900, 600


@pytest.mark.parametrize("x_center, zone", [
    (0, "GAUCHE"), (299.9, "GAUCHE"),
    (300, "CENTRE"), (450, "CENTRE"), (600, "CENTRE"),
    (600.1, "DROITE"), (900, "DROITE"),
])
def test_zone_selon_le_centre_horizontal(x_center, zone):
    assert zone_of((x_center - 10, 0, x_center + 10, 50), W) == zone


@pytest.mark.parametrize("cls, area, zone, frames, expected", [
    ("voiture", 0.25, "CENTRE", 3, 1.00),   # exemples du cahier des charges, § 5.3
    ("chaise", 0.02, "CENTRE", 3, 0.52),
    ("chien", 0.01, "GAUCHE", 1, 0.37),
])
def test_score_exemples_du_cahier(cls, area, zone, frames, expected):
    assert risk_score(cls, area, zone, frames) == pytest.approx(expected, abs=0.005)


def test_taille_et_persistance_plafonnees():
    assert risk_score("voiture", 0.9, "CENTRE", 10) == pytest.approx(1.0)


@pytest.mark.parametrize("score, level", [
    (0.0, "FAIBLE"), (0.399, "FAIBLE"), (0.40, "MOYEN"),
    (0.70, "MOYEN"), (0.701, "ELEVE"), (1.0, "ELEVE"),
])
def test_seuils_des_niveaux(score, level):
    assert risk_level(score) == level


def box(x_center, side):
    """Boîte carrée centrée horizontalement sur x_center."""
    return (x_center - side / 2, 100, x_center + side / 2, 100 + side)


def test_analyze_trie_par_risque_decroissant():
    dets = analyze([
        Detection("chaise", 0.9, box(100, 50)),
        Detection("voiture", 0.9, box(450, 300)),
    ], W, H)
    assert [d.cls for d in dets] == ["voiture", "chaise"]
    assert dets[0].zone == "CENTRE" and dets[0].risk_level == "ELEVE"


def test_pas_d_alerte_si_tout_est_faible():
    dets = analyze([Detection("chien", 0.9, box(100, 30))], W, H)
    assert dets[0].risk_level == "FAIBLE"
    assert choose_alert(dets) is None


def test_alerte_du_risque_le_plus_eleve():
    dets = analyze([
        Detection("personne", 0.9, box(800, 200)),
        Detection("voiture", 0.9, box(450, 300)),
    ], W, H)
    assert choose_alert(dets) == {"trackId": None, "message": "Voiture, devant", "level": "ELEVE"}


@pytest.mark.parametrize("x_center, words", [(100, "à gauche"), (800, "à droite")])
def test_alerte_sur_les_cotes(x_center, words):
    dets = analyze([Detection("bus", 0.9, box(x_center, 280))], W, H)
    assert choose_alert(dets)["message"] == f"Bus, {words}"


def test_regroupement_dans_une_meme_zone():
    dets = analyze([
        Detection("personne", 0.9, box(400, 250)),
        Detection("personne", 0.8, box(500, 250)),
    ], W, H)
    assert choose_alert(dets)["message"] == "Plusieurs personnes, devant"


def test_pas_de_regroupement_entre_zones():
    dets = analyze([
        Detection("velo", 0.9, box(450, 280)),
        Detection("velo", 0.9, box(100, 280)),
    ], W, H)
    assert choose_alert(dets)["message"] == "Vélo, devant"
