"""Pagine sintetiche con mani e inchiostri noti (verità di base) per i test."""
from __future__ import annotations

import cv2
import numpy as np

TESTI = ["nacque questa venerabil madre nella citta", "di palermo in giorno di vennerdi alli",
         "festa di santa restituta suo padre si chiamo", "luigi riggio e fu di nobil sangue come",
         "anche la madre che si chiamaua giouanna", "nel battesimo si chiamo giulia e fu alleuata",
         "nel tempo della sua fanciullezza con gran", "cura del timor di dio e si uedeua sin da"]

BRUNO = (78, 52, 30)       # RGB, tipo ferrogallico
NERO = (28, 26, 30)
ROSSO = (170, 40, 30)

MANI = {
    "A": dict(font=cv2.FONT_HERSHEY_SIMPLEX, scala=1.05, spessore=2, taglio=0.0),
    "B": dict(font=cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, scala=1.25, spessore=3, taglio=0.35),
}
PASSO, Y0, X0 = 90, 120, 60


def carta(h=1400, w=1100, seme=0):
    rng = np.random.default_rng(seme)
    base = np.array([228, 214, 180], np.float32)              # carta ingiallita
    gy = np.linspace(1.0, 0.85, h)[:, None, None]             # luce non uniforme
    gx = np.linspace(0.92, 1.0, w)[None, :, None]
    return base * gy * gx + rng.normal(0, 4, (h, w, 3))


def tratto(forma, testo, x, y, mano):
    p = MANI[mano]
    h, w = forma
    s = np.zeros((h, w), np.uint8)
    cv2.putText(s, testo, (x, y), p["font"], p["scala"], 255, p["spessore"], cv2.LINE_AA)
    if p["taglio"]:
        M = np.float32([[1, -p["taglio"], p["taglio"] * y], [0, 1, 0]])
        s = cv2.warpAffine(s, M, (w, h))
    return s.astype(np.float32) / 255


def stendi(img, alfa, colore, seme):
    rng = np.random.default_rng(seme)
    col = np.array(colore, np.float32) * (1 + rng.normal(0, 0.05, img.shape[:2] + (1,)))   # carico variabile
    img[:] = img * (1 - alfa[..., None]) + col * alfa[..., None]


def pagina(schema, seme=0, aggiunte=()):
    """schema: [(mano, colore), ...] per riga; aggiunte: [(riga_indice, testo, colore)] interlineari."""
    img = carta(seme=seme)
    for i, (mano, col) in enumerate(schema):
        stendi(img, tratto(img.shape[:2], TESTI[i % len(TESTI)], X0, Y0 + i * PASSO, mano), col, seme + i)
    for riga, testo, col in aggiunte:
        stendi(img, tratto(img.shape[:2], testo, 650, Y0 + riga * PASSO - PASSO // 2, "A"), col, seme + 99)
    return np.clip(cv2.GaussianBlur(img, (0, 0), 0.6), 0, 255).astype(np.uint8)


def box_righe(n):
    """Box approssimativi delle righe (per PAGE/ALTO di prova)."""
    return [(X0 - 10, Y0 + i * PASSO - 32, 1060, Y0 + i * PASSO + 14) for i in range(n)]


def salva(percorso, rgb):
    cv2.imwrite(str(percorso), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR) if rgb.ndim == 3 else rgb)


def su_cartella(rgb, seme=0):
    """Fotografia d'archivio: la pagina su una cartella di cartone, su un tavolo grigio, con
    una striscia di un'altra carta che entra dal bordo. Restituisce (immagine, box della pagina)."""
    rng = np.random.default_rng(seme)
    h, w = rgb.shape[:2]
    H, W = int(h * 1.35), int(w * 1.4)
    img = np.empty((H, W, 3), np.float32)
    img[:] = (196, 200, 206)                                     # tavolo
    cv2.rectangle(img, (int(W * 0.04), int(H * 0.03)), (int(W * 0.96), H - 1), (150, 128, 100), -1)   # cartone
    img[int(H * 0.2):int(H * 0.7), : int(W * 0.03)] = (238, 232, 215)                                   # altra carta
    img += rng.normal(0, 3, img.shape)
    x0, y0 = (W - w) // 2, (H - h) // 2
    img[y0:y0 + h, x0:x0 + w] = rgb
    return np.clip(img, 0, 255).astype(np.uint8), (x0, y0, x0 + w, y0 + h)


def con_cornice(rgb, righe=(6, 10), colore=NERO):
    """Cornice a penna attorno a un gruppo di righe e croce di cancellazione (segni su più righe)."""
    img = rgb.astype(np.float32)
    a = np.zeros(img.shape[:2], np.uint8)
    ya, yb = Y0 + righe[0] * PASSO - 50, Y0 + righe[1] * PASSO + 25
    cv2.rectangle(a, (X0 - 25, ya), (1070, yb), 255, 3, cv2.LINE_AA)
    cv2.line(a, (X0, ya + 10), (1050, yb - 10), 255, 3, cv2.LINE_AA)
    cv2.line(a, (X0, yb - 10), (1050, ya + 10), 255, 3, cv2.LINE_AA)
    stendi(img, a.astype(np.float32) / 255, colore, 7)
    return np.clip(img, 0, 255).astype(np.uint8)
