"""Pipeline: lotto di immagini -> inchiostri comuni al lotto -> segmenti -> mani."""
from __future__ import annotations

import datetime as dt
import os
import platform
from dataclasses import asdict, dataclass, field

import cv2
import numpy as np

from . import __version__
from . import binarizza as B
from . import confronto as CONF
from . import foglio as FO
from . import immagine as IM
from . import inchiostri as INK
from . import mani as MANI
from . import righe as R
from . import vlad as V
from .parametri import Parametri


@dataclass
class Segmento:
    immagine: str
    riga: str                          # "4"; "3+" = interlineo fra r. 3 e r. 4
    parte: int                         # 0 = la riga; 1.. = tratti in altro inchiostro dentro la riga
    box: tuple[int, int, int, int]     # coordinate dell'immagine ORIGINALE (x0, y0, x1, y1)
    pixel: int
    inchiostro: str
    composizione: dict[str, float]
    regione: str = ""
    id_fonte: str = ""
    mano: str | None = None
    confidenza_mano: float = 0.0
    cambio_mano: bool = False
    note: list[str] = field(default_factory=list)
    tipo: str = "riga"                 # riga | segno (tratto su più righe: cornice, croce, graffa, rinvio)

    @property
    def interlineare(self) -> bool:
        return self.riga.endswith("+")

    @property
    def segno(self) -> bool:
        return self.tipo == "segno"


@dataclass
class Pagina:
    img: IM.Immagine
    norm: np.ndarray
    maschera: np.ndarray
    nucleo: np.ndarray
    righe: list[R.Riga]
    fonte_righe: str
    etichette: np.ndarray | None = None      # inchiostro per pixel (-1 = carta)
    foglio: tuple[int, int, int, int] | None = None   # box del foglio rilevato (coordinate di elaborazione)
    segni: np.ndarray | None = None          # tratti che attraversano più righe (fuori dalle righe)

    @property
    def nome(self) -> str:
        return self.img.nome


@dataclass
class Risultato:
    pagine: list[Pagina]
    inchiostri: list[INK.Inchiostro]
    centri: np.ndarray
    segmenti: list[Segmento]
    mani: dict
    parametri: Parametri
    avvisi: list[str] = field(default_factory=list)
    confronto: dict = field(default_factory=dict)
    creato: str = field(default_factory=lambda: dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))

    def metadati(self) -> dict:
        import scipy
        import skimage
        import sklearn
        return {
            "software": f"manink {__version__}",
            "creato": self.creato,
            "ambiente": {"python": platform.python_version(), "opencv": cv2.__version__,
                         "numpy": np.__version__, "scikit-image": skimage.__version__,
                         "scikit-learn": sklearn.__version__, "scipy": scipy.__version__},
            "parametri": self.parametri.come_dict(),
            "immagini": [{"nome": p.nome, "sha256": p.img.sha256, "dimensioni": p.img.dimensioni_originali,
                          "scala_elaborazione": round(p.img.scala, 5), "bande": p.img.nomi_bande,
                          "righe": len(p.righe), "fonte_righe": p.fonte_righe,
                          "foglio": None if p.foglio is None else
                          [int(round(v / p.img.scala)) for v in p.foglio]} for p in self.pagine],
        }


