# Changelog

## [1.3.0] — 2026-12-06
Correzioni nate dalla prova su fotografie reali: tre carte di un dattiloscritto con nastro rosso e correzioni a penna, fotografate su cartelle di cartone.
### Aggiunto
- **Rilevamento del foglio** (`foglio.py`, parametro `immagine.foglio`): nelle fotografie il cartone, il tavolo e le carte vicine sono esclusi dall'analisi. La versione 1.2 li binarizzava come inchiostro e trovava un solo «inchiostro».
- **Segni su più righe** (cornici, croci di cancellazione, graffe, rinvii): segmenti a sé (`S1`, `S2`, … ; campo `tipo = "segno"`), con inchiostro ma senza mano. Nelle proposte TEI sono candidati per `<del rend="cross">` o `<metamark>`.
- Inchiostri per mano (`mani.per_mano`), stampati in riga di comando e nella pagina web.
- Opzione «Foglio» nella pagina web.
### Modificato
- Fusione degli inchiostri: il criterio distanza/dispersione (`separabilita`) è sostituito dalla **valle di densità** fra i gruppi (`valle`, default 0,75). Separa il rosso del nastro dalla penna blu-violetta, che il vecchio criterio fondeva. **Il parametro `separabilita` non esiste più**: un vecchio file TOML che lo contiene va aggiornato.
- Righe automatiche: profilo senza i tratti su più righe, passo stimato per autocorrelazione, confini nei minimi fra picchi. Sulle tre carte di prova le righe sono 32, 20 e 31 (prima 26, 9 e 3).
- `doxapy` (facoltativo) si installa solo con Python 3.12 o superiore, come richiedono le sue versioni recenti: con Python 3.10 e 3.11 l'installazione di `.[binarizzazione]` falliva, e con essa il workflow `test`.
- La riga principale non include più i tratti degli inchiostri separati in parti proprie, che erano contati due volte nei descrittori della mano.

## [1.2.0] — 2026-12-06
### Aggiunto
- **Confronto fra carte dello stesso manoscritto** (`confronto.py`): profilo di ogni carta (quote d'inchiostro e di mano, cambi, luoghi da verificare); somiglianza delle grafie fra unità «carta · mano» con il rapporto di distanze R (≈ 1 stessa grafia) e segnalazione delle incoerenze con le etichette; colore dello stesso inchiostro carta per carta (ΔE dal colore medio del lotto). Uscite `confronto_carte.csv`, `confronto_inchiostri.csv`, `confronto_mani.csv`, sezione «Confronto fra carte» nel rapporto HTML, riepilogo nella riga di comando e nella pagina web.
- `manink.html` già costruito nella radice del pacchetto: la pagina da aprire con doppio clic.
### Corretto
- Aprendo per errore il modello `web/index.html` la pagina ora lo dice chiaramente, invece di fallire con un errore di lettura JSON; gli errori indicano la fase (scaricamento di Python, avvio, librerie).
- Inchiostro assegnato per tratto intero (maggioranza dei pixel della componente connessa): i pixel di bordo non creano più quote spurie di un altro inchiostro.
- I neri molto scuri con lieve dominante fredda, frequenti dopo la normalizzazione su carta ingiallita, non sono più chiamati «blu».

## [1.1.0] — 2026-12-06
### Aggiunto
- **Pagina web** (`web/`): carichi le carte nel browser, premi *Analizza*, leggi il rapporto e scarichi i risultati. L'analisi gira nel browser con Pyodide, eseguendo lo stesso codice del pacchetto: le immagini non lasciano il computer. Supporta PAGE XML/ALTO, bande UV/IR, mani di riferimento, file di parametri.
- La pagina funziona anche come **file singolo aperto con doppio clic** (`manink.html`), senza GitHub: Python si scarica dalla CDN ufficiale di Pyodide.
- Workflow `pagina` per la pubblicazione su GitHub Pages, con Pyodide ospitato nel sito (nessuna CDN esterna).
- `docs/pagina-web.md`.

## [1.0.0] — 2026-12-06
Prima versione.
- Inchiostri: normalizzazione rispetto alla carta, firma di densità ottica su N bande (RGB + UV/IR facoltative, con registrazione ECC), GMM con scelta per BIC e fusione per distanza e separabilità; descrizione CIELAB e ΔE2000.
- Righe: PAGE XML e ALTO (Kraken, eScriptorium, Transkribus, OCR-D), regioni JSON, o segmentazione per proiezione con correzione dell'inclinazione e riconoscimento degli interlinei.
- Mani: descrittori hinge, direzioni, scalari e VLAD su RootSIFT; clustering di Ward con silhouette, o attribuzione su campioni di riferimento con stima leave-one-out.
- Uscite: `analisi.json` con metadati di riproducibilità (parametri, versioni, SHA-256), `segmenti.csv` con colonne di decisione, `proposte_tei.xml` (handDesc, facsimile, candidati), immagini, `rapporto.html` autonomo.
- `manink valuta`: ARI, NMI, purezza, accuratezza con corrispondenza ottimale, matrice di confusione.
- Workflow GitHub Actions per test ed esecuzione sul repository.
