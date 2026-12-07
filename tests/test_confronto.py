import csv

import pytest

import sintetico as S
from manink import analisi, confronto, rapporto


@pytest.fixture(scope="module")
def tre_carte(tmp_path_factory):
    """c1r: mano A in bruno; c1v: A (r.1-5) e B (r.6-12) in bruno; c2r: mano B in nero."""
    d = tmp_path_factory.mktemp("manoscritto")
    S.salva(d / "c1r.png", S.pagina([("A", S.BRUNO)] * 12, seme=1))
    S.salva(d / "c1v.png", S.pagina([("A", S.BRUNO)] * 5 + [("B", S.BRUNO)] * 7, seme=2))
    S.salva(d / "c2r.png", S.pagina([("B", S.NERO)] * 12, seme=3))
    return analisi.analizza([str(d / f) for f in ("c1r.png", "c1v.png", "c2r.png")])


def test_profili_per_carta(tre_carte):
    c = {x["carta"]: x for x in tre_carte.confronto["carte"]}
    assert set(c) == {"c1r.png", "c1v.png", "c2r.png"}
    assert len(c["c1r.png"]["inchiostri"]) == 1 and len(c["c2r.png"]["inchiostri"]) == 1
    assert c["c1r.png"]["inchiostri"].keys() != c["c2r.png"]["inchiostri"].keys()
    assert len(c["c1v.png"]["mani"]) == 2 and c["c1v.png"]["cambi_mano"] == 1


def test_stessa_mano_fra_carte(tre_carte):
    coppie = tre_carte.confronto["mani"]["coppie"]
    stesse = [x for x in coppie if x["stessa_etichetta"]]
    diverse = [x for x in coppie if not x["stessa_etichetta"]]
    assert stesse and diverse
    assert all(x["giudizio"] == "simile" for x in stesse), stesse
    assert all(x["giudizio"] == "diversa" for x in diverse), diverse
    assert max(x["R"] for x in stesse) < min(x["R"] for x in diverse)
    assert tre_carte.confronto["mani"]["da_verificare"] == []


def test_inchiostro_coerente_fra_carte(tre_carte):
    for x in tre_carte.confronto["inchiostri_per_carta"]:
        assert x["delta_e_dal_lotto"] < 3, x


def test_uscite_confronto(tre_carte, tmp_path):
    rapporto.tutto(tre_carte, str(tmp_path), con_immagini=False)
    for f in ("confronto_carte.csv", "confronto_inchiostri.csv", "confronto_mani.csv"):
        assert (tmp_path / f).exists()
    righe = list(csv.reader(open(tmp_path / "confronto_mani.csv", encoding="utf-8-sig")))
    assert len(righe) == len(tre_carte.confronto["mani"]["unita"]) + 1
    assert "Confronto fra carte" in confronto.testo(tre_carte.confronto)
    assert "confrontoCorpo" in (tmp_path / "rapporto.html").read_text(encoding="utf-8")


def test_giudizio():
    assert confronto.giudizio(1.0) == "simile"
    assert confronto.giudizio(1.3) == "intermedia"
    assert confronto.giudizio(2.0) == "diversa"
    assert confronto.giudizio(None) == "n.d."