# ------------------------------------------------------------------ preparazione
def prepara(percorso: str, par: Parametri, regioni: dict | None = None,
            cartella_layout: str | None = None) -> Pagina:
    pi, pb, pr = par.immagine, par.binarizzazione, par.righe
    img = IM.carica(percorso, pi.lato_max, pi.bande_extra, pi.allinea_bande)
    sup, box = (FO.rileva(img.rgb) if pi.foglio == "auto" else (None, None))
    bande = img.bande
    if box is not None:
        # fuori dal foglio: colore mediano della carta, così il fondo scuro non entra nella
        # stima della carta, nella binarizzazione né nelle firme degli inchiostri
        bande = bande.copy()
        bande[~sup] = np.median(bande[sup], axis=0)
    norm = IM.normalizza(bande)
    m = B.maschera(norm[..., :3], pb.metodo, pb.finestra, pb.k)
    if box is not None:
        m &= sup
    forma = m.shape
    righe, fonte = None, "proiezione"
    if pr.fonte in ("auto", "regioni") and regioni and img.nome in regioni:
        righe, fonte = R.da_regioni(regioni[img.nome], img.scala, forma), "regioni"
    if righe is None and pr.fonte in ("auto", "page", "alto"):
        trovata = R.trova_fonte(percorso, cartella_layout)
        if trovata:
            tipo, p = trovata
            righe = (R.da_alto if tipo == "alto" else R.da_page)(p, img.scala, forma)
            fonte = f"{tipo}:{os.path.basename(p)}"
        elif pr.fonte in ("page", "alto"):
            raise FileNotFoundError(f"Nessun file {pr.fonte.upper()} per {img.nome}")
    if righe is None:
        righe = R.da_proiezione(m, pr.soglia_interlinea)
    return Pagina(img, norm, m, B.nucleo(m), righe, fonte, foglio=box, segni=R.segni_multiriga(m, righe))


def _maggioranza_per_tratto(p: Pagina, n_ink: int, quota: float = 0.6):
    """Ogni tratto continuo (componente connessa) prende l'inchiostro della maggioranza dei
    suoi pixel, se questa supera `quota`: i pixel di bordo, il cui colore è mescolato alla
    carta, non creano falsi inchiostri. I tratti davvero misti (sovrascritture) restano pixel
    per pixel."""
    n, cc = cv2.connectedComponents(p.maschera.astype(np.uint8), connectivity=8)
    if n <= 1 or n_ink < 2:
        return
    sel = p.etichette >= 0
    conte = np.zeros((n, n_ink), np.int64)
    np.add.at(conte, (cc[sel], p.etichette[sel]), 1)
    tot = conte.sum(1)
    magg = conte.argmax(1)
    ok = (tot > 0) & (conte.max(1) >= quota * np.maximum(tot, 1))
    ok[0] = False
    rimpiazza = ok[cc] & sel
    p.etichette[rimpiazza] = magg[cc[rimpiazza]]


# ------------------------------------------------------------------ segmenti
def _segmenti(p: Pagina, ids: list[str], par: Parametri) -> list[tuple[Segmento, np.ndarray]]:
    q_min, px_min = par.inchiostri.quota_segmento, par.inchiostri.pixel_segmento
    s = p.img.scala
    out = []
    for r in p.righe:
        if r.x1 <= r.x0 or r.y1 <= r.y0:
            continue
        sl = (slice(r.y0, r.y1), slice(r.x0, r.x1))
        m = p.maschera[sl] & r.maschera(p.maschera.shape)
        if p.segni is not None:
            m &= ~p.segni[sl]
        et = np.where(m, p.etichette[sl], -1)
        n, cc = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
        if n <= 1:
            continue
        # inchiostro di maggioranza per componente connessa (una lettera non cambia inchiostro)
        flat_cc, flat_et = cc.ravel(), et.ravel()
        valido = flat_et >= 0
        conte = np.zeros((n, len(ids)), int)
        np.add.at(conte, (flat_cc[valido], flat_et[valido]), 1)
        comp_ink = np.where(conte.sum(1) > 0, conte.argmax(1), -1)
        comp_ink[0] = -1
        mappa = comp_ink[cc]
        tot = int((mappa >= 0).sum())
        if tot == 0:
            continue
        per_ink = np.bincount(mappa[mappa >= 0], minlength=len(ids))
        princ = int(per_ink.argmax())
        separati = [int(k) for k in np.argsort(-per_ink)
                    if k != princ and per_ink[k] >= px_min and per_ink[k] / tot >= q_min]
        # la riga tiene i tratti degli inchiostri non separati; quelli separati sono parti
        # proprie (non contati due volte nei descrittori della mano)
        gruppi = [(princ, (mappa >= 0) & ~np.isin(mappa, separati))]
        gruppi += [(k, mappa == k) for k in separati]
        for parte, (k, sel) in enumerate(gruppi):
            ys, xs = np.where(sel)
            v = et[sel & (et >= 0)]
            comp = np.bincount(v, minlength=len(ids)) / max(1, v.size)
            box = (int((r.x0 + xs.min()) / s), int((r.y0 + ys.min()) / s),
                   int(np.ceil((r.x0 + xs.max() + 1) / s)), int(np.ceil((r.y0 + ys.max() + 1) / s)))
            seg = Segmento(p.nome, r.etichetta, parte, box, int(round(sel.sum() / s / s)), ids[k],
                           {ids[i]: round(float(q), 3) for i, q in enumerate(comp) if q >= 0.01},
                           r.regione, r.id_fonte)
            if r.interlineare and parte == 0:
                seg.note.append("banda interlineare: aggiunta?")
            if parte:
                seg.note.append(f"tratti in {ids[k]} dentro la riga: aggiunta, correzione o altra mano?")
            out.append((seg, sel))
    out += _segni(p, ids)
    return out


