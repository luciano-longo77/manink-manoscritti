"""Uscite per l'editore: JSON, CSV, proposte TEI, immagini, rapporto HTML autonomo."""
from __future__ import annotations

import base64
import csv
import html
import json
import os
from collections import Counter, defaultdict
from xml.sax.saxutils import escape, quoteattr

import cv2
import numpy as np

from .analisi import Risultato, serializza

# palette Okabe-Ito: distinguibile anche con le discromatopsie più comuni
PALETTE = [(0, 114, 178), (213, 94, 0), (0, 158, 115), (204, 121, 167),
           (230, 159, 0), (86, 180, 233), (240, 228, 66), (90, 90, 90)]


def colore(i: int) -> tuple[int, int, int]:
    return PALETTE[i % len(PALETTE)]


def _hex(c) -> str:
    return "#{:02x}{:02x}{:02x}".format(*c)


def _scrivi_img(percorso: str, rgb_u8: np.ndarray):
    ok, buf = cv2.imencode(os.path.splitext(percorso)[1], cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2BGR))
    if ok:
        buf.tofile(percorso)


def _id_xml(s: str) -> str:
    out = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in s)
    return out if out[:1].isalpha() else "z" + out


# ------------------------------------------------------------------ dati
def json_(r: Risultato, percorso: str):
    with open(percorso, "w", encoding="utf-8") as f:
        json.dump(serializza(r), f, ensure_ascii=False, indent=2, default=lambda o: o.tolist())


CAMPI = ["immagine", "regione", "riga", "parte", "x0", "y0", "x1", "y1", "pixel", "inchiostro",
         "nome_inchiostro", "composizione", "mano", "confidenza_mano", "cambio_mano", "id_fonte",
         "note", "DECISIONE_MANO", "DECISIONE_INCHIOSTRO", "NOTA_EDITORE"]


def csv_(r: Risultato, percorso: str):
    nomi = {d.id: d.nome for d in r.inchiostri}
    with open(percorso, "w", newline="", encoding="utf-8-sig") as f:     # BOM: si apre bene in Excel
        w = csv.writer(f)
        w.writerow(CAMPI)
        for s in r.segmenti:
            w.writerow([s.immagine, s.regione, s.riga, s.parte, *s.box, s.pixel, s.inchiostro,
                        nomi[s.inchiostro], "; ".join(f"{k}={v}" for k, v in s.composizione.items()),
                        s.mano or "", s.confidenza_mano, int(s.cambio_mano), s.id_fonte,
                        " | ".join(s.note), "", "", ""])


