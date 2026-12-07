"""VLAD su RootSIFT calcolati sui contorni della scrittura.

È la pipeline "classica" dell'identificazione degli scriventi (Christlein et al. 2015,
2017): descrittori SIFT nei punti del contorno, trasformazione RootSIFT (Arandjelović &
Zisserman 2012), sbiancamento PCA, codifica VLAD con normalizzazione a potenza e L2.
Non richiede addestramento supervisionato: il vocabolario visivo si impara sul lotto
stesso. Su collezioni piccole, quali sono di norma i manoscritti di una biblioteca, resta
competitiva con i metodi profondi, che hanno bisogno di molti dati per essere addestrati.
"""
from __future__ import annotations

import cv2
import numpy as np
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import PCA

DIM_PCA = 64


def rootsift(m: np.ndarray, alt_corpo: float, max_punti: int = 600, seme: int = 0) -> np.ndarray:
    """RootSIFT in punti del contorno campionati, alla scala del corpo della scrittura
    (così il descrittore guarda sempre circa una lettera, qualunque sia la risoluzione)."""
    m8 = m.astype(np.uint8) * 255
    cont, _ = cv2.findContours(m8, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    if not cont:
        return np.zeros((0, 128), np.float32)
    pts = np.concatenate([c[:, 0, :] for c in cont]).astype(np.float32)
    rng = np.random.default_rng(seme)
    passo = max(1, int(alt_corpo / 4))
    pts = pts[::passo]
    if len(pts) > max_punti:
        pts = pts[rng.choice(len(pts), max_punti, replace=False)]
    dim = float(np.clip(alt_corpo * 1.2, 8, 64))
    kp = [cv2.KeyPoint(float(x), float(y), dim, 0) for x, y in pts]   # angolo fisso: lo slant è informativo
    img = cv2.GaussianBlur(255 - m8, (0, 0), 0.8)
    _, d = cv2.SIFT_create().compute(img, kp)
    if d is None:
        return np.zeros((0, 128), np.float32)
    d = d / np.maximum(d.sum(1, keepdims=True), 1e-9)
    return np.sqrt(d).astype(np.float32)


class Vocabolario:
    def __init__(self, parole: int = 32, seme: int = 0):
        self.parole, self.seme = parole, seme

    def addestra(self, descrittori: list[np.ndarray]) -> Vocabolario:
        X = np.concatenate([d for d in descrittori if len(d)])
        rng = np.random.default_rng(self.seme)
        if len(X) > 100000:
            X = X[rng.choice(len(X), 100000, replace=False)]
        dim = int(min(DIM_PCA, X.shape[1], max(2, len(X) // 10)))
        self.pca = PCA(dim, whiten=True, random_state=self.seme).fit(X)
        Z = self.pca.transform(X)
        k = int(max(2, min(self.parole, len(Z) // 40)))
        self.km = MiniBatchKMeans(k, random_state=self.seme, n_init=3, batch_size=4096).fit(Z)
        return self

    def codifica(self, d: np.ndarray) -> np.ndarray:
        k, dim = self.km.cluster_centers_.shape
        if len(d) == 0:
            return np.zeros(k * dim, np.float32)
        Z = self.pca.transform(d)
        a = self.km.predict(Z)
        V = np.zeros((k, dim))
        for i in range(k):
            sel = a == i
            if sel.any():
                V[i] = (Z[sel] - self.km.cluster_centers_[i]).sum(0)
        V = np.sign(V) * np.sqrt(np.abs(V))                       # normalizzazione a potenza
        n = np.linalg.norm(V, axis=1, keepdims=True)              # intra-normalizzazione
        V = V / np.maximum(n, 1e-9)
        v = V.ravel()
        return (v / max(np.linalg.norm(v), 1e-9)).astype(np.float32)
