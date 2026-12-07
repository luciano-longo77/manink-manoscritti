import numpy as np

import sintetico as S
from manink import analisi
from manink.parametri import Parametri


def _principali(r, immagine=None):
    return [s for s in r.segmenti if s.parte == 0 and not s.interlineare
            and (immagine is None or s.immagine == immagine)]


def test_righe_e_interlineo(risultato, lotto):
    _, verita = lotto
    princ = _principali(risultato)
    assert len(princ) == sum(len(v) for v in verita.values())
    assert all(s.inchiostro == "ink1" for s in princ)
    inter = [(s.immagine, s.riga, s.inchiostro) for s in risultato.segmenti if s.interlineare]
    assert inter == [("c2.png", "2+", "ink2")]


def test_due_mani_stesso_inchiostro(risultato, lotto):
    _, verita = lotto
    vere = np.array([m for v in verita.values() for m, _ in v])
    trovate = np.array([s.mano for s in _principali(risultato)])
    assert len(set(trovate)) == 2
    for m in set(trovate):
        sel = vere[trovate == m]
        assert (sel == sel[0]).mean() >= 0.9, (m, sel)
    cambi = [(s.immagine, s.riga) for s in _principali(risultato) if s.cambio_mano]
    assert ("c2.png", "6") in cambi


def test_coordinate_in_scala_originale(lotto):
    d, _ = lotto
    par = Parametri()
    par.immagine.lato_max = 700                       # riduzione forte
    r = analisi.analizza([str(d / "c1.png")], par)
    x0, y0, x1, y1 = _principali(r)[0].box
    assert abs(y0 - (S.Y0 - 25)) < 15 and abs(x0 - S.X0) < 12     # in pixel della pagina 1100x1400


def test_nessuna_divisione_spuria(lotto):
    d, _ = lotto
    r = analisi.analizza([str(d / "c1.png")])
    assert len(r.inchiostri) == 1
    assert {s.mano for s in r.segmenti if s.mano} == {"h1"}
    assert not any(s.cambio_mano for s in r.segmenti)


def test_riferimenti(lotto, tmp_path):
    d, _ = lotto
    rif = {}
    for m in "AB":
        (tmp_path / m).mkdir()
        S.salva(tmp_path / m / "camp.png", S.pagina([(m, S.NERO)] * 6, seme=7))
        rif[m] = [str(tmp_path / m / "camp.png")]
    r = analisi.analizza([str(d / "c2.png")], riferimenti=rif)
    att = [s.mano for s in _principali(r)]
    assert att[:5].count("A") >= 4 and att[5:].count("B") >= 6, att
    assert r.mani["accuratezza_loo_riferimenti"] >= 0.9


def test_solo_hinge(lotto):
    """I descrittori sono configurabili; anche senza VLAD le due mani si separano."""
    d, _ = lotto
    par = Parametri()
    par.mani.descrittori = ["hinge", "scalari"]
    r = analisi.analizza([str(d / "c2.png")], par)
    att = [s.mano for s in _principali(r)]
    assert len(set(att[:5])) == 1 and len(set(att[5:])) == 1 and att[0] != att[-1], att
