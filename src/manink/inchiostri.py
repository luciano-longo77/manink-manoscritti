"""Distinzione degli inchiostri: firma di densità ottica (N bande) e descrizione CIELAB.

Principio. Per un inchiostro traslucido vale con buona approssimazione la legge di
Beer-Lambert: la densità ottica OD = -log(R) di ciascuna banda cresce in proporzione al
carico d'inchiostro. Il vettore OD (una componente per banda) cambia quindi lunghezza
con pressione, spessore e sfumatura del bordo, ma non direzione. La direzione,
proiettata sul piano ortogonale all'asse neutro, è la "firma" dell'inchiostro: è lo stesso
principio della color deconvolution (Ruifrok & Johnston 2001). Con bande UV/IR la firma
ha più dimensioni e separa anche inchiostri metamerici (uguali nel visibile).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from skimage.color import deltaE_ciede2000, lab2rgb, rgb2lab
from sklearn.mixture import GaussianMixture


@dataclass
class Inchiostro:
    id: str
    nome: str                        # etichetta descrittiva, NON identificazione chimica
    lab: tuple[float, float, float]  # colore del tratto a pieno carico (sulla riflettanza normalizzata)
    rgb_hex: str
    quota: float                     # frazione dei pixel d'inchiostro del lotto
    tinta_gradi: float
    croma: float
    firma: list[float]               # centro della firma OD (gradi, N-1 coordinate)
    dispersione: float               # distanza media (gradi) delle firme dal centro
    pixel: int = 0
    note: list[str] = field(default_factory=list)


def base_ortogonale(n: int) -> np.ndarray:
    """Base ortonormale (n x n-1) del complemento ortogonale dell'asse neutro (1,...,1)."""
    A = np.c_[np.ones(n) / np.sqrt(n), np.eye(n)[:, : n - 1]]
    Q, _ = np.linalg.qr(A)
    Q = Q[:, 1:]
    return Q * np.sign(Q[0:1, :] + 1e-12)          # segno stabile


def densita_ottica(px: np.ndarray) -> np.ndarray:
    return -np.log(np.clip(px, 1 / 255, 1.0))


def firma(od: np.ndarray) -> np.ndarray:
    """Coordinate angolari (gradi, circa) della direzione OD sul piano ortogonale al neutro."""
    u = od / np.maximum(np.linalg.norm(od, axis=1, keepdims=True), 1e-9)
    return np.degrees(u @ base_ortogonale(od.shape[1]))


def nomina(L: float, a: float, b: float) -> str:
    """Nome descrittivo della tinta (soglie empiriche, da leggere, non da citare)."""
    C = float(np.hypot(a, b))
    h = float(np.degrees(np.arctan2(b, a)) % 360)
    if L < 30 and C < 12 and not (45 <= h < 100):
        # tratti molto scuri e poco saturi: neri (dopo la normalizzazione sulla carta
        # ingiallita un nero tende a una lieve dominante fredda, che non lo fa "blu")
        return "nero"
    if C < 6:
        if L < 35:
            return "nero"
        return "grigio" if L < 65 else "grigio chiaro (sbiadito)"
    if (h >= 330 or h < 45) and C >= 18:
        return "rosso"
    if 200 <= h < 300 and C >= 8:
        return "blu" if L < 60 else "azzurro (sbiadito)"
    if 130 <= h < 200 and C >= 8:
        return "verde"
    if 45 <= h < 100:
        if L < 40:
            return "bruno scuro"
        return "bruno" if L < 65 else "bruno chiaro (sbiadito)"
    if 300 <= h < 330:
        return "violetto"
    if 100 <= h < 130:
        return "giallo-bruno"
    return "rossastro" if C >= 10 else "nero-bruno"


def campiona(norm: np.ndarray, nucleo: np.ndarray, od_min: float = 0.45):
    """(firma, Lab, OD totale) dei pixel interni ai tratti abbastanza carichi."""
    px = norm[nucleo]
    od = densita_ottica(px)
    tot = od[:, :3].sum(1)
    sel = tot >= od_min
    if sel.sum() < 200:
        sel = tot >= od_min / 3
    lab = rgb2lab(px[sel, :3].reshape(-1, 1, 3)).reshape(-1, 3)
    return firma(od[sel]), lab, tot[sel]


def valle(X: np.ndarray, a: np.ndarray, b: np.ndarray, sigma: float = 1.5, passo: float = 0.5) -> float:
    """Rapporto fra la densità minima lungo il segmento a-b e il picco più basso ai suoi lati.

    La densità è un istogramma 2D delle firme, lisciato con un nucleo gaussiano di `sigma`
    gradi. Vicino a 1: nessuna valle, un solo inchiostro spezzato artificialmente in due (nubi
    allungate, compressione JPEG). Basso: due mode distinte, cioè due inchiostri anche se le
    loro nubi si sovrappongono in parte (inchiostri chiari, nastri dattilografici sottili).
    Con più di 2 dimensioni (bande UV/IR) si usa il piano delle prime due componenti principali.
    """
    if X.shape[1] > 2:
        mu = X.mean(0)
        _, _, Vt = np.linalg.svd(X - mu, full_matrices=False)
        P = Vt[:2].T
        X, a, b = (X - mu) @ P, (a - mu) @ P, (b - mu) @ P
    elif X.shape[1] == 1:
        X, a, b = np.c_[X, np.zeros(len(X))], np.r_[a, 0.0], np.r_[b, 0.0]
    from scipy.ndimage import gaussian_filter
    lo = X.min(0) - 3 * sigma
    hi = X.max(0) + 3 * sigma
    nb = np.maximum(np.ceil((hi - lo) / passo).astype(int), 2)
    H, _, _ = np.histogram2d(X[:, 0], X[:, 1], bins=nb, range=[[lo[0], hi[0]], [lo[1], hi[1]]])
    H = gaussian_filter(H, sigma / passo)
    t = np.linspace(-0.25, 1.25, 61)
    pt = a[None] + t[:, None] * (b - a)[None]
    ij = np.clip(((pt - lo) / passo).astype(int), 0, np.array(H.shape) - 1)
    v = H[ij[:, 0], ij[:, 1]]
    m = int(np.argmin(v[15:46])) + 15          # minimo fra i due centri
    picco = min(v[: m + 1].max(), v[m:].max())
    return float(v[m] / picco) if picco > 0 else 1.0


