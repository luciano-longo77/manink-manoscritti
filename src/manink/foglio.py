"""Rilevamento del foglio nelle fotografie: esclude il cartone, il tavolo e le carte vicine.

Molte riproduzioni (soprattutto fotografie d'archivio) mostrano il foglio su una cartella o
un piano, con altri fogli ai bordi. Senza questo passo il fondo scuro viene binarizzato come
"inchiostro", domina le firme di colore e falsa il conteggio delle righe.

Metodo: luminosità e saturazione su un'immagine ridotta; la carta è la regione chiara e poco
satura più grande che NON tocca il bordo dell'immagine (il foglio è appoggiato su qualcosa).
Se nessuna regione soddisfa i criteri, l'immagine è una scansione a piena pagina e si usa tutta.
"""
from __future__ import annotations

import cv2
import numpy as np


def rileva(rgb: np.ndarray, area_min: float = 0.12, margine: float = 0.006) -> tuple[np.ndarray, tuple[int, int, int, int] | None]:
    """Restituisce (maschera del foglio, box x0,y0,x1,y1) oppure (tutta l'immagine, None)."""
    h, w = rgb.shape[:2]
    s = 600 / max(h, w)
    piccola = cv2.resize(rgb.astype(np.float32), (max(1, round(w * s)), max(1, round(h * s))),
                         interpolation=cv2.INTER_AREA)
    piccola = cv2.GaussianBlur(piccola, (0, 0), 2)
    lab = cv2.cvtColor(piccola, cv2.COLOR_RGB2LAB)
    L = lab[..., 0]
    C = np.hypot(lab[..., 1], lab[..., 2])
    tutto = np.ones((h, w), bool)
    # soglia di luminosità fra fondo e carta (Otsu sull'intera immagine ridotta)
    L8 = np.clip(L * 2.55, 0, 255).astype(np.uint8)
    t, _ = cv2.threshold(L8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    chiaro = (L8 > t) & (C < 30)
    # chiusura: le righe di testo non devono spezzare il foglio
    k = max(5, round(min(piccola.shape[:2]) / 40)) | 1
    chiaro = cv2.morphologyEx(chiaro.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    chiaro = cv2.morphologyEx(chiaro, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, cc, st, _ = cv2.connectedComponentsWithStats(chiaro, connectivity=4)
    hp, wp = chiaro.shape
    migliore, area_m = -1, 0
    for i in range(1, n):
        x, y, bw, bh, a = st[i]
        tocca = x <= 1 or y <= 1 or x + bw >= wp - 1 or y + bh >= hp - 1
        if tocca or a < area_min * hp * wp:
            continue
        if a > area_m:
            migliore, area_m = i, a
    if migliore < 0:
        return tutto, None
    reg = (cc == migliore).astype(np.uint8)
    cont, _ = cv2.findContours(reg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    scafo = cv2.convexHull(max(cont, key=cv2.contourArea))
    # il foglio deve riempire bene il suo inviluppo convesso: altrimenti non è un foglio
    if area_m < 0.8 * cv2.contourArea(scafo):
        return tutto, None
    m = np.zeros((hp, wp), np.uint8)
    cv2.fillPoly(m, [scafo], 1)
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST)
    e = max(3, round(margine * max(h, w)))
    m = cv2.erode(m, np.ones((2 * e + 1, 2 * e + 1), np.uint8))
    ys, xs = np.where(m > 0)
    if ys.size == 0:
        return tutto, None
    return m > 0, (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
