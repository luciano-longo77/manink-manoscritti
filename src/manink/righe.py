"""Righe e regioni di scrittura: segmentazione automatica, oppure PAGE XML / ALTO
(Kraken, eScriptorium, Transkribus, OCR-D) o regioni JSON tracciate dall'editore.

Sulle pagine reali la segmentazione automatica per proiezione è il punto debole: per
lavoro serio conviene segmentare le righe con Kraken/eScriptorium e passare qui il PAGE XML.
"""
from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Riga:
    indice: int
    x0: int
    y0: int
    x1: int
    y1: int
    etichetta: str = ""               # "4"; "3+" = interlineo fra r. 3 e r. 4; o etichetta della fonte
    interlineare: bool = False
    poligono: np.ndarray | None = None   # N x 2 (x, y) in coordinate dell'immagine elaborata
    regione: str = ""                 # id/tipo della regione d'origine (PAGE/ALTO), es. "marginalia"
    id_fonte: str = ""                # id della TextLine nella fonte, per ricollegare i risultati

    @property
    def box(self):
        return (self.x0, self.y0, self.x1, self.y1)

    def maschera(self, forma: tuple[int, int]) -> np.ndarray:
        """Maschera booleana della riga ritagliata sul suo box."""
        h, w = self.y1 - self.y0, self.x1 - self.x0
        if self.poligono is None:
            return np.ones((h, w), bool)
        m = np.zeros((h, w), np.uint8)
        pts = np.round(self.poligono - [self.x0, self.y0]).astype(np.int32)
        cv2.fillPoly(m, [pts], 1)
        return m.astype(bool)


# ---------------------------------------------------------------- automatico
def _solo_testo(m: np.ndarray, alt_max: float | None = None) -> tuple[np.ndarray, float]:
    """Toglie i tratti più alti di `alt_max` (default tre corpi di scrittura): cornici, croci
    di cancellazione, graffe, segni di rinvio attraversano più righe e riempirebbero le
    valli fra l'una e l'altra. Restituisce anche l'altezza tipica dei tratti (corpo)."""
    n, cc, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    if n <= 2:
        return m, 10.0
    alt, area = st[1:, cv2.CC_STAT_HEIGHT], st[1:, cv2.CC_STAT_AREA]
    grandi = area >= np.percentile(area, 50)
    corpo = max(float(np.median(alt[grandi])) if grandi.any() else float(np.median(alt)), 3.0)
    tieni = np.zeros(n, bool)
    tieni[1:] = alt <= (alt_max if alt_max else 3 * corpo)
    return tieni[cc], corpo


def segni_multiriga(m: np.ndarray, righe: list[Riga]) -> np.ndarray:
    """Tratti che attraversano più righe: più alti di 1.6 passi di riga (e di tre corpi)."""
    c = sorted((r.y0 + r.y1) / 2 for r in righe if not r.interlineare)
    _, corpo = _solo_testo(m)
    soglia = 3 * corpo
    if len(c) >= 3:
        soglia = max(soglia, 1.6 * float(np.median(np.diff(c))))
    testo, _ = _solo_testo(m, soglia)
    return m & ~testo


def _passo(prof: np.ndarray, corpo: float) -> float:
    """Passo di riga dall'autocorrelazione del profilo (fra 1.3 e 8 corpi di scrittura)."""
    x = prof - prof.mean()
    ac = np.correlate(x, x, "full")[len(x) - 1:]
    lo, hi = int(1.3 * corpo), min(len(ac) - 1, int(8 * corpo))
    if hi <= lo + 1:
        return 2.0 * corpo
    return float(lo + np.argmax(ac[lo:hi]))


