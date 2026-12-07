import pytest

import sintetico as S


@pytest.fixture(scope="session")
def lotto(tmp_path_factory):
    """c1: mano A in bruno (12 righe); c2: mano A r.1-5, mano B r.6-12, tutto in bruno,
    con un'aggiunta interlineare rossa fra r.2 e r.3."""
    d = tmp_path_factory.mktemp("lotto")
    p1 = [("A", S.BRUNO)] * 12
    p2 = [("A", S.BRUNO)] * 5 + [("B", S.BRUNO)] * 7
    S.salva(d / "c1.png", S.pagina(p1, seme=1))
    S.salva(d / "c2.png", S.pagina(p2, seme=2, aggiunte=[(2, "et sic", S.ROSSO)]))
    return d, {"c1.png": p1, "c2.png": p2}


@pytest.fixture(scope="session")
def risultato(lotto):
    from manink import analisi
    d, _ = lotto
    return analisi.analizza([str(d / "c1.png"), str(d / "c2.png")])