def raggruppa(F: np.ndarray, *, numero: int = 0, k_max: int = 6, fusione_gradi: float = 4.0,
              valle_max: float = 0.75, quota_min: float = 0.002, campione: int = 40000,
              seme: int = 0) -> np.ndarray:
    """Centri delle firme degli inchiostri.

    1. miscela gaussiana con k scelto per BIC (o fissato); sulle immagini reali il BIC
       sceglie quasi sempre troppi gruppi, perché le nubi non sono gaussiane;
    2. fusione, finché possibile: prima le coppie più vicine di `fusione_gradi`, poi la
       coppia senza valle di densità fra i centri (rapporto valle/picco > `valle_max`);
    3. fusione dei gruppi esigui (< quota_min) nel più vicino.
    """
    rng = np.random.default_rng(seme)
    X = F if len(F) <= campione else F[rng.choice(len(F), campione, replace=False)]
    ks = [numero] if numero else range(1, k_max + 1)
    migliore, bic_min = None, np.inf
    for k in ks:
        if len(X) < 10 * k:
            break
        g = GaussianMixture(k, covariance_type="full", random_state=seme, n_init=2, reg_covar=1e-3).fit(X)
        bic = g.bic(X)
        if bic < bic_min:
            migliore, bic_min = g, bic
    if migliore is None:
        return np.median(X, axis=0, keepdims=True)
    et = migliore.predict(X)
    gruppi = [[i] for i in range(migliore.n_components) if (et == i).any()]

    def membri(g):
        return X[np.isin(et, g)]

    while len(gruppi) > 1 and not numero:
        M = [membri(g) for g in gruppi]
        C = np.array([np.median(m, axis=0) for m in M])
        Q = np.array([len(m) for m in M]) / len(X)
        D = np.linalg.norm(C[:, None] - C[None], axis=2)
        np.fill_diagonal(D, np.inf)
        piccolo = int(np.argmin(Q))
        if D.min() < fusione_gradi:
            i, j = np.unravel_index(np.argmin(D), D.shape)
        else:
            V = np.zeros_like(D)
            for i in range(len(C)):
                for j in range(i + 1, len(C)):
                    V[i, j] = V[j, i] = valle(X, C[i], C[j])
            if V.max() > valle_max:
                i, j = np.unravel_index(np.argmax(V), V.shape)
            elif Q[piccolo] < quota_min:
                i, j = piccolo, int(np.argmin(D[piccolo]))
            else:
                break
        i, j = min(i, j), max(i, j)
        gruppi[i] += gruppi[j]
        del gruppi[j]
    gruppi.sort(key=lambda g: -len(membri(g)))
    return np.array([np.median(membri(g), axis=0) for g in gruppi])


def assegna(F: np.ndarray, centri: np.ndarray) -> np.ndarray:
    if len(F) == 0:
        return np.zeros(0, int)
    out = np.empty(len(F), int)
    for s in range(0, len(F), 500000):
        b = F[s:s + 500000]
        out[s:s + 500000] = np.linalg.norm(b[:, None] - centri[None], axis=2).argmin(1)
    return out


def descrivi(centri: np.ndarray, F: np.ndarray, lab: np.ndarray, od: np.ndarray) -> list[Inchiostro]:
    """Il colore riportato è quello del tratto a pieno carico (metà più densa dei pixel)."""
    et = assegna(F, centri)
    out = []
    for i, c in enumerate(centri):
        sel = et == i
        if sel.any():
            soglia = np.median(od[sel])
            L, a, b = map(float, np.median(lab[sel & (od >= soglia)], axis=0))
            disp = float(np.linalg.norm(F[sel] - c, axis=1).mean())
        else:
            L, a, b, disp = 50.0, 0.0, 0.0, 0.0
        r, g, bl = (np.clip(lab2rgb(np.array([[[L, a, b]]])).ravel(), 0, 1) * 255).round().astype(int)
        out.append(Inchiostro(
            id=f"ink{i + 1}", nome=nomina(L, a, b), lab=(round(L, 1), round(a, 1), round(b, 1)),
            rgb_hex=f"#{r:02x}{g:02x}{bl:02x}", quota=round(float(sel.mean()), 4),
            tinta_gradi=round(float(np.degrees(np.arctan2(b, a)) % 360), 1),
            croma=round(float(np.hypot(a, b)), 1), firma=[round(float(v), 2) for v in c],
            dispersione=round(disp, 2), pixel=int(sel.sum())))
    return out


def distanze_firme(centri: np.ndarray) -> list[list[float]]:
    return np.round(np.linalg.norm(centri[:, None] - centri[None], axis=2), 2).tolist()


def delta_e(inks: list[Inchiostro]) -> list[list[float]]:
    C = np.array([i.lab for i in inks], float)
    return np.round(deltaE_ciede2000(C[:, None, :], C[None, :, :]), 1).tolist()
