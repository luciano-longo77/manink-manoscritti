# Esecuzione sul repository (GitHub Actions)

Per usare manink **senza installare Python sul proprio computer**: l'analisi gira sui server di GitHub e i risultati si scaricano dal browser.

## Una tantum

1. Il repository deve contenere questo pacchetto (cartelle `src/`, `.github/workflows/` e `pyproject.toml` nella radice).
2. **Repository privato**, se le immagini sono soggette ai diritti della biblioteca.
3. Per immagini grandi (TIFF) conviene **Git LFS**: `git lfs track "*.tif"`. Il workflow scarica i file LFS (`lfs: true`).
4. Nelle impostazioni del repository, *Actions → General*, le Actions devono essere abilitate.

## Ogni analisi

1. Carica le immagini in `immagini/` (e, se li hai, i PAGE XML con lo stesso nome; i campioni di mano in `riferimenti/<mano>/`).
2. Scheda **Actions** → workflow **analizza** → **Run workflow**. Compila i campi se servono (numero di mani o inchiostri, cartella dei riferimenti, bande, file di parametri) → **Run**.
   - Anche un push che modifica `immagini/` avvia l'analisi con i valori di default.
3. Al termine, nella pagina dell'esecuzione:
   - il **riepilogo** mostra inchiostri, mani e luoghi da verificare;
   - in fondo, **Artifacts → risultati-manink** scarica uno zip con `rapporto.html`, `segmenti.csv`, `proposte_tei.xml`, `analisi.json` e le immagini di controllo.
4. Apri `rapporto.html` con un doppio clic: funziona offline.

I risultati **non vengono scritti nel repository**: restano come artefatto per 14 giorni (`retention-days` nel workflow).

## Test automatici

Il workflow **test** esegue stile e test su Python 3.10–3.13 a ogni modifica del codice: il badge verde garantisce che il pacchetto funzioni come documentato.

## Limiti di GitHub Actions

- Un job dura al massimo 6 ore (il workflow è impostato a 120 minuti): per lotti molto grandi, dividere le cartelle.
- I minuti gratuiti per i repository privati sono limitati (vedi le impostazioni di fatturazione del proprio account).
