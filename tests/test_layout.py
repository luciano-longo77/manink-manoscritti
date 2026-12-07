import json

import sintetico as S
from manink import analisi

PAGE = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15">
 <Page imageFilename="c1.png" imageWidth="1100" imageHeight="1400">
  <TextRegion id="r1" type="paragraph"><Coords points="0,0 1100,0 1100,1400 0,1400"/>
{righe}
  </TextRegion>
 </Page>
</PcGts>"""

ALTO = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page WIDTH="1100" HEIGHT="1400">
<PrintSpace><TextBlock ID="b1">{righe}</TextBlock></PrintSpace></Page></Layout></alto>"""


def test_page_xml(lotto, tmp_path):
    d, _ = lotto
    xs = "\n".join(f'   <TextLine id="l{i + 1}"><Coords points="{x0},{y0} {x1},{y0} {x1},{y1} {x0},{y1}"/></TextLine>'
                   for i, (x0, y0, x1, y1) in enumerate(S.box_righe(12)))
    (tmp_path / "c1.xml").write_text(PAGE.format(righe=xs), encoding="utf-8")
    r = analisi.analizza([str(d / "c1.png")], cartella_layout=str(tmp_path))
    assert r.pagine[0].fonte_righe.startswith("page:")
    princ = [s for s in r.segmenti if s.parte == 0]
    assert [s.riga for s in princ] == [str(i) for i in range(1, 13)]
    assert princ[0].id_fonte == "l1" and princ[0].regione == "r1:paragraph"


def test_alto(lotto, tmp_path):
    d, _ = lotto
    xs = "".join(f'<TextLine ID="t{i}" HPOS="{x0}" VPOS="{y0}" WIDTH="{x1 - x0}" HEIGHT="{y1 - y0}"/>'
                 for i, (x0, y0, x1, y1) in enumerate(S.box_righe(12)))
    (tmp_path / "c1.xml").write_text(ALTO.format(righe=xs), encoding="utf-8")
    r = analisi.analizza([str(d / "c1.png")], cartella_layout=str(tmp_path))
    assert r.pagine[0].fonte_righe.startswith("alto:")
    assert len([s for s in r.segmenti if s.parte == 0]) == 12


def test_regioni_json(lotto, tmp_path):
    d, _ = lotto
    reg = {"c1.png": [{"x0": x0, "y0": y0, "x1": x1, "y1": y1, "etichetta": f"r{i + 1}"}
                      for i, (x0, y0, x1, y1) in enumerate(S.box_righe(3))]}
    p = tmp_path / "reg.json"
    p.write_text(json.dumps(reg))
    from manink import righe
    r = analisi.analizza([str(d / "c1.png")], regioni=righe.carica_regioni_json(str(p)))
    assert [s.riga for s in r.segmenti if s.parte == 0] == ["r1", "r2", "r3"]
