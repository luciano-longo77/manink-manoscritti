"""Maschera dell'inchiostro (binarizzazione adattiva) e nucleo dei tratti."""
from __future__ import annotations

import cv2
import numpy as np
from skimage.filters import threshold_otsu, threshold_sauvola


def _grigio(norm_rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(norm_rgb.astype(np.float32), cv2.COLOR_RGB2GRAY)


def _doxa(grigio_u8: np.ndarray, metodo: str, finestra: int, k: float) -> np.ndarray:
    try:
        import doxapy
    except ImportError as e:  # pragma: no cover - dipende dall'installazione
        raise RuntimeError(f"Il metodo '{metodo}' richiede doxapy: pip install 'manink[binarizzazione]'") from e
    algo = {"wolf": doxapy.Binarization.Algorithms.WOLF, "nick": doxapy.Binarization.Algorithms.NICK,
            "su": doxapy.Binarization.Algorithms.SU}[metodo]
    out = np.empty(grigio_u8.shape, np.uint8)
    b = doxapy.Binarization(algo)
    b.initialize(np.ascontiguousarray(grigio_u8))
    par = {"window": finestra}
    if metodo in ("wolf", "nick"):
        par["k"] = k if metodo == "wolf" else -abs(k)
    b.to_binary(out, par)
    return out == 0     # doxa: 0 = inchiostro


def maschera(norm_rgb: np.ndarray, metodo: str = "sauvola", finestra: int = 0, k: float = 0.2) -> np.ndarray:
    g = _grigio(norm_rgb)
    h, w = g.shape
    if not finestra:
        finestra = max(25, (min(h, w) // 30) | 1)
    if metodo == "sauvola":
        m = g < threshold_sauvola(g, window_size=finestra, k=k)
    elif metodo == "otsu":
        m = g < threshold_otsu(g)
    elif metodo in ("wolf", "nick", "su"):
        m = _doxa((g * 255).astype(np.uint8), metodo, finestra, k)
    else:
        raise ValueError(f"Metodo di binarizzazione sconosciuto: {metodo}")
    m &= g < 0.85                                   # mai la carta chiara, qualunque cosa dica la soglia
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    tieni = np.zeros(n, bool)
    tieni[1:] = st[1:, cv2.CC_STAT_AREA] >= max(4, int(h * w * 2e-6))
    return tieni[lab]


def nucleo(m: np.ndarray) -> np.ndarray:
    """Pixel interni al tratto, lontani dal bordo: colore non mescolato alla carta."""
    d = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 3)
    n = d >= 1.5
    if n.sum() < 0.15 * max(1, m.sum()):
        n = d >= 1.0
    return n