def csv_confronto(r: Risultato, cartella: str):
    """Tre tabelle di confronto fra carte: profili, inchiostri per carta, rapporti fra mani."""
    c = r.confronto
    if not c:
        return
    with open(os.path.join(cartella, "confronto_carte.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["carta", "righe", "segmenti", "inchiostri", "mani", "mano_prevalente", "cambi_mano", "da_verificare"])
        for x in c["carte"]:
            w.writerow([x["carta"], x["righe"], x["segmenti"],
                        "; ".join(f"{k}={v:.1%}" for k, v in x["inchiostri"].items()),
                        "; ".join(f"{k}={v:.1%}" for k, v in x["mani"].items()),
                        x["mano_prevalente"] or "", x["cambi_mano"], x["da_verificare"]])
    with open(os.path.join(cartella, "confronto_inchiostri.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["carta", "inchiostro", "pixel", "L", "a", "b", "delta_e_dal_lotto", "scarto_firma_gradi"])
        for x in c["inchiostri_per_carta"]:
            w.writerow([x["carta"], x["inchiostro"], x["pixel"], *x["lab"], x["delta_e_dal_lotto"], x["scarto_firma_gradi"]])
    m = c["mani"]
    with open(os.path.join(cartella, "confronto_mani.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["unita (carta · mano)", "segmenti", *m["unita"]])
        for u, n, riga in zip(m["unita"], m["segmenti_per_unita"], m["rapporto_distanze"]):
            w.writerow([u, n, *riga])


def tei(r: Risultato, percorso: str):
    """Frammento TEI P5 da rivedere: handDesc, inchiostri, facsimile con una zone per
    segmento, e la lista dei luoghi candidati (handShift, add, subst) che rimanda alle zone."""
    nomi = {d.id: d for d in r.inchiostri}
    per_mano = defaultdict(Counter)
    for s in r.segmenti:
        if s.mano:
            per_mano[s.mano][s.inchiostro] += s.pixel
    L = ['<?xml version="1.0" encoding="UTF-8"?>',
         f'<!-- PROPOSTE AUTOMATICHE ({r.metadati()["software"]}, {r.creato}): nulla qui è una decisione editoriale. -->',
         '<TEI xmlns="http://www.tei-c.org/ns/1.0">',
         ' <teiHeader>', '  <fileDesc>', '   <titleStmt><title>Proposte manink: mani e inchiostri</title></titleStmt>',
         '   <publicationStmt><p>Uso interno, da validare.</p></publicationStmt>', '   <sourceDesc>',
         '    <msDesc>', '     <msIdentifier><idno>da compilare</idno></msIdentifier>', '     <physDesc>',
         f'      <handDesc hands="{len(per_mano)}">']
    for mano, cnt in sorted(per_mano.items()):
        tot = sum(cnt.values())
        dom = cnt.most_common(1)[0][0]
        usi = ", ".join(f"{nomi[k].nome} ({k}) {v / tot:.0%}" for k, v in cnt.most_common())
        L.append(f'       <handNote xml:id={quoteattr(_id_xml(mano))} medium={quoteattr(nomi[dom].nome)}>'
                 f'<p>Mano proposta {escape(mano)}; inchiostri: {escape(usi)}.</p></handNote>')
    L += ['      </handDesc>', '      <additions>', '       <p>Inchiostri distinti sulla riproduzione:</p>',
          '       <list>']
    for d in r.inchiostri:
        L.append(f'        <item xml:id="{d.id}">{escape(d.nome)}: L*a*b* {d.lab}, {d.rgb_hex}, '
                 f'{d.quota:.1%} dei tratti</item>')
    L += ['       </list>', '      </additions>', '     </physDesc>', '    </msDesc>', '   </sourceDesc>',
          '  </fileDesc>', ' </teiHeader>', ' <facsimile>']
    zone = {}
    for p in r.pagine:
        w, h = p.img.dimensioni_originali
        sid = _id_xml(os.path.splitext(p.nome)[0])
        L.append(f'  <surface xml:id="{sid}" ulx="0" uly="0" lrx="{w}" lry="{h}">')
        L.append(f'   <graphic url={quoteattr(p.nome)} width="{w}px" height="{h}px"/>')
        for s in (x for x in r.segmenti if x.immagine == p.nome):
            zid = _id_xml(f"{sid}_r{s.riga.replace('+', 'i').replace(' ', '_')}_{s.parte}")
            zone[id(s)] = zid
            x0, y0, x1, y1 = s.box
            L.append(f'   <zone xml:id="{zid}" ulx="{x0}" uly="{y0}" lrx="{x1}" lry="{y1}"/>')
        L.append('  </surface>')
    L += [' </facsimile>', ' <text>', '  <body>', '   <div type="proposte">',
          '    <list type="candidati">']
    for s in r.segmenti:
        z = zone.get(id(s), "")
        if s.segno:
            L.append(f'     <item facs="#{z}">{escape(s.immagine)}, {escape(s.riga)}: segno su più righe in '
                     f'{s.inchiostro} ({escape(nomi[s.inchiostro].nome)}): <code>&lt;del rend="cross"&gt;</code> '
                     f'su un passo, <code>&lt;metamark&gt;</code> (rinvio, graffa) o cornice?</item>')
        elif s.cambio_mano:
            L.append(f'     <item facs="#{z}">{escape(s.immagine)}, r. {escape(s.riga)}: '
                     f'<code>&lt;handShift new="#{escape(s.mano)}" medium="{escape(nomi[s.inchiostro].nome)}"/&gt;</code>'
                     f' (confidenza {s.confidenza_mano:.2f})</item>')
        elif s.parte or s.interlineare:
            L.append(f'     <item facs="#{z}">{escape(s.immagine)}, r. {escape(s.riga)}: tratti in {s.inchiostro} '
                     f'({escape(nomi[s.inchiostro].nome)}), mano {escape(s.mano or "?")}: '
                     f'<code>&lt;add&gt;</code>, <code>&lt;subst&gt;</code> o <code>&lt;handShift&gt;</code>?</item>')
    L += ['    </list>', '   </div>', '  </body>', ' </text>', '</TEI>']
    with open(percorso, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


# ------------------------------------------------------------------ immagini
def _legenda(img, voci):
    s = max(1, img.shape[1] // 1500)
    for i, (testo, col) in enumerate(voci):
        y = 10 + i * 28 * s
        cv2.rectangle(img, (10, y), (10 + 20 * s, y + 20 * s), col, -1)
        cv2.putText(img, testo, (38 * s, y + 16 * s), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * s, (255, 255, 255), 4 * s, cv2.LINE_AA)
        cv2.putText(img, testo, (38 * s, y + 16 * s), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * s, (0, 0, 0), 1 * s, cv2.LINE_AA)


def _mani_ids(r: Risultato) -> list[str]:
    return sorted({s.mano for s in r.segmenti if s.mano})


def immagini(r: Risultato, cartella: str):
    mani = _mani_ids(r)
    for p in r.pagine:
        base = os.path.splitext(p.nome)[0]
        s = p.img.scala
        chiaro = (np.clip(p.norm[..., :3], 0, 1) * 255).astype(np.uint8)
        ov = (255 - (255 - chiaro.astype(np.float32)) * 0.25).astype(np.uint8)
        for i in range(len(r.inchiostri)):
            ov[p.etichette == i] = colore(i)
        _legenda(ov, [(f"{d.id} {d.nome} ({d.quota:.0%})", colore(i)) for i, d in enumerate(r.inchiostri)])
        _scrivi_img(os.path.join(cartella, f"{base}_inchiostri.png"), ov)
        for i, d in enumerate(r.inchiostri):
            sel = p.etichette == i
            if sel.any():
                strato = np.full_like(chiaro, 255)
                strato[sel] = chiaro[sel]
                _scrivi_img(os.path.join(cartella, f"{base}_strato_{d.id}.png"), strato)
        om = chiaro.copy()
        for seg in (x for x in r.segmenti if x.immagine == p.nome and x.mano):
            col = colore(mani.index(seg.mano))
            x0, y0, x1, y1 = (round(v * s) for v in seg.box)
            cv2.rectangle(om, (x0 - 2, y0 - 2), (x1 + 2, y1 + 2), col, 3 if seg.parte == 0 else 2)
            et = f"r{seg.riga}{'.' + str(seg.parte) if seg.parte else ''} {seg.mano} {seg.confidenza_mano:.2f}"
            cv2.putText(om, et, (max(0, x0), max(12, y0 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1, cv2.LINE_AA)
        _legenda(om, [(m, colore(j)) for j, m in enumerate(mani)])
        _scrivi_img(os.path.join(cartella, f"{base}_mani.png"), om)


# ------------------------------------------------------------------ rapporto HTML
def _b64(img: np.ndarray, est: str, **kw) -> str:
    if img.ndim == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGRA)
    elif img.ndim == 3:
        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    par = [cv2.IMWRITE_JPEG_QUALITY, 85] if est == ".jpg" else [cv2.IMWRITE_PNG_COMPRESSION, 9]
    ok, buf = cv2.imencode(est, img, par)
    mime = "image/jpeg" if est == ".jpg" else "image/png"
    return f"data:{mime};base64," + base64.b64encode(buf.tobytes()).decode()


def html_(r: Risultato, percorso: str, lato: int = 1600):
    """Un solo file HTML, senza dipendenze esterne: si apre offline in qualsiasi browser."""
    mani = _mani_ids(r)
    dati = serializza(r)
    pagine = []
    for p in r.pagine:
        h, w = p.maschera.shape
        f = min(1.0, lato / max(h, w))
        dim = (max(1, round(w * f)), max(1, round(h * f)))
        rgb = (np.clip(p.img.rgb, 0, 1) * 255).astype(np.uint8)
        strati = []
        for i, d in enumerate(r.inchiostri):
            sel = cv2.resize((p.etichette == i).astype(np.uint8), dim, interpolation=cv2.INTER_NEAREST) > 0
            if not sel.any():
                continue
            rgba = np.zeros((dim[1], dim[0], 4), np.uint8)
            rgba[sel] = (*colore(i), 255)
            strati.append({"id": d.id, "src": _b64(rgba, ".png")})
        pagine.append({"nome": p.nome, "w": p.img.dimensioni_originali[0], "h": p.img.dimensioni_originali[1],
                       "img": _b64(cv2.resize(rgb, dim, interpolation=cv2.INTER_AREA), ".jpg"), "strati": strati})
    colori_ink = {d.id: _hex(colore(i)) for i, d in enumerate(r.inchiostri)}
    colori_mani = {m: _hex(colore(j)) for j, m in enumerate(mani)}
    modello = open(os.path.join(os.path.dirname(__file__), "modelli", "rapporto.html"), encoding="utf-8").read()
    carico = json.dumps({"dati": dati, "pagine": pagine, "coloriInk": colori_ink, "coloriMani": colori_mani},
                        ensure_ascii=False, default=lambda o: o.tolist()).replace("</", "<\\/")
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(modello.replace("/*__DATI__*/null", carico)
                .replace("__TITOLO__", html.escape(f"manink · {len(r.pagine)} immagini")))


def tutto(r: Risultato, cartella: str, con_immagini: bool = True, con_html: bool = True):
    os.makedirs(cartella, exist_ok=True)
    json_(r, os.path.join(cartella, "analisi.json"))
    csv_(r, os.path.join(cartella, "segmenti.csv"))
    tei(r, os.path.join(cartella, "proposte_tei.xml"))
    csv_confronto(r, cartella)
    if con_immagini:
        immagini(r, cartella)
    if con_html:
        html_(r, os.path.join(cartella, "rapporto.html"))