def da_proiezione(maschera: np.ndarray, soglia_interlinea: float = 0.7) -> list[Riga]:
    """Righe dal profilo di proiezione orizzontale.

    1. inclinazione globale della pagina (massima varianza del profilo);
    2. profilo calcolato senza i tratti che attraversano più righe (cornici, croci);
    3. passo di riga per autocorrelazione; picchi del profilo distanti almeno 0.35 passi
       (le aggiunte interlineari restano picchi propri, poi `numera` le marca con '+');
    4. confini di riga nei minimi fra picchi consecutivi.
    """
    from scipy.signal import find_peaks
    h, w = maschera.shape
    if not maschera.any():
        return []
    ang = _inclinazione_pagina(maschera)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    ruotata = cv2.warpAffine(maschera.astype(np.uint8), M, (w, h), flags=cv2.INTER_NEAREST) > 0
    testo, corpo = _solo_testo(ruotata)
    prof = testo.sum(1).astype(np.float32)
    liscio = cv2.GaussianBlur(prof.reshape(-1, 1), (1, 0), sigmaX=1, sigmaY=max(1.0, corpo / 4)).ravel()
    if liscio.max() <= 0:
        return []
    passo = _passo(liscio, corpo)
    alto = float(np.percentile(liscio[liscio > 0], 90))
    picchi, _ = find_peaks(liscio, distance=max(2, int(0.35 * passo)), height=0.04 * alto,
                           prominence=0.04 * alto)
    Minv = cv2.invertAffineTransform(M)
    confini = []
    for i, pk in enumerate(picchi):
        if i == 0:
            y0 = pk
            while y0 > 0 and liscio[y0 - 1] > 0.05 * liscio[pk] and pk - y0 < passo:
                y0 -= 1
        else:
            y0 = confini[-1][1]
        if i + 1 < len(picchi):
            y1 = int(pk + np.argmin(liscio[pk:picchi[i + 1] + 1]))
        else:
            y1 = pk
            while y1 < h - 1 and liscio[y1 + 1] > 0.05 * liscio[pk] and y1 - pk < passo:
                y1 += 1
            y1 += 1
        confini.append((int(y0), int(y1)))
    righe = []
    for y0, y1 in confini:
        if y1 - y0 < 3:
            continue
        cols = np.where(testo[y0:y1].any(axis=0))[0]
        if cols.size == 0 or cols[-1] - cols[0] < 2 * corpo:
            continue
        rett = np.array([[cols[0], y0], [cols[-1] + 1, y0], [cols[-1] + 1, y1], [cols[0], y1]], float)
        poli = np.c_[rett, np.ones(4)] @ Minv.T
        righe.append(_da_poligono(len(righe), poli, (h, w)))
    return numera(righe, soglia_interlinea)


def _inclinazione_pagina(m: np.ndarray, ampiezza: float = 5.0) -> float:
    piccola = cv2.resize(m.astype(np.uint8) * 255, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    h, w = piccola.shape
    migliore, val = 0.0, -1.0
    for a in np.arange(-ampiezza, ampiezza + 0.01, 0.25):
        R = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0)
        p = cv2.warpAffine(piccola, R, (w, h)).sum(1).astype(np.float64)
        v = float(p.var())
        if v > val:
            migliore, val = float(a), v
    return migliore


def numera(righe: list[Riga], soglia: float = 0.7) -> list[Riga]:
    """Numera le righe del testo; una banda stretta fra due righe a passo regolare è
    interlineare e prende il numero della precedente con '+' (non altera la numerazione)."""
    righe.sort(key=lambda r: (r.y0 + r.y1) / 2)
    if len(righe) >= 3:
        c = np.array([(r.y0 + r.y1) / 2 for r in righe])
        passo = np.median(np.diff(c))
        for i in range(1, len(righe) - 1):
            if c[i] - c[i - 1] < soglia * passo and c[i + 1] - c[i] < soglia * passo \
                    and c[i + 1] - c[i - 1] < 2 * soglia * passo:
                righe[i].interlineare = True
    n = 0
    for i, r in enumerate(righe):
        r.indice = i
        if r.interlineare:
            r.etichetta = f"{n}+"
        else:
            n += 1
            r.etichetta = str(n)
    return righe


