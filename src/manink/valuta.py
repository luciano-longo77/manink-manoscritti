"""Valutazione su una verità di base dell'editore: quanto le proposte sono affidabili?

La verità è un CSV con le colonne `immagine`, `riga`, eventualmente `parte`
(default 0), e una o entrambe fra `mano` e `inchiostro`. Le etichette non devono
coincidere con quelle di manink (h1, ink2...): per il clustering si misura l'accordo
fra partizioni (ARI, NMI) e l'accuratezza con la migliore corrispondenza fra etichette.
"""
from __future__ import annotations

import csv
from collections import Counter

import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def _leggi(percorso: str) -> list[dict]:
    with open(percorso, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _chiave(r: dict) -> tuple[str, str, str]:
    return (r["immagine"].strip(), r["riga"].strip(), (r.get("parte") or "0").strip())


def confronta(vere: list[str], predette: list[str]) -> dict:
    cv, cp = sorted(set(vere)), sorted(set(predette))
    M = np.zeros((len(cv), len(cp)), int)
    for v, p in zip(vere, predette):
        M[cv.index(v), cp.index(p)] += 1
    ri, ci = linear_sum_assignment(-M)
    mappa = {cp[j]: cv[i] for i, j in zip(ri, ci)}
    purezza = M.max(0).sum() / max(1, M.sum())
    return {
        "n": len(vere),
        "ARI": round(float(adjusted_rand_score(vere, predette)), 3),
        "NMI": round(float(normalized_mutual_info_score(vere, predette)), 3),
        "accuratezza_corrispondenza_ottimale": round(float(M[ri, ci].sum() / max(1, M.sum())), 3),
        "purezza": round(float(purezza), 3),
        "corrispondenza": mappa,
        "matrice": {"vere": cv, "predette": cp, "conte": M.tolist()},
        "errori": [(v, p) for (v, p), _ in Counter(zip(vere, predette)).most_common() if mappa.get(p) != v],
    }


def valuta(segmenti_csv: str, verita_csv: str) -> dict:
    pred = {_chiave(r): r for r in _leggi(segmenti_csv)}
    ver = _leggi(verita_csv)
    out = {"mancanti": []}
    for campo in ("mano", "inchiostro"):
        coppie = []
        for r in ver:
            if not (r.get(campo) or "").strip():
                continue
            p = pred.get(_chiave(r))
            if p is None:
                out["mancanti"].append(_chiave(r))
                continue
            coppie.append((r[campo].strip(), (p.get(campo) or "").strip() or "(nessuna)"))
        if coppie:
            out[campo] = confronta([c[0] for c in coppie], [c[1] for c in coppie])
    out["mancanti"] = sorted(set(out["mancanti"]))
    return out


def markdown(ris: dict) -> str:
    L = ["# Valutazione manink", ""]
    for campo in ("mano", "inchiostro"):
        if campo not in ris:
            continue
        r = ris[campo]
        L += [f"## {campo.capitalize()}", "",
              f"- segmenti confrontati: **{r['n']}**",
              f"- accuratezza (migliore corrispondenza fra etichette): **{r['accuratezza_corrispondenza_ottimale']:.1%}**",
              f"- ARI: {r['ARI']} · NMI: {r['NMI']} · purezza: {r['purezza']:.1%}",
              "- corrispondenza: " + ", ".join(f"`{p}` → `{v}`" for p, v in r["corrispondenza"].items()), "",
              "| vera \\ proposta | " + " | ".join(r["matrice"]["predette"]) + " |",
              "|---|" + "---|" * len(r["matrice"]["predette"])]
        for v, riga in zip(r["matrice"]["vere"], r["matrice"]["conte"]):
            L.append(f"| {v} | " + " | ".join(str(x) for x in riga) + " |")
        L.append("")
    if ris["mancanti"]:
        L += ["## Righe della verità senza segmento corrispondente", ""]
        L += [f"- {i} r. {r} (parte {p})" for i, r, p in ris["mancanti"]]
    return "\n".join(L) + "\n"
