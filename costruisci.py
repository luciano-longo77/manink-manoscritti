"""Costruisce il sito della pagina web di manink.

    python web/costruisci.py -o _site [--pyodide /percorso/pyodide]
    python web/costruisci.py --file manink.html        # solo la pagina singola

- incorpora in index.html i sorgenti Python del pacchetto (src/manink), così la pagina
  esegue esattamente lo stesso codice della riga di comando;
- con --pyodide, copia nel sito solo i file di Pyodide che servono (nucleo + pacchetti
  necessari e loro dipendenze): il sito non dipende da CDN esterne.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACCHETTI = ["numpy", "scipy", "opencv-python", "scikit-image", "scikit-learn"]
NUCLEO = ["pyodide.mjs", "pyodide.js", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip",
          "pyodide-lock.json", "package.json"]


def sorgenti() -> dict[str, str]:
    base = os.path.join(RADICE, "src")
    out = {}
    for cartella, _, files in os.walk(os.path.join(base, "manink")):
        if "__pycache__" in cartella:
            continue
        for f in sorted(files):
            if f.endswith((".py", ".html", ".toml")):
                p = os.path.join(cartella, f)
                with open(p, encoding="utf-8") as fh:
                    out[os.path.relpath(p, base).replace(os.sep, "/")] = fh.read()
    return out


def _norma(n: str) -> str:
    return n.lower().replace("_", "-").replace(".", "-")


def chiusura(lock: dict, nomi: list[str]) -> set[str]:
    chiavi = {_norma(k): k for k in lock["packages"]}
    visti, coda = set(), list(nomi)
    while coda:
        n = chiavi[_norma(coda.pop())]
        if n in visti:
            continue
        visti.add(n)
        coda += lock["packages"][n].get("depends", [])
    return visti


def copia_pyodide(sorgente: str, dest: str):
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(sorgente, "pyodide-lock.json"), encoding="utf-8") as f:
        lock = json.load(f)
    for f in NUCLEO:
        if os.path.exists(os.path.join(sorgente, f)):
            shutil.copy2(os.path.join(sorgente, f), dest)
    nomi = chiusura(lock, PACCHETTI)
    totale = 0
    for n in sorted(nomi):
        f = lock["packages"][n]["file_name"]
        shutil.copy2(os.path.join(sorgente, f), dest)
        totale += os.path.getsize(os.path.join(dest, f))
    print(f"Pyodide: {len(nomi)} pacchetti ({totale / 1e6:.0f} MB) in {dest}")


def pagina() -> str:
    """La pagina completa: modello + sorgenti incorporati."""
    with open(os.path.join(RADICE, "web", "index.html"), encoding="utf-8") as f:
        modello = f.read()
    carico = json.dumps(sorgenti(), ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    return modello.replace("/*__SORGENTI__*/{}", carico)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--uscita", help="cartella del sito (index.html + manink.html [+ pyodide/])")
    ap.add_argument("--file", help="scrive solo la pagina singola in questo file (es. manink.html)")
    ap.add_argument("--pyodide", help="cartella di una distribuzione Pyodide completa (da ospitare nel sito)")
    a = ap.parse_args(argv)
    testo = pagina()
    if a.file:
        with open(a.file, "w", encoding="utf-8", newline="\n") as f:
            f.write(testo)
        print(f"Pagina singola: {a.file}")
    if not a.uscita:
        return
    os.makedirs(a.uscita, exist_ok=True)
    for nome in ("index.html", "manink.html"):
        with open(os.path.join(a.uscita, nome), "w", encoding="utf-8", newline="\n") as f:
            f.write(testo)
    open(os.path.join(a.uscita, ".nojekyll"), "w").close()
    if a.pyodide:
        copia_pyodide(a.pyodide, os.path.join(a.uscita, "pyodide"))
    print(f"Pagina: {os.path.join(a.uscita, 'index.html')}")


if __name__ == "__main__":
    main()
