"""Confronto fra le carte di uno stesso manoscritto.

Le carte di un lotto condividono gli identificativi di inchiostri e mani; qui si
confrontano i loro profili:

- per carta: quote d'inchiostro e di mano, righe, cambi di mano, luoghi da verificare;
- inchiostri fra carte: lo stesso inchiostro (stesso id) ha lo stesso colore su ogni carta?
  Uno scarto può indicare una carica diversa del calamaio, una diversa conservazione o
  una diversa campagna di scrittura;
- mani fra carte: per ogni coppia di unità «carta · mano» il rapporto di distanza
  R = media delle distanze fra i segmenti delle due unità /
      media geometrica delle distanze interne a ciascuna unità.
  R ≈ 1: le due unità sono indistinguibili quanto i segmenti di una stessa carta;
  R grande: grafie diverse. Soglie indicative: ≤ 1,15 simile, ≤ 1,4 intermedia, oltre diversa.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab

from . import inchiostri as INK

SOGLIE_R = (1.15, 1.4)


def giudizio(r: float | None) -> str:
    if r is None:
        return "n.d."
    return "simile" if r <= SOGLIE_R[0] else "intermedia" if r <= SOGLIE_R[1] else "diversa"


def _dist_media(A: np.ndarray, B: np.ndarray, stessa: bool) -> float:
    D = np.linalg.norm(A[:, None] - B[None], axis=2)
    if stessa:
        n = len(A)
        return float(D.sum() / max(1, n * (n - 1)))
    return float(D.mean())


def calcola(pagine, inks, centri, segmenti, validi, X, campione: int = 20000, seme: int = 0) -> dict:
    rng = np.random.default_rng(seme)
    ids = [i.id for i in inks]
    nomi = [p.nome for p in pagine]

    # ---- per carta
    carte = []
    for p in pagine:
        et = p.etichette[p.maschera]
        q = np.bincount(et[et >= 0], minlength=len(ids)) / max(1, (et >= 0).sum())
        segs = [s for s in segmenti if s.immagine == p.nome]
        princ = [s for s in segs if s.parte == 0 and not s.interlineare and not s.segno]
        mani = Counter()
        for s in segs:
            if s.mano:
                mani[s.mano] += s.pixel
        tot = sum(mani.values()) or 1
        carte.append({
            "carta": p.nome, "righe": len(princ), "segmenti": len(segs),
            "inchiostri": {ids[i]: round(float(v), 4) for i, v in enumerate(q) if v >= 0.001},
            "mani": {m: round(v / tot, 4) for m, v in mani.most_common()},
            "mano_prevalente": mani.most_common(1)[0][0] if mani else None,
            "segni": sum(1 for s in segs if s.segno),
            "cambi_mano": sum(1 for s in segs if s.cambio_mano),
            "da_verificare": sum(1 for s in segs if s.cambio_mano or s.parte or s.interlineare or s.note),
        })

    # ---- inchiostri fra carte
    lab_glob = {i.id: np.array(i.lab, float) for i in inks}
    ink_carte = []
    for p in pagine:
        sel_px = p.nucleo & (p.etichette >= 0)
        px = p.norm[sel_px]
        et = p.etichette[sel_px]
        for k, iid in enumerate(ids):
            m = et == k
            if m.sum() < 200:
                continue
            v = px[m]
            if len(v) > campione:
                v = v[rng.choice(len(v), campione, replace=False)]
            od = INK.densita_ottica(v)
            tot = od[:, :3].sum(1)
            pieno = v[tot >= np.median(tot)]
            lab = np.median(rgb2lab(pieno[:, :3].reshape(-1, 1, 3)).reshape(-1, 3), axis=0)
            firma = np.median(INK.firma(od), axis=0)
            de = float(deltaE_ciede2000(lab[None], lab_glob[iid][None])[0])
            ink_carte.append({"carta": p.nome, "inchiostro": iid, "pixel": int(m.sum()),
                              "lab": [round(float(x), 1) for x in lab],
                              "delta_e_dal_lotto": round(de, 1),
                              "scarto_firma_gradi": round(float(np.linalg.norm(firma - centri[k])), 2)})

    # ---- mani fra carte: unità carta · mano
    gruppi = defaultdict(list)
    for s, x in zip(validi, X):
        if s.mano and s.parte == 0 and not s.interlineare:
            gruppi[(s.immagine, s.mano)].append(x)
    unita = [(c, m) for c in nomi for m in sorted({m for (cc, m) in gruppi if cc == c}) if len(gruppi[(c, m)]) >= 2]
    M = [[None] * len(unita) for _ in unita]
    interne = {u: _dist_media(np.stack(gruppi[u]), np.stack(gruppi[u]), True) for u in unita}
    for i, a in enumerate(unita):
        M[i][i] = 1.0
        for j in range(i + 1, len(unita)):
            b = unita[j]
            dab = _dist_media(np.stack(gruppi[a]), np.stack(gruppi[b]), False)
            r = dab / max(np.sqrt(interne[a] * interne[b]), 1e-9)
            M[i][j] = M[j][i] = round(float(r), 3)
    coppie = []
    for i, a in enumerate(unita):
        for j in range(i + 1, len(unita)):
            if a[0] != unita[j][0]:
                coppie.append({"a": f"{a[0]} · {a[1]}", "b": f"{unita[j][0]} · {unita[j][1]}",
                               "R": M[i][j], "giudizio": giudizio(M[i][j]),
                               "stessa_etichetta": a[1] == unita[j][1]})
    # coerenza: stessa etichetta ma grafia giudicata diversa, o etichette diverse ma simili
    incoerenze = [c for c in coppie if (c["stessa_etichetta"] and c["giudizio"] == "diversa")
                  or (not c["stessa_etichetta"] and c["giudizio"] == "simile")]
    return {
        "carte": carte,
        "inchiostri_per_carta": ink_carte,
        "mani": {"unita": [f"{c} · {m}" for c, m in unita], "segmenti_per_unita": [len(gruppi[u]) for u in unita],
                 "rapporto_distanze": M, "soglie": {"simile": SOGLIE_R[0], "intermedia": SOGLIE_R[1]},
                 "coppie": sorted(coppie, key=lambda c: c["R"]), "da_verificare": incoerenze},
    }


def testo(conf: dict) -> str:
    """Riepilogo leggibile per la riga di comando."""
    L = ["Confronto fra carte:"]
    for c in conf["carte"]:
        ink = ", ".join(f"{k} {v:.0%}" for k, v in c["inchiostri"].items())
        mani = ", ".join(f"{k} {v:.0%}" for k, v in c["mani"].items())
        L.append(f"  {c['carta']}: {c['righe']} righe · inchiostri {ink} · mani {mani or '-'}")
    scarti = [i for i in conf["inchiostri_per_carta"] if i["delta_e_dal_lotto"] >= 5]
    for i in scarti:
        L.append(f"  ! {i['inchiostro']} su {i['carta']}: ΔE {i['delta_e_dal_lotto']} dal colore medio del lotto")
    for c in conf["mani"]["da_verificare"]:
        L.append(f"  ! {c['a']} / {c['b']}: R = {c['R']} ({c['giudizio']})"
                 + (" ma stessa etichetta" if c["stessa_etichetta"] else " ma etichette diverse"))
    return "\n".join(L)
