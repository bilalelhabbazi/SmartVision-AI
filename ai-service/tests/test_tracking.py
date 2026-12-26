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


def test_alerte_apres_deux_images_puis_pas_de_repetition_avant_10_secondes():
    tr, sch = IouTracker(), AlertScheduler()
    assert sch.step(frame(tr, 0.0, CAR_CENTER), 0.0) is None          # pas encore confirmé
    first = sch.step(frame(tr, 0.2, CAR_CENTER), 0.2)
    assert first["message"] == "Voiture, devant" and first["level"] == "ELEVE"
    t = 0.4
    while t < 10.2:
        assert sch.step(frame(tr, t, CAR_CENTER), t) is None
        t = round(t + 0.2, 1)
    assert sch.step(frame(tr, 10.2, CAR_CENTER), 10.2)["message"] == "Voiture, devant"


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


def risky(cls, zone, track_id, level="ELEVE", score=0.8, approaching=False, frames=2):
    d = det(cls, 0, 0, 10, 10)
    d.zone, d.track_id, d.risk_level, d.risk_score = zone, track_id, level, score
    d.approaching, d.consecutive_frames = approaching, frames
    return d


def test_objet_suivant_annonce_apres_la_phrase_en_cours():
    sch = AlertScheduler()
    car, person = risky("voiture", "CENTRE", 1, score=0.9), risky("personne", "DROITE", 2)
    assert sch.step([car, person], 0.0)["message"] == "Voiture, devant"
    assert sch.step([car, person], 1.0) is None                    # la phrase n'est pas finie
    assert sch.step([car, person], 1.5)["message"] == "Personne, à droite"


def test_pas_de_redite_quand_le_suivi_change_d_identifiant():
    sch = AlertScheduler()
    said = [t / 4 for t in range(40) if sch.step([risky("personne", "CENTRE", t)], t / 4)]
    assert said == [0.0]


def test_danger_eleve_qui_s_approche_redit_apres_5_secondes():
    sch = AlertScheduler()
    car = risky("voiture", "CENTRE", 1, approaching=True)
    assert [t for t in range(9) if sch.step([car], t)] == [0, 5]


def test_danger_plus_grave_annonce_aussitot_puis_phrase_coupee_redite():
    sch = AlertScheduler()
    chair, car = risky("chaise", "GAUCHE", 1, "MOYEN", 0.5), risky("voiture", "CENTRE", 2)
    assert sch.step([chair], 0.0)["message"] == "Chaise, à gauche"
    assert sch.step([car, chair], 0.5)["message"] == "Voiture, devant"
    assert sch.step([car, chair], 2.0)["message"] == "Chaise, à gauche"


def test_ce_qui_n_a_pas_ete_dit_passe_avant_une_redite():
    sch = AlertScheduler()
    car, person = risky("voiture", "CENTRE", 1, score=0.9), risky("personne", "DROITE", 2, score=0.75)
    assert sch.step([car], 0.0)["message"] == "Voiture, devant"
    assert sch.step([car, person], 10.0)["message"] == "Personne, à droite"


def test_danger_confirme_pendant_une_phrase_garde_sa_confirmation():
    sch = AlertScheduler()
    sch.step([risky("voiture", "CENTRE", 1)], 0.0)
    assert sch.step([risky("personne", "DROITE", 2)], 1.0) is None
    assert sch.step([risky("personne", "DROITE", 3, frames=1)], 1.5)["message"] == "Personne, à droite"
