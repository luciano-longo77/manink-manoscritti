"""Raggruppamento e attribuzione delle mani a partire dai descrittori dei segmenti."""
from __future__ import annotations

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score

from . import descrittori as D
from . import vlad as V


def blocchi(desc: list[dict], quali: list[str], voc: V.Vocabolario | None) -> dict[str, np.ndarray]:
    """Matrici per blocco di descrittori (righe = segmenti)."""
    out = {}
    if "hinge" in quali:
        out["hinge"] = np.sqrt(np.stack([d["hinge"] for d in desc]))
        out["direzioni"] = np.sqrt(np.stack([d["direzioni"] for d in desc]))
    if "scalari" in quali:
        out["scalari"] = np.stack([d["scalari"] for d in desc])
    if "vlad" in quali and voc is not None:
        out["vlad"] = np.stack([voc.codifica(d["sift"]) for d in desc])
    return out


PESI = {"hinge": 1.0, "direzioni": 0.5, "scalari": 0.7, "vlad": 1.0}


class Spazio:
    """Normalizza ogni blocco in modo che la distanza tipica fra segmenti valga 1:
    nessun descrittore domina per la sola scala numerica. Le statistiche si stimano una
    volta (sul lotto, o su lotto + riferimenti) e si riapplicano identiche."""

    def adatta(self, B: dict[str, np.ndarray]) -> Spazio:
        self.stat = {}
        rng = np.random.default_rng(0)
        for k, X in B.items():
            mu = X.mean(0) if k == "scalari" else np.zeros(X.shape[1])
            sd = X.std(0) + 1e-9 if k == "scalari" else np.ones(X.shape[1])
            Z = (X - mu) / sd
            n = len(Z)
            i, j = rng.integers(0, n, (2, min(4000, n * n)))
            dist = np.linalg.norm(Z[i] - Z[j], axis=1)
            scala = float(np.median(dist[dist > 0])) if (dist > 0).any() else 1.0
            self.stat[k] = (mu, sd, scala)
        return self

    def trasforma(self, B: dict[str, np.ndarray]) -> np.ndarray:
        parti = []
        for k in sorted(self.stat):
            mu, sd, scala = self.stat[k]
            parti.append(PESI[k] * (B[k] - mu) / sd / scala)
        return np.concatenate(parti, axis=1)


def raggruppa(X: np.ndarray, numero: int = 0, k_max: int = 6, silhouette_min: float = 0.25):
    """Clustering gerarchico di Ward. Senza numero dato, k per silhouette; più di una
    mano solo se la separazione è netta (silhouette >= silhouette_min)."""
    n = len(X)
    if n < 3:
        return np.zeros(n, int), 0.0
    if numero:
        lab = AgglomerativeClustering(n_clusters=min(numero, n), linkage="ward").fit_predict(X)
        sil = silhouette_score(X, lab) if 1 < len(set(lab)) < n else 0.0
        return _ordina(lab), float(sil)
    migliore, sil_max = np.zeros(n, int), 0.0
    for k in range(2, min(k_max, n - 1) + 1):
        lab = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X)
        if np.bincount(lab).min() < 2:
            continue
        s = silhouette_score(X, lab)
        if s > sil_max:
            migliore, sil_max = lab, s
    if sil_max < silhouette_min:
        return np.zeros(n, int), float(sil_max)
    return _ordina(migliore), float(sil_max)


def _ordina(lab: np.ndarray) -> np.ndarray:
    """Rinumera i gruppi per ordine di prima apparizione nel testo (h1 = la prima mano)."""
    m = {v: i for i, v in enumerate(dict.fromkeys(lab.tolist()))}
    return np.array([m[v] for v in lab])


def confidenze(X: np.ndarray, lab: np.ndarray) -> np.ndarray:
    """Margine relativo fra il centroide assegnato e il più vicino degli altri (0..1)."""
    k = lab.max() + 1
    if k < 2:
        return np.ones(len(X))
    C = np.stack([X[lab == i].mean(0) for i in range(k)])
    Dm = np.linalg.norm(X[:, None, :] - C[None], axis=2)
    r = np.arange(len(X))
    proprio = Dm[r, lab].copy()
    Dm[r, lab] = np.inf
    altro = Dm.min(1)
    return np.clip((altro - proprio) / np.maximum(altro, 1e-9), 0, 1)


class Riferimenti:
    """Attribuzione a centroidi su campioni già attribuiti dall'editore.

    Un segmento più lontano dal centroide più vicino di 1,5 volte il raggio tipico
    (90° percentile) di quella mano resta 'non attribuito': potrebbe essere una mano
    che non è fra i riferimenti.
    """

    def adatta(self, X: np.ndarray, nomi: list[str]) -> Riferimenti:
        self.nomi = sorted(set(nomi))
        y = np.array([self.nomi.index(n) for n in nomi])
        self.C = np.stack([X[y == i].mean(0) for i in range(len(self.nomi))])
        self.raggi = []
        for i in range(len(self.nomi)):
            d = np.linalg.norm(X[y == i] - self.C[i], axis=1)
            self.raggi.append(float(np.percentile(d, 90)) if len(d) > 2 else np.inf)
        self.X, self.y = X, y
        return self

    def attribuisci(self, X: np.ndarray):
        Dm = np.linalg.norm(X[:, None] - self.C[None], axis=2)
        o = np.argsort(Dm, axis=1)
        out = []
        for d, oo in zip(Dm, o):
            i = int(oo[0])
            conf = 1.0 if len(oo) == 1 else float(np.clip((d[oo[1]] - d[i]) / d[oo[1]], 0, 1))
            nome = self.nomi[i] if d[i] <= 1.5 * self.raggi[i] else None
            out.append((nome, conf, float(d[i])))
        return out

    def accuratezza_loo(self) -> float | None:
        """Accuratezza leave-one-out sui riferimenti stessi: stima della qualità attesa."""
        if len(self.y) < 4 or len(self.nomi) < 2:
            return None
        ok = 0
        for i in range(len(self.y)):
            m = np.ones(len(self.y), bool)
            m[i] = False
            C = []
            for j in range(len(self.nomi)):
                sel = m & (self.y == j)
                C.append(self.X[sel].mean(0) if sel.any() else np.full(self.X.shape[1], np.inf))
            ok += int(np.argmin(np.linalg.norm(np.stack(C) - self.X[i], axis=1)) == self.y[i])
        return ok / len(self.y)


def descrivi_segmento(maschera_seg: np.ndarray, usa_vlad: bool, seme: int = 0) -> dict | None:
    d = D.calcola(maschera_seg)
    if d is None:
        return None
    if usa_vlad:
        d["sift"] = V.rootsift(D.ritaglia(maschera_seg.astype(bool)), d["alt_corpo"], seme=seme)
    return d
