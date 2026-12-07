# manink

**Distinzione di mani (grafie) e inchiostri su riproduzioni digitali di manoscritti.**

Dato un lotto di immagini, manink **propone**:

1. quanti **inchiostri** compaiono, di che colore e dove, pixel per pixel, con uno strato per inchiostro;
2. quante **mani** scrivono, riga per riga, e dove la mano cambia;
3. i **luoghi da verificare**: cambi di mano, interlinei, tratti in un altro inchiostro dentro una riga (correzioni e aggiunte posteriori);
4. il **confronto fra carte dello stesso manoscritto**: quali carte condividono una mano, dove la grafia cambia, se lo stesso inchiostro ha lo stesso colore su tutte le carte.

La macchina accelera, l'editore decide. Ogni attribuzione ha una confidenza; il CSV ha colonne vuote per la decisione dell'editore; il TEI prodotto è un elenco di proposte, non codifica definitiva.

## Indice

- [Tre modi di usarlo](#tre-modi-di-usarlo)
- [Uso da riga di comando](#uso-da-riga-di-comando)
- [Che cosa produce](#che-cosa-produce)
- [Confronto fra carte dello stesso manoscritto](#confronto-fra-carte-dello-stesso-manoscritto)
- [Righe: PAGE XML, ALTO, regioni](#righe-page-xml-alto-regioni)
- [Mani: automatico o su riferimenti](#mani-automatico-o-su-riferimenti)
- [Immagini multispettrali](#immagini-multispettrali)
- [Taratura e valutazione](#taratura-e-valutazione)
- [Limiti dichiarati](#limiti-dichiarati)
- [Documentazione](#documentazione)
- [Sviluppo](#sviluppo)

## Tre modi di usarlo

**A. La pagina web: la "home" (consigliato).** Trascini le carte, premi **Analizza**, leggi il rapporto e scarichi i risultati. Le immagini **non lasciano il tuo computer**: l'analisi gira dentro il browser. Si apre in due modi:
- **senza GitHub**: il file [`manink.html`](manink.html) nella radice del pacchetto, con doppio clic (serve Internet per scaricare Python al primo avvio). Non aprire `web/index.html`: è il modello da cui `manink.html` è costruito;
- **pubblicata** con GitHub Pages dal tuo repository (gratis se il repository è pubblico; le immagini non ci finiscono mai).

Istruzioni in [`docs/pagina-web.md`](docs/pagina-web.md).

**B. Sul repository, con GitHub Actions.** Metti le immagini in `immagini/`, poi *Actions → analizza → Run workflow*. Al termine scarichi l'artefatto `risultati-manink` e apri `rapporto.html` nel browser. Dettagli in [`docs/github-actions.md`](docs/github-actions.md).

> Le riproduzioni di biblioteca sono spesso soggette a diritti: usa un **repository privato**, e per immagini grandi Git LFS.

**C. In locale** (Python ≥ 3.10):

```bash
pip install .
pip install ".[binarizzazione]"   # facoltativo: binarizzazioni Wolf, NICK, Su (doxapy, solo con Python 3.12+)
```

## Uso da riga di comando

```bash
manink analizza immagini/ -o risultati/
```

Le immagini passate insieme sono un **unico lotto**: inchiostri e mani hanno gli stessi identificativi in tutte le carte (`ink2` a c. 3r è lo stesso gruppo di `ink2` a c. 12v).

| opzione | effetto |
|---|---|
| `--mani N`, `--inchiostri K` | fissano il numero, se noto (default: stima automatica) |
| `--riferimenti DIR` | attribuzione su campioni già attribuiti: una sottocartella per mano |
| `--layout DIR` | cartella dei PAGE XML / ALTO (`<nome immagine>.xml`) |
| `--regioni FILE.json` | righe o regioni tracciate a mano |
| `--bande uv,ir` | bande extra (`c3r_uv.tif`, `c3r_ir.tif` accanto a `c3r.tif`) |
| `--binarizzazione` | `sauvola` (default), `otsu`, `wolf`, `nick`, `su` |
| `-p manink.toml` | tutti i parametri da file (`manink parametri > manink.toml` ne scrive uno commentato) |
| `--senza-immagini`, `--senza-html` | uscite ridotte |

## Che cosa produce

| file | contenuto |
|---|---|
| `rapporto.html` | **un solo file, si apre offline**: pagina con strati d'inchiostro attivabili, riquadri per mano, tabella dei segmenti filtrabile ("solo luoghi da verificare"); un clic su un riquadro porta alla riga della tabella e viceversa |
| `segmenti.csv` | una riga per segmento (riga × inchiostro), con `DECISIONE_MANO`, `DECISIONE_INCHIOSTRO`, `NOTA_EDITORE` da compilare; si apre in Excel |
| `proposte_tei.xml` | TEI P5: `handDesc` con un `handNote` per mano, inchiostri in `additions`, `facsimile` con una `zone` per segmento (coordinate originali), candidati `handShift` / `add` / `subst` collegati alle zone |
| `confronto_carte.csv`, `confronto_mani.csv`, `confronto_inchiostri.csv` | il confronto fra le carte del lotto (vedi sotto) |
| `analisi.json` | tutto il risultato, più i **metadati di riproducibilità**: parametri, versioni del software, SHA-256 di ogni immagine |
| `<carta>_inchiostri.png`, `_strato_inkN.png`, `_mani.png` | immagini di controllo |

Righe numerate come nel testimone; un interlineo prende il numero della riga precedente con `+` (`3+` = fra r. 3 e r. 4) e non altera la numerazione. Le coordinate sono sempre in pixel dell'**immagine originale**, anche se l'elaborazione avviene su una copia ridotta.

## Confronto fra carte dello stesso manoscritto

Analizza insieme più carte dello stesso testimone (nella pagina web: caricale tutte; da riga di comando: passa la cartella). Gli inchiostri e le mani hanno gli stessi identificativi su tutte le carte, e manink le confronta:

- **profilo di ogni carta**: quote d'inchiostro e di mano, righe, cambi di mano, luoghi da verificare;
- **somiglianza delle grafie**: per ogni coppia di unità «carta · mano» il rapporto **R** fra la distanza media delle loro righe e la distanza media fra righe della stessa unità. R ≈ 1 vuol dire che le due unità si distinguono quanto due righe della stessa carta, cioè grafia compatibile; R alto, grafia diversa (soglie indicative 1,15 e 1,4, da tarare). Sono segnalate le **incoerenze**: stessa etichetta di mano ma grafia diversa, o etichette diverse ma grafia simile;
- **lo stesso inchiostro su carte diverse**: ΔE fra il colore dell'inchiostro su ciascuna carta e il suo colore medio nel lotto. Oltre 5 è uno scarto da guardare: calamaio ricaricato, conservazione diversa, altra campagna di scrittura?

Nel rapporto HTML è la sezione **«Confronto fra carte»**, con tabelle colorate; un clic su una carta la apre nel visore.

## Righe: PAGE XML, ALTO, regioni

La segmentazione in righe è il punto su cui si regge tutto il resto. manink usa, in quest'ordine:

1. **regioni JSON** dell'editore (`--regioni`, esempio in [`esempi/regioni.json`](esempi/regioni.json)): rettangoli o poligoni, con etichetta libera (es. `marg. dx`);
2. **PAGE XML o ALTO** con lo stesso nome dell'immagine, accanto ad essa, in `page/` o in `--layout`. È il formato di uscita di [Kraken](https://github.com/mittagessen/kraken), eScriptorium, Transkribus e OCR-D: per i manoscritti reali è **la strada raccomandata**. I poligoni delle righe sono rispettati (le aste che invadono la riga vicina non vengono contate), e gli `id` delle TextLine tornano nel CSV;
3. **segmentazione automatica** per profilo di proiezione, con correzione dell'inclinazione della pagina: adatta a pagine a piena giustezza con righe regolari.

## Mani: automatico o su riferimenti

**Automatico.** Raggruppa i segmenti per somiglianza grafica (clustering di Ward); il numero di mani si sceglie con il coefficiente di silhouette, e **si dichiara più di una mano solo se la separazione è netta** (silhouette ≥ 0,25, configurabile).

**Su riferimenti** (raccomandato appena possibile). Prepara una cartella così:

```
riferimenti/
  Teresa/     c12r_r1-8.png, c40v_r3-10.png ...
  T3/         c5r_interl.png ...
```

Ogni ritaglio è segmentato in righe e ogni riga vale un esempio. manink attribuisce ogni segmento alla mano più vicina; un segmento lontano da tutte resta «non attribuita» (potrebbe essere una mano non campionata). Il riepilogo riporta l'**accuratezza leave-one-out sui riferimenti**: una stima onesta della qualità attesa.

I descrittori, combinabili: `hinge` (curvatura del tratto; Bulacu & Schomaker 2007), `vlad` (RootSIFT sui contorni codificati VLAD; Christlein et al.), `scalari` (inclinazione, spessore e contrasto del tratto, proporzioni, legature). Spiegazione in [`docs/metodo.md`](docs/metodo.md).

## Immagini multispettrali

Con `--bande uv,ir` le bande extra entrano nella firma degli inchiostri, che diventa a 5 dimensioni: due inchiostri **metamerici** (identici nel visibile), come un ferrogallico e un nerofumo, si separano se si comportano diversamente all'infrarosso. Le bande sono registrate automaticamente sulla visibile (ECC affine). Il test `test_metamerismo_con_banda_ir` mostra il caso.

## Taratura e valutazione

Le soglie di default vengono da dati sintetici. Prima di usare manink su un testimone:

1. scegli 2–3 carte in cui mani e inchiostri sono noti;
2. scrivi la verità in un CSV (`immagine,riga,parte,mano,inchiostro`; esempio in [`esempi/verita.csv`](esempi/verita.csv)); le etichette sono libere;
3. lancia l'analisi e poi

   ```bash
   manink valuta risultati/segmenti.csv verita.csv -o valutazione
   ```

   che riporta accuratezza (con la migliore corrispondenza fra etichette), ARI, NMI, purezza e matrice di confusione;
4. regola i parametri (`manink parametri > manink.toml`): un inchiostro spezzato in due → alza `fusione_gradi` o abbassa `valle`; due inchiostri fusi → abbassa `fusione_gradi`, alza `valle` o fissa `numero`;
5. **dichiara nel log** il file dei parametri usato: è anche registrato in `analisi.json`.

## Prova su fotografie reali

La versione 1.3 è stata provata su tre fotografie (2000 × 1500 px, JPEG) di un dattiloscritto con nastro rosso, correzioni e aggiunte a penna, cancellature "xxxx" a macchina, una cornice e una croce a penna; le carte sono appoggiate su cartelle di cartone con altre carte ai bordi. Esito, senza parametri modificati:

- **foglio** isolato su tutte e tre le carte;
- **due inchiostri**: rosso del nastro (≈ 55%) e penna violetto-scura (≈ 45%);
- **righe** 32, 20 e 31; cornice e croce riconosciute come segni su più righe;
- **due gruppi di mano**: h1 al 92–94% nel rosso (il dattiloscritto) e h2 al 98% nella penna (le correzioni);
- **confronto**: dattiloscritto simile su tutte le carte (R 1,04–1,17); la penna di p2 e p3 è indistinguibile (R 1,00);
- tempo: circa 80 s nella pagina `manink.html`, per tre carte.

Restano errori locali: alcune righe dattiloscritte con molte cancellature a penna finiscono in h2, e le aggiunte interlineari molto vicine si fondono in una banda. Sono segnalati fra i luoghi da verificare. Per un'edizione conviene segmentare le righe con Kraken o eScriptorium e passare il PAGE XML.

## Limiti dichiarati

- **Fotografie**: il foglio è rilevato se è più chiaro del fondo e non tocca il bordo dell'immagine. Su un fondo chiaro come la carta, o con il foglio tagliato dall'inquadratura, si usa tutta l'immagine: in quel caso ritaglia prima la carta.
- **Il colore è quello della riproduzione**: dipende da fotocamera, luce, profilo colore, compressione. Confronta solo immagini della stessa campagna fotografica; meglio TIFF con target colore.
- **In RGB la natura chimica non si distingue**: inchiostri diversi dello stesso colore restano uniti, e la letteratura conferma che l'RGB è insufficiente soprattutto per i neri. Per questo servono bande UV/IR o iperspettrali.
- **Lo stesso inchiostro cambia colore** (calamaio ricaricato, degrado, corrosione): due gruppi cromatici non sono per forza due campagne di scrittura.
- **Mano e inchiostro sono indipendenti**: la stessa mano può cambiare inchiostro, mani diverse possono usare lo stesso. Le due analisi vanno lette insieme, non dedotte l'una dall'altra.
- **Mani**: su segmenti di poche parole i descrittori sono instabili (confidenze < 0,15 segnalate); mani della stessa scuola possono non separarsi. Nessun metodo automatico sostituisce l'expertise paleografica.

## Documentazione

- [`docs/metodo.md`](docs/metodo.md) — come funziona, perché, e con quali riferimenti
- [`docs/stato-dell-arte.md`](docs/stato-dell-arte.md) — ricognizione degli strumenti open source e della letteratura, e scelte di progetto
- [`docs/pagina-web.md`](docs/pagina-web.md) — la pagina web: pubblicazione e uso
- [`docs/github-actions.md`](docs/github-actions.md) — esecuzione sul repository

## Sviluppo

```bash
pip install -e ".[dev,binarizzazione]"
ruff check src tests
pytest -q
```

I test generano pagine sintetiche con verità nota: carta ingiallita, luce non uniforme, carico d'inchiostro variabile, JPEG, due mani nello stesso inchiostro, aggiunte interlineari, PAGE/ALTO, bande IR metameriche. Licenza: MIT.
