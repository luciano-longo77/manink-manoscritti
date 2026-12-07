"""Descrittori di scrittura indipendenti dal testo, per segmento (riga o regione).

- hinge (Bulacu & Schomaker 2007): istogramma congiunto delle direzioni dei due rami
  del contorno in ogni punto -> curvatura e modulo del tratto. Robusto su poco testo.
- direzioni del contorno (12 classi).
- scalari: inclinazione, corpo/riga, posizione del corpo, spessore relativo del tratto
  e sua variabilità (contrasto pieni/filetti), densità, ampiezza delle componenti
  connesse (grado di legatura).
- VLAD su RootSIFT: vedi vlad.py.
"""
from __future__ import annotations

import cv2
import numpy as np
from skimage.morphology import skeletonize

N_DIR = 12
PASSO_HINGE = 5
NOMI_SCALARI = ["inclinazione", "corpo_rel", "corpo_pos", "spessore_rel", "spessore_var",
                "densita", "comp_larg_med", "comp_larg_p90"]


def ritaglia(m: np.ndarray) -> np.ndarray:
    ys, xs = np.where(m)
    if len(ys) == 0:
        return m[:0, :0]
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _contorni(m: np.ndarray, passo: int):
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    return [c[:, 0, :].astype(np.float32) for c in cs if len(c) >= 2 * passo + 2]


def hinge(m: np.ndarray, n: int = N_DIR, passo: int = PASSO_HINGE):
    H = np.zeros((n, n))
    Dh = np.zeros(n)
    for c in _contorni(m, passo):
        av = np.roll(c, -passo, axis=0) - c
        ind = np.roll(c, passo, axis=0) - c
        a1 = np.arctan2(-av[:, 1], av[:, 0]) % (2 * np.pi)
        a2 = np.arctan2(-ind[:, 1], ind[:, 0]) % (2 * np.pi)
        q1 = (a1 / (2 * np.pi) * n).astype(int) % n
        q2 = (a2 / (2 * np.pi) * n).astype(int) % n
        np.add.at(H, (np.minimum(q1, q2), np.maximum(q1, q2)), 1)
        np.add.at(Dh, (a1 / np.pi * n / 2).astype(int) % n, 1)
    h = H[np.triu_indices(n, 1)]
    return h / max(h.sum(), 1), Dh / max(Dh.sum(), 1)


def inclinazione(m: np.ndarray) -> float:
    """Slant: angolo di taglio che rende più nitido il profilo verticale (gradi, + = a destra)."""
    h, w = m.shape
    img = m.astype(np.float32)
    migliore, val = 0.0, -1.0
    for ang in range(-45, 46, 3):
        t = np.tan(np.radians(ang))
        M = np.float32([[1, t, -t * h / 2], [0, 1, 0]])
        p = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_NEAREST).sum(0)
        v = float((p ** 2).sum())
        if v > val:
            migliore, val = float(ang), v
    return migliore


def corpo(m: np.ndarray) -> tuple[float, float]:
    p = m.sum(1).astype(np.float32)
    if p.max() == 0:
        return 0.0, 0.5
    righe = np.where(p >= 0.5 * p.max())[0]
    est = np.where(p > 0)[0]
    alt = max(1, est[-1] - est[0] + 1)
    return (righe[-1] - righe[0] + 1) / alt, ((righe[0] + righe[-1]) / 2 - est[0]) / alt


def spessore(m: np.ndarray, alt_corpo: float) -> tuple[float, float]:
    sk = skeletonize(m)
    if sk.sum() == 0:
        return 0.0, 0.0
    d = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 3)[sk] * 2
    return float(d.mean() / max(alt_corpo, 1.0)), float(d.std() / max(d.mean(), 1e-6))


def componenti(m: np.ndarray, alt_corpo: float) -> tuple[float, float]:
    n, _, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    if n <= 1:
        return 0.0, 0.0
    larg = st[1:, cv2.CC_STAT_WIDTH][st[1:, cv2.CC_STAT_AREA] > 3].astype(np.float32)
    if larg.size == 0:
        return 0.0, 0.0
    b = max(alt_corpo, 1.0)
    return float(np.median(larg) / b), float(np.percentile(larg, 90) / b)


def calcola(m: np.ndarray) -> dict | None:
    """Descrittori 'locali' di un segmento binario (True = inchiostro); None se troppo piccolo."""
    m = ritaglia(m.astype(bool))
    if m.sum() < 50 or min(m.shape) < 3:
        return None
    h_, d_ = hinge(m)
    cr, cp = corpo(m)
    ac = cr * m.shape[0]
    sp, spv = spessore(m, ac)
    cm, c90 = componenti(m, ac)
    return {"hinge": h_, "direzioni": d_, "alt_corpo": ac,
            "scalari": np.array([inclinazione(m) / 45, cr, cp, sp, spv, float(m.mean()), cm, c90])}