def _segni(p: Pagina, ids: list[str]) -> list[tuple[Segmento, np.ndarray]]:
    """Tratti che attraversano più righe (cornici, croci di cancellazione, graffe, segni di
    rinvio): segmenti a sé, con inchiostro ma senza attribuzione di mano."""
    if p.segni is None or not p.segni.any():
        return []
    s = p.img.scala
    n, cc, st, _ = cv2.connectedComponentsWithStats(p.segni.astype(np.uint8), connectivity=8)
    out = []
    ordine = sorted(range(1, n), key=lambda i: (st[i, cv2.CC_STAT_TOP], st[i, cv2.CC_STAT_LEFT]))
    for k, i in enumerate(ordine, 1):
        x, y, w, h, a = st[i]
        sel = cc[y:y + h, x:x + w] == i
        et = p.etichette[y:y + h, x:x + w][sel]
        et = et[et >= 0]
        if et.size == 0:
            continue
        comp = np.bincount(et, minlength=len(ids)) / et.size
        box = (int(x / s), int(y / s), int(np.ceil((x + w) / s)), int(np.ceil((y + h) / s)))
        seg = Segmento(p.nome, f"S{k}", 0, box, int(round(a / s / s)), ids[int(comp.argmax())],
                       {ids[j]: round(float(q), 3) for j, q in enumerate(comp) if q >= 0.01}, tipo="segno")
        seg.note.append("tratto su più righe (cornice, croce di cancellazione, graffa o rinvio): "
                        "solo inchiostro, mano non valutata")
        out.append((seg, sel))
    return out


# ------------------------------------------------------------------ campioni di riferimento
def _campioni(rif: dict[str, list[str]], par: Parametri) -> tuple[list[dict], list[str]]:
    desc, nomi = [], []
    usa_vlad = "vlad" in par.mani.descrittori
    for nome, files in rif.items():
        for f in files:
            p = prepara(f, par)
            righe = p.righe or [R.Riga(0, 0, 0, p.maschera.shape[1], p.maschera.shape[0], "1")]
            for r in righe:
                m = p.maschera[r.y0:r.y1, r.x0:r.x1] & r.maschera(p.maschera.shape)
                if m.sum() < par.mani.pixel_min:
                    continue
                d = MANI.descrivi_segmento(m, usa_vlad, par.seme)
                if d is not None:
                    desc.append(d)
                    nomi.append(nome)
    if not desc:
        raise ValueError("Nessun campione di riferimento utilizzabile.")
    return desc, nomi


