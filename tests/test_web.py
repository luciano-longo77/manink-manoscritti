import json
import os
import re
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RADICE, "web"))

import costruisci  # noqa: E402


def _sorgenti(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="manink-sorgenti">(.*?)</script>', html, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def test_pagina_incorpora_i_sorgenti(tmp_path):
    costruisci.main(["-o", str(tmp_path)])
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    s = _sorgenti(html)
    assert "manink/analisi.py" in s and "manink/confronto.py" in s and "manink/modelli/rapporto.html" in s
    assert (tmp_path / "manink.html").read_text(encoding="utf-8") == html
    assert (tmp_path / ".nojekyll").exists()


def test_manink_html_aggiornato():
    """manink.html (la pagina da aprire con doppio clic) deve contenere il codice attuale.
    Se fallisce: python web/costruisci.py --file manink.html"""
    with open(os.path.join(RADICE, "manink.html"), encoding="utf-8") as f:
        assert _sorgenti(f.read()) == costruisci.sorgenti()


def test_modello_non_costruito_segnalato():
    with open(os.path.join(RADICE, "web", "index.html"), encoding="utf-8") as f:
        assert "MODELLO della pagina" in f.read()


def test_chiusura_dipendenze():
    lock = {"packages": {"scikit-image": {"depends": ["lazy_loader", "numpy"]},
                         "lazy-loader": {"depends": []}, "numpy": {"depends": []}}}
    assert costruisci.chiusura(lock, ["scikit-image"]) == {"scikit-image", "lazy-loader", "numpy"}
