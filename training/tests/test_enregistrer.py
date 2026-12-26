import pytest

from enregistrer import courbes, reglages, scores, termines


@pytest.fixture
def run(tmp_path):
    d = tmp_path / "v9-s"
    d.mkdir()
    (d / "args.yaml").write_text('model: /content/x/weights/last.pt\nepochs: 80\nbatch: 64\ndevice: ""\nproject: /content/x\n')
    (d / "results.csv").write_text("epoch,time,train/box_loss,metrics/mAP50(B),lr/pg0\n1,10,1.5,0.2,0.01\n2,20,1.2,0.4,0.01\n")
    entete = "classe,objets,precision,rappel,mAP50,mAP50-95\n"
    (d / "test_par_classe.csv").write_text(entete + "bus,4,0.8,0.6,0.7,0.5\nchat,2,0.4,0.2,0.3,0.1\n")
    (d / "test_commun_par_classe.csv").write_text(entete + "porte,4,0.8,0.6,0.7,0.5\n")
    return d


def test_reglages_utiles_avec_le_modele_de_depart(run):
    (run / "termine.json").write_text('{"modele": "yolo11s.pt"}')
    assert reglages(run) == {"model": "yolo11s.pt", "epochs": "80", "batch": "64"}


def test_courbes_par_epoque_avec_des_noms_acceptes(run):
    assert courbes(run) == [("train/box_loss", 1.5, 1), ("val/mAP50", 0.2, 1), ("train/box_loss", 1.2, 2), ("val/mAP50", 0.4, 2)]


def test_scores_nommes_selon_le_jeu(run):
    s = scores(run, "v9")
    assert s["test_jeu_v9/mAP50/bus"] == 0.7 and s["test_jeu_v9/mAP50/moyenne"] == pytest.approx(0.5)
    assert s["test_commun/rappel/porte"] == 0.6
    assert not any(k.startswith("test_rue") for k in s)


def test_entrainement_interrompu_ignore(run):
    assert termines(run.parent) == []
    (run / "termine.json").write_text("{}")
    assert termines(run.parent) == [run]
