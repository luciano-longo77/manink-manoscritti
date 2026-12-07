import cv2
import numpy as np

import sintetico as S
from manink import analisi, inchiostri
from manink.parametri import Parametri


def test_nomi_tinte():
    assert inchiostri.nomina(25, 1, 1) == "nero"
    assert inchiostri.nomina(45, 40, 25) == "rosso"
    assert inchiostri.nomina(35, 8, 20).startswith("bruno")
    assert inchiostri.nomina(40, 5, -30) == "blu"
    assert inchiostri.nomina(16, 3.4, -7.7) == "nero"       # nero con lieve dominante fredda


def test_firma_invariante_al_carico():
    """La firma OD non cambia con il carico d'inchiostro (Beer-Lambert)."""
    od = -np.log(np.array([[0.4, 0.3, 0.2]]))
    for t in (0.3, 1.0, 2.5):
        np.testing.assert_allclose(inchiostri.firma(od * t), inchiostri.firma(od), atol=1e-9)


def test_base_ortogonale():
    for n in (3, 4, 5):
        Q = inchiostri.base_ortogonale(n)
        np.testing.assert_allclose(Q.T @ Q, np.eye(n - 1), atol=1e-9)
        np.testing.assert_allclose(np.ones(n) @ Q, 0, atol=1e-9)


def test_lotto_due_inchiostri(risultato):
    nomi = [i.nome for i in risultato.inchiostri]
    assert len(nomi) == 2, nomi
    assert nomi[0].startswith("bruno") and nomi[1] == "rosso"


def test_jpeg_bruno_nero_rosso(tmp_path):
    """Bruno, nero e rosso su JPEG q=80: tre inchiostri, il nero non va spezzato."""
    img = S.pagina([("A", S.BRUNO)] * 6 + [("B", S.NERO)] * 6, seme=5, aggiunte=[(3, "uel ita", S.ROSSO)])
    p = tmp_path / "c3r.jpg"
    cv2.imwrite(str(p), cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])
    r = analisi.analizza([str(p)])
    nomi = sorted(i.nome for i in r.inchiostri)
    assert len(nomi) == 3, nomi
    assert "rosso" in nomi and "nero" in nomi


def test_metamerismo_con_banda_ir(tmp_path):
    """Due inchiostri identici nel visibile ma diversi all'infrarosso (es. ferrogallico,
    trasparente all'IR, contro nerofumo, opaco): indistinguibili in RGB, separati con la banda IR."""
    rgb = S.carta(seme=3)
    ir = np.full(rgb.shape[:2], 230.0)
    for i in range(10):
        a = S.tratto(rgb.shape[:2], S.TESTI[i % 8], S.X0, S.Y0 + i * S.PASSO, "A")
        S.stendi(rgb, a, S.NERO, i)
        ir = ir * (1 - a) + (40.0 if i < 5 else 200.0) * a
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    S.salva(tmp_path / "m.png", rgb)
    S.salva(tmp_path / "m_ir.png", np.clip(ir, 0, 255).astype(np.uint8))

    solo_rgb = analisi.analizza([str(tmp_path / "m.png")])
    assert len(solo_rgb.inchiostri) == 1

    par = Parametri()
    par.immagine.bande_extra = ["ir"]
    con_ir = analisi.analizza([str(tmp_path / "m.png")], par)
    assert len(con_ir.inchiostri) == 2
    princ = [s for s in con_ir.segmenti if s.parte == 0]
    assert len({s.inchiostro for s in princ[:5]}) == 1
    assert len({s.inchiostro for s in princ[5:]}) == 1
    assert princ[0].inchiostro != princ[-1].inchiostro
