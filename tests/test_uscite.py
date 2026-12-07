import csv
import json
import xml.dom.minidom

import pytest

from manink import cli, parametri, rapporto, valuta


def test_uscite_complete(risultato, tmp_path):
    rapporto.tutto(risultato, str(tmp_path))
    for f in ("analisi.json", "segmenti.csv", "proposte_tei.xml", "rapporto.html",
              "c2_inchiostri.png", "c2_mani.png", "c2_strato_ink2.png"):
        assert (tmp_path / f).exists(), f
    dati = json.loads((tmp_path / "analisi.json").read_text(encoding="utf-8"))
    assert dati["metadati"]["immagini"][0]["sha256"]
    assert dati["metadati"]["parametri"]["inchiostri"]["fusione_gradi"] == 4.0
    doc = xml.dom.minidom.parse(str(tmp_path / "proposte_tei.xml"))
    assert doc.getElementsByTagName("handNote") and doc.getElementsByTagName("zone")
    html = (tmp_path / "rapporto.html").read_text(encoding="utf-8")
    assert "/*__DATI__*/" not in html and "data:image/jpeg;base64" in html
    righe = list(csv.DictReader(open(tmp_path / "segmenti.csv", encoding="utf-8-sig")))
    assert "DECISIONE_MANO" in righe[0]


def test_valutazione(risultato, lotto, tmp_path):
    _, verita = lotto
    rapporto.csv_(risultato, str(tmp_path / "segmenti.csv"))
    with open(tmp_path / "verita.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["immagine", "riga", "mano", "inchiostro"])
        for img, schema in verita.items():
            for i, (m, _) in enumerate(schema):
                w.writerow([img, i + 1, m, "ferrogallico"])
        w.writerow(["c2.png", "2+", "", "rosso"])
    ris = valuta.valuta(str(tmp_path / "segmenti.csv"), str(tmp_path / "verita.csv"))
    assert ris["mano"]["accuratezza_corrispondenza_ottimale"] >= 0.9
    assert ris["inchiostro"]["accuratezza_corrispondenza_ottimale"] == 1.0
    assert "| vera" in valuta.markdown(ris)


def test_parametri_toml(tmp_path):
    p = tmp_path / "m.toml"
    p.write_text('[inchiostri]\nnumero = 3\n[mani]\ndescrittori = ["hinge"]\n', encoding="utf-8")
    par = parametri.carica(str(p))
    assert par.inchiostri.numero == 3 and par.mani.descrittori == ["hinge"]
    p.write_text("[inchiostri]\nnon_esiste = 1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parametri.carica(str(p))


def test_parametri_esempio_valido(capsys, tmp_path):
    cli.main(["parametri"])
    p = tmp_path / "e.toml"
    p.write_text(capsys.readouterr().out, encoding="utf-8")
    assert parametri.carica(str(p)).inchiostri.fusione_gradi == 4.0


def test_cli_analizza(lotto, tmp_path, capsys):
    d, _ = lotto
    cli.main(["analizza", str(d), "-o", str(tmp_path / "out"), "-q", "--senza-immagini"])
    out = capsys.readouterr().out
    assert "Inchiostri:" in out and "cambio di mano" in out
    assert (tmp_path / "out" / "rapporto.html").exists()
