from app.analysis import Detection, analyze
from app.tracking import AlertScheduler, IouTracker, iou

W, H = 900, 600


def det(cls, x1, y1, x2, y2):
    return Detection(cls, 0.9, (x1, y1, x2, y2))


def test_iou():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert abs(iou((0, 0, 10, 10), (5, 0, 15, 10)) - 1 / 3) < 1e-9


def test_un_objet_garde_son_identifiant_et_compte_les_images():
    tr = IouTracker()
    a = tr.update([det("personne", 100, 100, 200, 300)], 0.0)[0]
    b = tr.update([det("personne", 105, 100, 205, 300)], 0.2)[0]
    c = tr.update([det("personne", 110, 100, 210, 300)], 0.4)[0]
    assert a.track_id == b.track_id == c.track_id
    assert (a.consecutive_frames, b.consecutive_frames, c.consecutive_frames) == (1, 2, 3)


def test_classes_differentes_ou_eloignees_donnent_deux_objets():
    tr = IouTracker()
    tr.update([det("personne", 100, 100, 200, 300)], 0.0)
    out = tr.update([det("velo", 100, 100, 200, 300), det("personne", 600, 100, 700, 300)], 0.2)
    ids = {d.track_id for d in out}
    assert len(ids) == 2 and 1 not in ids


def test_objet_oublie_apres_trop_d_images_manquees():
    tr = IouTracker(max_missed=2)
    first = tr.update([det("chien", 0, 0, 50, 50)], 0.0)[0].track_id
    for i in range(3):
        tr.update([], 0.2 * (i + 1))
    again = tr.update([det("chien", 0, 0, 50, 50)], 0.8)[0]
    assert again.track_id != first


def test_absence_courte_conserve_l_objet_mais_remet_la_persistance_a_un():
    tr = IouTracker(max_missed=3)
    first = tr.update([det("chien", 0, 0, 50, 50)], 0.0)[0]
    tr.update([det("chien", 0, 0, 50, 50)], 0.2)
    tr.update([], 0.4)
    back = tr.update([det("chien", 0, 0, 50, 50)], 0.6)[0]
    assert back.track_id == first.track_id and back.consecutive_frames == 1


def test_approche_detectee_si_la_surface_augmente_de_plus_de_20_pourcent_en_une_seconde():
    tr = IouTracker()
    size = 100.0
    for i in range(6):                       # surface × 1,3 par seconde environ
        d = tr.update([det("voiture", 400, 200, 400 + size, 200 + size)], 0.2 * i)[0]
        size *= 1.055
    assert d.approaching


def test_objet_immobile_ne_s_approche_pas():
    tr = IouTracker()
    for i in range(6):
        d = tr.update([det("voiture", 400, 200, 500, 300)], 0.2 * i)[0]
    assert not d.approaching


def test_l_approche_monte_le_niveau_d_un_cran():
    d = det("chien", 50, 50, 80, 80)
    analyze([d], W, H)
    base = d.risk_level
    d.approaching = True
    analyze([d], W, H)
    assert (base, d.risk_level) == ("FAIBLE", "MOYEN")


def frame(tracker, t, *boxes):
    dets = tracker.update([det(c, *b) for c, b in boxes], t)
    return analyze(dets, W, H)


CAR_CENTER = ("voiture", (300, 100, 600, 500))


def test_alerte_apres_deux_images_puis_pas_de_repetition_avant_5_secondes():
    tr, sch = IouTracker(), AlertScheduler()
    assert sch.step(frame(tr, 0.0, CAR_CENTER), 0.0) is None          # pas encore confirmé
    first = sch.step(frame(tr, 0.2, CAR_CENTER), 0.2)
    assert first["message"] == "Voiture, devant" and first["level"] == "ELEVE"
    t = 0.4
    while t < 5.2:
        assert sch.step(frame(tr, t, CAR_CENTER), t) is None
        t = round(t + 0.2, 1)
    assert sch.step(frame(tr, 5.2, CAR_CENTER), 5.2)["message"] == "Voiture, devant"


def test_nouvelle_alerte_si_le_niveau_augmente():
    tr, sch = IouTracker(), AlertScheduler()
    chair = ("chaise", (420, 250, 480, 310))                   # petite : niveau moyen
    frame(tr, 0.0, chair)
    assert sch.step(frame(tr, 0.2, chair), 0.2)["level"] == "MOYEN"
    big_chair = ("chaise", (330, 100, 570, 560))                # même objet, beaucoup plus proche
    dets = frame(tr, 0.4, ("chaise", (380, 180, 520, 420)))
    sch.step(dets, 0.4)
    dets = frame(tr, 0.6, big_chair)
    alert = sch.step(dets, 0.6)
    assert alert is not None and alert["level"] == "ELEVE"


def test_un_message_de_groupe_n_est_pas_repete_pour_chaque_membre():
    tr, sch = IouTracker(), AlertScheduler()
    p1 = ("personne", (20, 100, 220, 550))
    p2 = ("personne", (60, 120, 260, 560))      # même zone, confirmé une image plus tard
    frame(tr, 0.0, p1)
    first = sch.step(frame(tr, 0.2, p1, p2), 0.2)
    assert first["message"] in {"Personne, à gauche", "Plusieurs personnes, à gauche"}
    t = 0.4
    while t < 5.0:
        assert sch.step(frame(tr, t, p1, p2), t) is None, t
        t = round(t + 0.2, 1)


def test_objet_suivant_annonce_si_le_premier_vient_de_l_etre():
    tr, sch = IouTracker(), AlertScheduler()
    car = CAR_CENTER
    frame(tr, 0.0, car)
    assert sch.step(frame(tr, 0.2, car), 0.2)["message"].startswith("Voiture")
    person = ("personne", (650, 150, 850, 550))
    frame(tr, 0.4, car, person)
    alert = sch.step(frame(tr, 0.6, car, person), 0.6)
    assert alert["message"] == "Personne, à droite"
