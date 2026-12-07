import numpy as np

import sintetico as S
from manink import analisi, foglio
from manink import inchiostri as INK


def _iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def test_foglio_su_cartella():
    img, vero = S.su_cartella(S.pagina([("A", S.BRUNO)] * 12, seme=3))
    m, box = foglio.rileva(img.astype(np.float32) / 255)
    assert box is not None and _iou(box, vero) > 0.9
    assert not m[:, :20].any()                       # la striscia di carta al bordo resta fuori


def test_scansione_a_piena_pagina():
    img = S.pagina([("A", S.BRUNO)] * 12, seme=3)
    m, box = foglio.rileva(img.astype(np.float32) / 255)
    assert box is None and m.all()


def test_analisi_ignora_cartone(tmp_path):
    img, _ = S.su_cartella(S.pagina([("A", S.BRUNO)] * 12, seme=4))
    S.salva(tmp_path / "foto.png", img)
    r = analisi.analizza([str(tmp_path / "foto.png")])
    assert len(r.inchiostri) == 1 and r.inchiostri[0].nome.startswith("bruno")
    assert len([s for s in r.segmenti if s.parte == 0 and not s.segno]) == 12
    assert r.pagine[0].foglio is not None


def test_valle_fra_due_inchiostri_sovrapposti():
    rng = np.random.default_rng(0)
    a = rng.normal([0, 0], 3.0, (4000, 2))
    b = rng.normal([11, 0], 3.0, (4000, 2))          # nubi che si toccano (rapporto distanza/dispersione ~1.8)
    F = np.r_[a, b]
    assert INK.valle(F, np.array([0.0, 0]), np.array([11.0, 0])) < 0.75
    assert len(INK.raggruppa(F)) == 2
    lunga = rng.normal(0, 1, (8000, 2)) * [8.0, 1.5]  # un solo inchiostro, nube allungata
    assert INK.valle(lunga, np.array([-6.0, 0]), np.array([6.0, 0])) > 0.75
    assert len(INK.raggruppa(lunga)) == 1


def test_cornice_e_croce_sono_segni(tmp_path):
    img = S.con_cornice(S.pagina([("A", S.BRUNO)] * 12, seme=5))
    S.salva(tmp_path / "cornice.png", img)
    r = analisi.analizza([str(tmp_path / "cornice.png")])
    segni = [s for s in r.segmenti if s.segno]
    assert segni and all(s.mano is None for s in segni)
    assert len([s for s in r.segmenti if s.parte == 0 and not s.segno and not s.interlineare]) == 12
