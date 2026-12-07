"""Lettura delle immagini, bande multispettrali, normalizzazione rispetto alla carta."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass

import cv2
import numpy as np

ESTENSIONI = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".jp2", ".webp")


@dataclass
class Immagine:
    percorso: str
    nome: str
    bande: np.ndarray          # H x W x C, float32 [0,1]; i primi 3 canali sono RGB
    nomi_bande: list[str]
    scala: float               # fattore applicato: coordinate originali = coordinate / scala
    sha256: str
    dimensioni_originali: tuple[int, int]   # (larghezza, altezza)

    @property
    def rgb(self) -> np.ndarray:
        return self.bande[..., :3]


def sha256(percorso: str) -> str:
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def _leggi(percorso: str, colore: bool) -> np.ndarray:
    dati = np.fromfile(percorso, dtype=np.uint8)          # gestisce anche percorsi non ASCII
    img = cv2.imdecode(dati, cv2.IMREAD_COLOR if colore else cv2.IMREAD_GRAYSCALE)
    if img is None:
        img = cv2.imdecode(dati, cv2.IMREAD_UNCHANGED | cv2.IMREAD_ANYDEPTH)
        if img is None:
            raise ValueError(f"Immagine illeggibile: {percorso}")
        if img.ndim == 3 and not colore:
            img = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2GRAY)
        elif img.ndim == 2 and colore:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.dtype == np.uint16:
        img = (img / 257).astype(np.uint8)
    return img


def trova_banda(percorso: str, suffisso: str) -> str | None:
    base, est = os.path.splitext(percorso)
    for e in (est, *ESTENSIONI):
        for cand in (f"{base}_{suffisso}{e}", f"{base}_{suffisso.upper()}{e}"):
            if os.path.exists(cand):
                return cand
    return None


def allinea(riferimento: np.ndarray, mobile: np.ndarray) -> np.ndarray:
    """Registrazione affine per massimizzazione del coefficiente di correlazione (ECC).

    Le bande UV/IR riprese in tempi diversi sono spesso spostate di qualche pixel: un
    errore di registrazione fa nascere "inchiostri" fittizi lungo i bordi dei tratti.
    """
    rif = cv2.GaussianBlur(riferimento.astype(np.float32), (0, 0), 1.5)
    mob = cv2.GaussianBlur(mobile.astype(np.float32), (0, 0), 1.5)
    W = np.eye(2, 3, dtype=np.float32)
    try:
        _, W = cv2.findTransformECC(rif, mob, W, cv2.MOTION_AFFINE,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), None, 5)
    except cv2.error:
        return mobile
    h, w = riferimento.shape
    return cv2.warpAffine(mobile, W, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REPLICATE)


def carica(percorso: str, lato_max: int = 3000, bande_extra: list[str] | None = None,
           allinea_bande: bool = True) -> Immagine:
    bgr = _leggi(percorso, True)
    h0, w0 = bgr.shape[:2]
    s = min(1.0, lato_max / max(h0, w0)) if lato_max else 1.0
    dim = (round(w0 * s), round(h0 * s))
    if s < 1:
        bgr = cv2.resize(bgr, dim, interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    canali, nomi = [rgb], ["R", "G", "B"]
    grigio = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    for suf in bande_extra or []:
        p = trova_banda(percorso, suf)
        if p is None:
            raise FileNotFoundError(f"Banda '{suf}' non trovata per {percorso} (atteso <nome>_{suf}.<est>)")
        b = _leggi(p, False)
        b = cv2.resize(b, dim, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        if allinea_bande:
            b = allinea(grigio, b)
        canali.append(b[..., None])
        nomi.append(suf.upper())
    return Immagine(percorso, os.path.basename(percorso), np.concatenate(canali, axis=2),
                    nomi, s, sha256(percorso), (w0, h0))


def stima_fondo(bande: np.ndarray) -> np.ndarray:
    """Colore locale della carta per ciascuna banda: chiusura morfologica (cancella i
    tratti, più scuri del fondo) seguita da sfocatura gaussiana."""
    h, w = bande.shape[:2]
    k = max(15, (min(h, w) // 40) | 1)
    nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    out = np.empty_like(bande)
    for c in range(bande.shape[2]):
        f = cv2.morphologyEx(bande[..., c], cv2.MORPH_CLOSE, nucleo)
        out[..., c] = cv2.GaussianBlur(f, (0, 0), k / 2)
    return np.clip(out, 1e-3, 1.0)


def normalizza(bande: np.ndarray) -> np.ndarray:
    """Riflettanza relativa alla carta (flat-field). Senza questo passo il raggruppamento
    dei colori segue l'intensità della luce invece del colore dell'inchiostro."""
    return np.clip(bande / stima_fondo(bande), 0.0, 1.0)


def elenca(percorsi: list[str], bande_extra: list[str] | None = None) -> list[str]:
    """Espande cartelle; esclude i file che sono bande extra di un'altra immagine."""
    files = []
    for x in percorsi:
        if os.path.isdir(x):
            files += sorted(os.path.join(x, f) for f in os.listdir(x) if f.lower().endswith(ESTENSIONI))
        else:
            files.append(x)
    suff = tuple(f"_{s.lower()}" for s in bande_extra or [])
    if suff:
        files = [f for f in files if not os.path.splitext(f)[0].lower().endswith(suff)]
    return files