# ------------------------------------------------------------------ pipeline
def analizza(percorsi: list[str], par: Parametri | None = None, *, riferimenti: dict[str, list[str]] | None = None,
             regioni: dict | None = None, cartella_layout: str | None = None, avanzamento=None) -> Risultato:
    par = par or Parametri()
    log = avanzamento or (lambda *_: None)
    pagine = []
    for i, f in enumerate(percorsi):
        log(f"[{i + 1}/{len(percorsi)}] preparazione {os.path.basename(f)}")
        pagine.append(prepara(f, par, regioni, cartella_layout))
    avvisi = []
    if len({tuple(p.img.nomi_bande) for p in pagine}) > 1:
        raise ValueError("Le immagini del lotto non hanno le stesse bande.")

    # 1. inchiostri, su tutto il lotto (identificativi coerenti fra le carte)
    log("inchiostri: stima delle firme")
    pi = par.inchiostri
    stime = [INK.campiona(p.norm, p.nucleo, pi.od_min) for p in pagine]
    F = np.concatenate([s[0] for s in stime])
    if len(F) < 100:
        raise ValueError("Troppo poco inchiostro rilevato: controllare immagini e binarizzazione.")
    lab = np.concatenate([s[1] for s in stime])
    od = np.concatenate([s[2] for s in stime])
    centri = INK.raggruppa(F, numero=pi.numero, k_max=pi.k_max, fusione_gradi=pi.fusione_gradi,
                           valle_max=pi.valle, quota_min=pi.quota_min, seme=par.seme)
    for p in pagine:
        p.etichette = np.full(p.maschera.shape, -1, np.int16)
        p.etichette[p.maschera] = INK.assegna(INK.firma(INK.densita_ottica(p.norm[p.maschera])), centri)
        _maggioranza_per_tratto(p, len(centri))
    inks = INK.descrivi(centri, F, lab, od)
    ids = [d.id for d in inks]
    if len(set(round(float(p.img.scala), 3) for p in pagine)) > 1:
        avvisi.append("Le immagini hanno risoluzioni diverse: i descrittori di mano sono normalizzati "
                      "sul corpo della scrittura, ma conviene un lotto omogeneo.")

    # 2. segmenti
    coppie = []
    for p in pagine:
        coppie += _segmenti(p, ids, par)
    segmenti = [c[0] for c in coppie]

    # 3. mani
    log(f"mani: descrittori di {len(segmenti)} segmenti")
    pm = par.mani
    usa_vlad = "vlad" in pm.descrittori
    validi, desc = [], []
    X = np.zeros((0, 1))
    for seg, sel in coppie:
        if seg.segno:
            continue
        d = MANI.descrivi_segmento(sel, usa_vlad, par.seme) if sel.sum() >= pm.pixel_min else None
        if d is None:
            seg.note.append("segmento troppo piccolo per attribuire la mano")
        else:
            validi.append(seg)
            desc.append(d)
    info = {"metodo": None, "silhouette": None, "accuratezza_loo_riferimenti": None,
            "descrittori": pm.descrittori}
    if len(desc) >= 1:
        if riferimenti:
            d_rif, n_rif = _campioni(riferimenti, par)
            voc = V.Vocabolario(pm.vlad_parole, par.seme).addestra([d["sift"] for d in desc + d_rif]) if usa_vlad else None
            B_all = MANI.blocchi(desc + d_rif, pm.descrittori, voc)
            sp = MANI.Spazio().adatta(B_all)
            Xall = sp.trasforma(B_all)
            X, Xr = Xall[: len(desc)], Xall[len(desc):]
            clf = MANI.Riferimenti().adatta(Xr, n_rif)
            for seg, (nome, conf, _) in zip(validi, clf.attribuisci(X)):
                seg.mano, seg.confidenza_mano = nome or "non attribuita", round(conf, 3)
                if nome is None:
                    seg.note.append("lontano da tutte le mani di riferimento: mano non campionata?")
            loo = clf.accuratezza_loo()
            info.update(metodo="riferimenti (centroidi su campioni attribuiti dall'editore)",
                        mani_riferimento={n: n_rif.count(n) for n in clf.nomi},
                        accuratezza_loo_riferimenti=None if loo is None else round(loo, 3))
        else:
            voc = V.Vocabolario(pm.vlad_parole, par.seme).addestra([d["sift"] for d in desc]) \
                if usa_vlad and sum(len(d["sift"]) for d in desc) >= 200 else None
            Bl = MANI.blocchi(desc, pm.descrittori, voc)
            X = MANI.Spazio().adatta(Bl).trasforma(Bl)
            et, sil = MANI.raggruppa(X, pm.numero, pm.k_max, pm.silhouette_min)
            conf = MANI.confidenze(X, et)
            for seg, gruppo, c in zip(validi, et, conf):
                seg.mano, seg.confidenza_mano = f"h{gruppo + 1}", round(float(c), 3)
            info.update(metodo="clustering non supervisionato (Ward; k per silhouette)", silhouette=round(sil, 3))
            if len(validi) < 8:
                avvisi.append("Pochi segmenti: la stima del numero di mani è poco affidabile.")

    if validi:
        # inchiostri per mano: aiuta l'editore a leggere i gruppi (es. nastro della macchina
        # da scrivere contro penna delle correzioni)
        per_mano = {}
        for sg in validi:
            d = per_mano.setdefault(sg.mano, {"segmenti": 0, "pixel": 0, "inchiostri": {}})
            d["segmenti"] += 1
            d["pixel"] += sg.pixel
            for k, q in sg.composizione.items():
                d["inchiostri"][k] = d["inchiostri"].get(k, 0) + q * sg.pixel
        for d in per_mano.values():
            t = sum(d["inchiostri"].values()) or 1
            d["inchiostri"] = {k: round(v / t, 3) for k, v in sorted(d["inchiostri"].items(), key=lambda x: -x[1])}
        info["per_mano"] = dict(sorted(per_mano.items()))

    # 4. segnalazioni lungo la sequenza del testo principale
    princ = [s for s in segmenti if s.parte == 0 and s.mano and not s.interlineare and not s.segno]
    for a, b in zip(princ, princ[1:]):
        if b.mano != a.mano:
            b.cambio_mano = True
    for a, b, c in zip(princ, princ[1:], princ[2:]):
        if a.mano == c.mano != b.mano:
            b.note.append("mano isolata fra due righe dell'altra mano: verificare (aggiunta o errore?)")
    for s in segmenti:
        if s.mano and s.confidenza_mano < pm.confidenza_bassa:
            s.note.append("attribuzione incerta: verificare sull'immagine")
    log("confronto fra carte")
    conf = CONF.calcola(pagine, inks, centri, segmenti, validi, X, seme=par.seme)
    return Risultato(pagine, inks, centri, segmenti, info, par, avvisi, conf)


def serializza(r: Risultato) -> dict:
    ids = [i.id for i in r.inchiostri]
    return {
        "avvertenza": ("Ipotesi automatiche su riproduzione digitale: il colore dipende da ripresa, "
                       "profilo colore e conservazione. Non identificano la natura chimica dell'inchiostro "
                       "né l'identità dello scrivente; vanno validate dall'editore sull'immagine e, se "
                       "possibile, sull'originale."),
        "metadati": r.metadati(),
        "avvisi": r.avvisi,
        "inchiostri": [asdict(i) for i in r.inchiostri],
        "distanza_firme_gradi": {"ids": ids, "matrice": INK.distanze_firme(r.centri)},
        "delta_e2000": {"ids": ids, "matrice": INK.delta_e(r.inchiostri)},
        "mani": r.mani,
        "segmenti": [asdict(s) for s in r.segmenti],
        "confronto": r.confronto,
    }
