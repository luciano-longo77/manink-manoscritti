"""Riga di comando di manink.

    manink analizza IMMAGINI... -o risultati/ [opzioni]
    manink valuta risultati/segmenti.csv verita.csv
    manink parametri > manink.toml
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__

PARAMETRI_ESEMPIO = os.path.join(os.path.dirname(__file__), "modelli", "manink.toml")


def _analizza(a):
    from . import analisi, rapporto
    from . import immagine as IM
    from . import parametri as P

    par = P.carica(a.parametri)
    if a.inchiostri is not None:
        par.inchiostri.numero = a.inchiostri
    if a.mani is not None:
        par.mani.numero = a.mani
    if a.bande:
        par.immagine.bande_extra = [b.strip() for b in a.bande.split(",") if b.strip()]
    if a.binarizzazione:
        par.binarizzazione.metodo = a.binarizzazione
    if a.lato_max:
        par.immagine.lato_max = a.lato_max
    if a.fonte_righe:
        par.righe.fonte = a.fonte_righe

    files = IM.elenca(a.immagini, par.immagine.bande_extra)
    if not files:
        sys.exit("Nessuna immagine trovata.")
    rif = None
    if a.riferimenti:
        rif = {d: IM.elenca([os.path.join(a.riferimenti, d)])
               for d in sorted(os.listdir(a.riferimenti)) if os.path.isdir(os.path.join(a.riferimenti, d))}
        rif = {k: v for k, v in rif.items() if v}
        if not rif:
            sys.exit(f"Nessun campione in {a.riferimenti}: serve una sottocartella per mano.")
    regioni = None
    if a.regioni:
        from . import righe
        regioni = righe.carica_regioni_json(a.regioni)

    log = (lambda *_: None) if a.silenzioso else (lambda msg: print(msg, file=sys.stderr))
    r = analisi.analizza(files, par, riferimenti=rif, regioni=regioni, cartella_layout=a.layout, avanzamento=log)
    rapporto.tutto(r, a.uscita, con_immagini=not a.senza_immagini, con_html=not a.senza_html)

    print(f"{len(files)} immagini, {len(r.segmenti)} segmenti → {a.uscita}/")
    print("Inchiostri:")
    for d in r.inchiostri:
        print(f"  {d.id}: {d.nome:<26} {d.rgb_hex}  L*a*b*={d.lab}  {d.quota:6.1%}")
    mani = sorted({s.mano for s in r.segmenti if s.mano})
    extra = []
    if r.mani.get("silhouette") is not None:
        extra.append(f"silhouette {r.mani['silhouette']}")
    if r.mani.get("accuratezza_loo_riferimenti") is not None:
        extra.append(f"accuratezza LOO sui riferimenti {r.mani['accuratezza_loo_riferimenti']:.0%}")
    print(f"Mani: {', '.join(mani) or '-'}  [{r.mani['metodo']}{'; ' + '; '.join(extra) if extra else ''}]")
    nomi_ink = {i.id: i.nome for i in r.inchiostri}
    for m, d in r.mani.get("per_mano", {}).items():
        ink = ", ".join(f"{k} {nomi_ink.get(k, '')} {v:.0%}" for k, v in list(d["inchiostri"].items())[:2])
        print(f"  {m}: {d['segmenti']} segmenti · {ink}")
    for av in r.avvisi:
        print(f"Avviso: {av}")
    if len(r.pagine) > 1:
        from . import confronto
        print(confronto.testo(r.confronto))
    punti = [s for s in r.segmenti if s.cambio_mano or s.parte or s.interlineare or s.segno]
    if punti:
        print("Luoghi da verificare:")
        for s in punti:
            if s.segno:
                print(f"  {s.immagine} {s.riga}: segno su più righe in {s.inchiostro} (cornice, croce, rinvio?)")
                continue
            tipo = ("cambio di mano" if s.cambio_mano else f"interlineo in {s.inchiostro}" if s.interlineare
                    else f"tratti in {s.inchiostro}")
            print(f"  {s.immagine} r.{s.riga}: {tipo} ({s.mano}, conf. {s.confidenza_mano:.2f})")


def _valuta(a):
    from . import valuta
    ris = valuta.valuta(a.segmenti, a.verita)
    md = valuta.markdown(ris)
    print(md)
    if a.uscita:
        base = os.path.splitext(a.uscita)[0]
        with open(base + ".md", "w", encoding="utf-8") as f:
            f.write(md)
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump(ris, f, ensure_ascii=False, indent=2)


def _parametri(_a):
    with open(PARAMETRI_ESEMPIO, encoding="utf-8") as f:
        sys.stdout.write(f.read())


def main(argv=None):
    ap = argparse.ArgumentParser(prog="manink", description="Distinzione di mani (grafie) e inchiostri su "
                                 "riproduzioni digitali di manoscritti. Produce proposte da validare.")
    ap.add_argument("--version", action="version", version=f"manink {__version__}")
    sub = ap.add_subparsers(dest="comando", required=True)

    an = sub.add_parser("analizza", help="analizza un lotto di immagini")
    an.add_argument("immagini", nargs="+", help="file o cartelle, analizzati come un unico lotto")
    an.add_argument("-o", "--uscita", default="risultati_manink")
    an.add_argument("-p", "--parametri", help="file TOML dei parametri (vedi: manink parametri)")
    an.add_argument("--inchiostri", type=int, help="numero di inchiostri, se noto (0 = stima)")
    an.add_argument("--mani", type=int, help="numero di mani, se noto (0 = stima)")
    an.add_argument("--riferimenti", help="cartella con una sottocartella per mano, con campioni già attribuiti")
    an.add_argument("--layout", help="cartella dei PAGE XML / ALTO (<nome immagine>.xml)")
    an.add_argument("--fonte-righe", choices=["auto", "page", "alto", "regioni"], help="origine delle righe")
    an.add_argument("--regioni", help="JSON {nome_immagine: [regioni]} tracciate dall'editore")
    an.add_argument("--bande", help="suffissi di bande extra, es. 'uv,ir' per c1r_uv.tif, c1r_ir.tif")
    an.add_argument("--binarizzazione", choices=["sauvola", "otsu", "wolf", "nick", "su"])
    an.add_argument("--lato-max", type=int, help="riduzione delle immagini (px, lato maggiore)")
    an.add_argument("--senza-immagini", action="store_true", help="non scrivere le PNG")
    an.add_argument("--senza-html", action="store_true", help="non scrivere rapporto.html")
    an.add_argument("-q", "--silenzioso", action="store_true")
    an.set_defaults(fun=_analizza)

    va = sub.add_parser("valuta", help="confronta le proposte con una verità di base dell'editore")
    va.add_argument("segmenti", help="segmenti.csv prodotto da 'analizza'")
    va.add_argument("verita", help="CSV con immagine, riga, [parte], mano e/o inchiostro")
    va.add_argument("-o", "--uscita", help="scrive anche <nome>.md e <nome>.json")
    va.set_defaults(fun=_valuta)

    pa = sub.add_parser("parametri", help="stampa un file di parametri commentato")
    pa.set_defaults(fun=_parametri)

    a = ap.parse_args(argv)
    try:
        a.fun(a)
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        sys.exit(f"Errore: {e}")


if __name__ == "__main__":
    main()
