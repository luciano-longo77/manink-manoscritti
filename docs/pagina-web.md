# La pagina web (la "home" di manink)

Una pagina da aprire nel browser: carichi le carte, premi **Analizza**, leggi il rapporto e scarichi i risultati. Non si installa nulla.

**Le immagini non lasciano il tuo computer.** L'analisi gira dentro il browser con lo stesso codice Python della riga di comando, eseguito da [Pyodide](https://pyodide.org) (Python compilato per il browser). Nessuna immagine viene caricata su GitHub o altrove, e il repository non si riempie di carte.

## Due modi di aprirla

| | **file `manink.html` sul tuo computer** | **pagina pubblicata (GitHub Pages)** |
|---|---|---|
| serve GitHub | no | sì |
| come si apre | doppio clic sul file | dal suo indirizzo web |
| Internet | sì, per scaricare Python (circa 55 MB, poi resta nella cache del browser) | sì, al primo avvio |
| durante l'analisi | la pagina resta ferma finché il calcolo non finisce | la pagina resta reattiva e mostra l'avanzamento |
| immagini | restano sul tuo computer | restano sul tuo computer |

In entrambi i casi l'analisi e i risultati sono identici.

## Senza GitHub: il file `manink.html`

È un solo file, nella radice del pacchetto (**non** `web/index.html`, che è il modello da cui viene costruito: se lo apri, la pagina te lo segnala). Lo copi dove vuoi (scrivania, chiavetta, cartella del progetto), lo apri con doppio clic in Chrome, Edge o Firefox, e lo usi come descritto più sotto. Quando esce una nuova versione di manink, basta sostituire il file.

Python viene scaricato da `cdn.jsdelivr.net`, il distributore ufficiale di Pyodide: se una rete aziendale o di biblioteca blocca quel sito, usa la pagina pubblicata.

Per rigenerarlo dai sorgenti: `python web/costruisci.py -o cartella` produce `cartella/index.html`, che puoi rinominare `manink.html`.

## Pubblicarla su GitHub Pages (una volta sola)

1. Carica nel repository il contenuto del pacchetto (devono esserci `src/`, `web/` e `.github/workflows/pagina.yml`).
2. Nel repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Scheda **Actions** → workflow **pagina** → **Run workflow**. Ripartirà da solo a ogni modifica del codice.
4. Dopo qualche minuto la pagina è online a `https://<tuo-utente>.github.io/<nome-repository>/`. L'indirizzo esatto compare anche in *Settings → Pages* e nel riepilogo dell'esecuzione. Salvalo nei preferiti: è la tua home.

> **Repository pubblico o privato?** Con un account GitHub gratuito, GitHub Pages pubblica solo da repository **pubblici**; per i privati serve un piano a pagamento (Pro, Team o Enterprise). Siccome la pagina non contiene immagini, il repository del codice può essere pubblico senza problemi di diritti, purché **le immagini non vengano caricate nel repository** (con la pagina web non serve più farlo).

## Usarla

1. **Carte da analizzare.** Trascina le immagini (JPG, PNG, TIFF). Facoltativi:
   - un **PAGE XML** o **ALTO** con lo stesso nome della carta (`c3r.jpg` + `c3r.xml`), esportato da Kraken, eScriptorium o Transkribus: le righe saranno quelle, ed è la scelta più precisa;
   - **bande UV/IR** con il suffisso `_uv` / `_ir` (`c3r_ir.tif`), indicate poi nel campo *Bande extra* (`uv,ir`).
2. **Opzioni.** Numero di mani e di inchiostri se li conosci (0 = stima automatica). Nelle *opzioni avanzate*: risoluzione di lavoro, binarizzazione, fonte delle righe, descrittori, file di parametri TOML.
3. **Mani di riferimento** (facoltativo, ma è il modo più affidabile). *+ aggiungi una mano*: un nome (es. `Teresa`, `T3`) e uno o più ritagli già attribuiti da te. Il riepilogo indicherà l'accuratezza stimata sui riferimenti.
4. **Analizza.** Al primo avvio la pagina scarica Python e le librerie (circa 55 MB, una volta: poi restano nella cache del browser). Una carta richiede in genere da qualche secondo a un minuto, secondo dimensioni e computer.
5. **Più carte dello stesso manoscritto.** Caricale tutte insieme: vengono analizzate come un lotto unico e poi confrontate. Il riepilogo mostra il profilo di ogni carta; il rapporto ha la sezione **«Confronto fra carte»** (somiglianza delle grafie, colore dello stesso inchiostro carta per carta), e lo zip contiene i tre CSV di confronto.
6. **Risultati.** Il rapporto interattivo compare sotto. Puoi scaricare tutto in uno zip oppure i singoli file: `rapporto.html`, `segmenti.csv` (da compilare con le tue decisioni), `proposte_tei.xml`, `analisi.json`.

## Domande frequenti

- **Posso aprire la pagina con un doppio clic?** Sì, il file `manink.html` (vedi sopra). La pagina copiata dal sito pubblicato, invece, cerca Python nella cartella `pyodide/` accanto a sé, e se non la trova lo scarica dalla rete come `manink.html`.
- **È lenta.** Abbassa la *risoluzione di lavoro* (es. 1500) o scegli i descrittori *hinge + scalari*. Le coordinate restano in scala originale.
- **Funziona su tablet?** Sì sui browser moderni, ma servono memoria e pazienza: meglio un computer.
- **Che browser?** Chrome, Edge, Firefox e Safari recenti.

## Per chi sviluppa

`web/index.html` è il modello della pagina. `web/costruisci.py` vi incorpora i sorgenti di `src/manink` (la pagina esegue sempre lo stesso codice del pacchetto) e copia nel sito solo i file di Pyodide necessari:

```bash
python web/costruisci.py -o _site --pyodide /percorso/pyodide-314.0.8
cd _site && python -m http.server 8000
```

Senza `--pyodide` la pagina carica Pyodide dalla CDN jsDelivr (`https://cdn.jsdelivr.net/pyodide/v314.0.8/full/`, lo stesso indirizzo che Pyodide usa internamente): è il file `manink.html` da aprire con doppio clic. Aperta da `file://` la pagina esegue Python nel thread principale, perché i browser non consentono worker in modulo da file locali; servita via HTTP usa un worker. Il sito pubblicato dal workflow ospita sempre la propria copia di Pyodide.