def _da_poligono(i: int, poli: np.ndarray, forma: tuple[int, int], **kw) -> Riga:
    h, w = forma
    poli = np.asarray(poli, float).reshape(-1, 2)
    x0, y0 = np.floor(poli.min(0)).astype(int)
    x1, y1 = np.ceil(poli.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    return Riga(i, int(x0), int(y0), int(x1), int(y1), poligono=poli, **kw)


# ---------------------------------------------------------------- PAGE / ALTO
def _locale(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _punti_page(s: str) -> np.ndarray:
    return np.array([[float(v) for v in p.split(",")] for p in s.split()], float)


def da_page(percorso: str, scala: float, forma: tuple[int, int]) -> list[Riga]:
    """TextLine/Coords di un file PAGE XML (2013 o 2019; namespace indifferente).
    L'ordine è quello del documento (ReadingOrder implicito), numerazione per regione."""
    radice = ET.parse(percorso).getroot()
    righe = []
    for reg in radice.iter():
        if _locale(reg.tag) != "TextRegion":
            continue
        tipo = reg.get("type", "") or reg.get("custom", "")
        n = 0
        for tl in reg:
            if _locale(tl.tag) != "TextLine":
                continue
            coords = next((c for c in tl if _locale(c.tag) == "Coords"), None)
            if coords is None:
                continue
            if coords.get("points"):
                pts = _punti_page(coords.get("points"))
            else:   # PAGE 2010: <Point x= y=/>
                pts = np.array([[float(p.get("x")), float(p.get("y"))] for p in coords
                                if _locale(p.tag) == "Point"], float)
            if len(pts) < 3:
                continue
            n += 1
            et = str(n) if tipo in ("", "paragraph") else f"{tipo} {n}"
            righe.append(_da_poligono(len(righe), pts * scala, forma, etichetta=et,
                                      regione=f"{reg.get('id', '')}:{tipo}".strip(":"),
                                      id_fonte=tl.get("id", "")))
    return righe


def da_alto(percorso: str, scala: float, forma: tuple[int, int]) -> list[Riga]:
    """TextLine di un file ALTO (v2–v4): Shape/Polygon se presente, altrimenti il rettangolo."""
    radice = ET.parse(percorso).getroot()
    righe = []
    for blocco in radice.iter():
        if _locale(blocco.tag) != "TextBlock":
            continue
        n = 0
        for tl in blocco.iter():
            if _locale(tl.tag) != "TextLine":
                continue
            poly = next((p for p in tl.iter() if _locale(p.tag) == "Polygon"), None)
            if poly is not None and poly.get("POINTS"):
                v = [float(x) for x in poly.get("POINTS").replace(",", " ").split()]
                pts = np.array(v, float).reshape(-1, 2)
            else:
                x, y = float(tl.get("HPOS", 0)), float(tl.get("VPOS", 0))
                w, h = float(tl.get("WIDTH", 0)), float(tl.get("HEIGHT", 0))
                pts = np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])
            n += 1
            righe.append(_da_poligono(len(righe), pts * scala, forma, etichetta=str(n),
                                      regione=blocco.get("ID", ""), id_fonte=tl.get("ID", "")))
    return righe


def da_regioni(voci: list[dict], scala: float, forma: tuple[int, int]) -> list[Riga]:
    """Regioni dell'editore in coordinate originali:
    {"x0","y0","x1","y1"} oppure {"punti": [[x,y],...]}, con "etichetta" e "interlineare" facoltativi."""
    righe = []
    for i, v in enumerate(voci):
        if "punti" in v:
            pts = np.array(v["punti"], float)
        else:
            pts = np.array([[v["x0"], v["y0"]], [v["x1"], v["y0"]], [v["x1"], v["y1"]], [v["x0"], v["y1"]]], float)
        righe.append(_da_poligono(i, pts * scala, forma, etichetta=str(v.get("etichetta", i + 1)),
                                  interlineare=bool(v.get("interlineare", False)),
                                  regione=str(v.get("regione", ""))))
    return righe


def trova_fonte(percorso_immagine: str, cartella_layout: str | None) -> tuple[str, str] | None:
    """Cerca <nome>.xml accanto all'immagine, in <cartella>/page/ o nella cartella data;
    distingue PAGE da ALTO leggendo l'elemento radice."""
    base = os.path.splitext(os.path.basename(percorso_immagine))[0]
    dirs = [d for d in (cartella_layout, os.path.dirname(percorso_immagine),
                        os.path.join(os.path.dirname(percorso_immagine), "page")) if d]
    for d in dirs:
        p = os.path.join(d, base + ".xml")
        if os.path.exists(p):
            for _, el in ET.iterparse(p, events=("start",)):
                return ("alto" if _locale(el.tag).lower() == "alto" else "page"), p
    return None


def carica_regioni_json(percorso: str) -> dict:
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)
