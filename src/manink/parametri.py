"""Parametri dell'analisi: valori di default, lettura da TOML, registrazione.

Tutti i parametri usati finiscono in `analisi.json`, così che un risultato sia
sempre riproducibile e dichiarabile nel log editoriale.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass, field, fields

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib


@dataclass
class ParametriImmagine:
    lato_max: int = 3000            # riduzione (px sul lato maggiore); le coordinate escono in scala originale
    bande_extra: list[str] = field(default_factory=list)   # suffissi di bande aggiuntive: ["uv", "ir"]
    allinea_bande: bool = True      # registrazione ECC delle bande extra sulla banda visibile
    foglio: str = "auto"            # auto = rileva il foglio ed esclude cartone/tavolo/carte vicine | no


@dataclass
class ParametriBinarizzazione:
    metodo: str = "sauvola"         # sauvola | wolf | nick | su | otsu  (wolf/nick/su richiedono doxapy)
    finestra: int = 0               # 0 = automatica (lato minore / 30)
    k: float = 0.2


@dataclass
class ParametriRighe:
    fonte: str = "auto"             # auto | page | alto | regioni
    soglia_interlinea: float = 0.7  # frazione del passo sotto cui una banda è interlineare


@dataclass
class ParametriInchiostri:
    numero: int = 0                 # 0 = stima automatica (BIC)
    k_max: int = 6
    fusione_gradi: float = 4.0      # firme più vicine di così = stesso inchiostro
    valle: float = 0.75             # rapporto densità valle/picco sopra cui due gruppi sono un solo inchiostro
    quota_min: float = 0.002        # gruppi sotto questa quota dei pixel sono fusi nel più vicino
    od_min: float = 0.45            # densità ottica minima (somma sui canali) per la stima
    quota_segmento: float = 0.12    # quota minima di un altro inchiostro per farne un segmento a sé
    pixel_segmento: int = 250


@dataclass
class ParametriMani:
    numero: int = 0                 # 0 = stima automatica (silhouette)
    k_max: int = 6
    silhouette_min: float = 0.25    # sotto: si dichiara una sola mano
    descrittori: list[str] = field(default_factory=lambda: ["hinge", "vlad", "scalari"])
    vlad_parole: int = 32           # dimensione del vocabolario visivo (adattata al lotto)
    pixel_min: int = 150
    confidenza_bassa: float = 0.15


@dataclass
class Parametri:
    immagine: ParametriImmagine = field(default_factory=ParametriImmagine)
    binarizzazione: ParametriBinarizzazione = field(default_factory=ParametriBinarizzazione)
    righe: ParametriRighe = field(default_factory=ParametriRighe)
    inchiostri: ParametriInchiostri = field(default_factory=ParametriInchiostri)
    mani: ParametriMani = field(default_factory=ParametriMani)
    seme: int = 0

    def come_dict(self) -> dict:
        return asdict(self)


def _applica(obj, valori: dict, percorso: str = ""):
    nomi = {f.name: f for f in fields(obj)}
    for k, v in valori.items():
        if k not in nomi:
            raise ValueError(f"Parametro sconosciuto: {percorso}{k}")
        corrente = getattr(obj, k)
        if hasattr(corrente, "__dataclass_fields__"):
            if not isinstance(v, dict):
                raise ValueError(f"La sezione [{percorso}{k}] deve essere una tabella")
            _applica(corrente, v, f"{percorso}{k}.")
        else:
            setattr(obj, k, v)


def carica(percorso: str | None = None) -> Parametri:
    p = Parametri()
    if percorso:
        with open(percorso, "rb") as f:
            _applica(p, tomllib.load(f))
    return p
