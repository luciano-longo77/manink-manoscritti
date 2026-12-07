# Metodo

## Indice

- [0. Il foglio nella fotografia](#0-il-foglio-nella-fotografia)
- [1. Normalizzazione rispetto alla carta](#1-normalizzazione-rispetto-alla-carta)
- [2. Maschera dell'inchiostro](#2-maschera-dellinchiostro)
- [3. Inchiostri: la firma di densità ottica](#3-inchiostri-la-firma-di-densità-ottica)
- [4. Righe e segmenti](#4-righe-e-segmenti)
- [5. Mani: descrittori](#5-mani-descrittori)
- [6. Mani: raggruppamento e attribuzione](#6-mani-raggruppamento-e-attribuzione)
- [7. Segnalazioni](#7-segnalazioni)
- [8. Confronto fra carte](#8-confronto-fra-carte)
- [9. Riproducibilità](#9-riproducibilità)
- [Riferimenti](#riferimenti)

## 0. Il foglio nella fotografia

Le riproduzioni d'archivio sono spesso fotografie del foglio appoggiato su una cartella o un tavolo, con altre carte ai bordi. Senza un passo dedicato il cartone scuro viene binarizzato come "inchiostro", domina le firme di colore (fino a fondere inchiostri diversi in uno solo) e falsa il profilo delle righe. Lo si è visto provando la versione 1.2 su fotografie reali di un dattiloscritto con correzioni a penna: un solo "inchiostro" e righe sbagliate.

Il foglio è la regione **chiara e poco satura più grande che non tocca il bordo dell'immagine**: soglia di Otsu sulla luminosità L\* (immagine ridotta a 600 px), croma < 30, chiusura morfologica perché le righe di testo non spezzino il foglio. La regione deve occupare almeno il 12% dell'immagine e riempire almeno l'80% del suo inviluppo convesso. Il foglio si ottiene dall'inviluppo convesso, ristretto di un piccolo margine. Fuori dal foglio i pixel prendono il colore mediano della carta prima della normalizzazione, e la maschera dell'inchiostro vi è azzerata. Se nessuna regione soddisfa i criteri l'immagine è trattata come una scansione a piena pagina e si usa tutta. Si disattiva con `foglio = "no"`. Il box del foglio è registrato in `analisi.json`.

## 1. Normalizzazione rispetto alla carta

Il colore locale della carta si stima con una **chiusura morfologica** di ciascuna banda: un nucleo più largo del tratto cancella la scrittura, che è più scura del fondo. Segue una sfocatura gaussiana. Dividendo l'immagine per questa stima (*flat-field*) ogni pixel diventa una **riflettanza relativa alla carta**: l'ingiallimento e la luce non uniforme si annullano.

Il passo non è cosmetico. Su riproduzioni non normalizzate il raggruppamento dei colori segue l'intensità della luce invece del colore dell'inchiostro: due metà della stessa pagina, illuminate diversamente, diventerebbero due "inchiostri".

## 2. Maschera dell'inchiostro

La soglia adattiva di **Sauvola** è lo standard per i documenti storici con fondo disomogeneo. Con la dipendenza facoltativa `binarizzazione` (libreria Δoxa / doxapy) sono disponibili anche **Wolf**, **NICK** e **Su**, pensati per documenti antichi e degradati. Si scartano le macchie minuscole. Per il colore si usa solo il **nucleo** dei tratti, cioè i pixel lontani dal bordo, il cui colore non è mescolato a quello della carta.

## 3. Inchiostri: la firma di densità ottica

Per un inchiostro traslucido vale con buona approssimazione la legge di **Beer-Lambert**: la densità ottica `OD = −log R` di ciascuna banda cresce in proporzione al carico d'inchiostro. Il vettore OD (una componente per banda) si allunga o si accorcia con pressione, spessore e bordo sfumato, ma **non cambia direzione**. La direzione, proiettata sul piano ortogonale all'asse neutro `(1, …, 1)`, è la **firma** dell'inchiostro: 2 coordinate angolari in RGB, N−1 con N bande. È lo stesso principio della *color deconvolution* (Ruifrok & Johnston 2001).

Perché non raggruppare direttamente in CIELAB? Perché in L\*a\*b\* lo stesso inchiostro forma una nube allungata lungo la luminosità, e qualsiasi algoritmo di clustering la spezza in "scuro", "medio" e "chiaro". Lo si è verificato sviluppando lo strumento: su pagine sintetiche con un inchiostro bruno e un'aggiunta rossa, il clustering in Lab ha restituito tre "bruni" e ha perso il rosso; la firma OD trova esattamente i due inchiostri.

Procedura:

1. **miscela gaussiana** sulle firme, con numero di componenti scelto per BIC (o fissato);
2. **fusione** iterativa: prima la coppia di gruppi più vicina, se dista meno di `fusione_gradi` (default 4°); poi la coppia **senza una valle di densità** fra i due centri. La densità è un istogramma 2D delle firme lisciato con un nucleo gaussiano di 1,5°; il criterio è il rapporto fra il minimo lungo il segmento che unisce i centri e il picco più basso ai suoi lati. Con un rapporto sopra `valle` (default 0,75) i due gruppi sono lo stesso inchiostro, spezzato dal BIC: sulle immagini reali il BIC sceglie quasi sempre troppi gruppi, perché le nubi non sono gaussiane (neri compressi in JPEG, bordi dei tratti). Un rapporto basso indica due mode distinte, cioè due inchiostri, anche quando le nubi si sovrappongono in parte. Una prima versione usava il rapporto distanza / dispersione, ma sulle fotografie reali fondeva il rosso del nastro dattilografico (chiaro e sottile, quindi con firme disperse) con la penna blu-violetta, che pure formano due mode ben distinte (rapporto valle/picco ≈ 0,5);
3. fusione dei gruppi **esigui** (< 0,2% dei pixel) nel più vicino.

Ogni pixel della maschera è assegnato all'inchiostro più vicino. Per la descrizione si riporta il colore CIELAB del **tratto a pieno carico** (la metà più densa dei pixel), un nome descrittivo, le distanze fra firme (gradi) e i ΔE2000 fra colori.

**Bande UV/IR.** La firma accetta qualsiasi numero di bande. Due inchiostri metamerici, cioè identici nel visibile ma con spettri diversi, hanno la stessa firma RGB e firme diverse se una banda li distingue. Le bande extra sono registrate sulla visibile con l'algoritmo **ECC** (trasformazione affine): un disallineamento di pochi pixel farebbe nascere inchiostri fittizi lungo i bordi dei tratti.

## 4. Righe e segmenti

Le righe vengono da regioni JSON, da **PAGE XML / ALTO** o, in mancanza, dal profilo di proiezione orizzontale. La segmentazione automatica procede così:

1. correzione dell'inclinazione globale (angolo che massimizza la varianza del profilo);
2. profilo calcolato **senza i tratti alti più di tre corpi di scrittura** (cornici, croci di cancellazione, graffe), che riempirebbero le valli fra le righe;
3. **passo di riga** stimato per autocorrelazione del profilo;
4. picchi del profilo distanti almeno 0,35 passi, perché le aggiunte interlineari restino picchi propri, e confini di riga nei minimi fra picchi consecutivi.

Una banda stretta fra due righe a passo regolare è un **interlineo**.

**Segni su più righe.** I tratti più alti di 1,6 passi di riga (cornici, croci che cancellano un passo, graffe, segni di rinvio) sono tolti dalle righe e diventano segmenti a sé, con etichetta `S1`, `S2`, …. Ne viene riportato l'inchiostro ma non la mano. Nelle proposte TEI sono candidati per `<del rend="cross">` o `<metamark>`. Senza questo passo una croce che attraversa dieci righe ne falsava l'inchiostro prevalente e i descrittori della mano.

Dentro ogni riga, ogni **componente connessa** prende l'inchiostro di maggioranza: una lettera non cambia inchiostro a metà, e questo pulisce i pixel di bordo assegnati male. Se un inchiostro diverso dal principale copre almeno il 12% della riga (e 250 pixel), i suoi tratti diventano un **segmento a sé**: è il caso tipico di correzioni e aggiunte posteriori, e la sua mano viene valutata separatamente. La riga tiene solo i tratti degli inchiostri non separati, così nessun tratto è contato due volte nei descrittori.

Per ogni mano trovata si riportano gli inchiostri in cui è scritta (`mani.per_mano` in `analisi.json`). Su un dattiloscritto corretto a penna, per esempio, un gruppo è al 92–94% nel rosso del nastro e l'altro al 98% nell'inchiostro della penna: è la chiave di lettura dei gruppi, che restano anonimi (h1, h2).

## 5. Mani: descrittori

Tutti indipendenti dal testo, e quindi utilizzabili su righe che dicono cose diverse.

- **Hinge** (Bulacu & Schomaker 2007). In ogni punto del contorno si misurano le direzioni dei due rami, avanti e indietro, e se ne fa l'istogramma congiunto: descrive curvatura e modulo del tratto. È uno dei descrittori più robusti per l'identificazione degli scriventi su poco materiale, ed è tuttora usato sui manoscritti storici, spesso in combinazione con altri.
- **Direzioni del contorno**: istogramma a 12 classi.
- **VLAD su RootSIFT** (Christlein et al. 2015, 2017). Descrittori SIFT nei punti del contorno, alla scala del corpo della scrittura, con orientamento fisso (l'inclinazione è informativa); trasformazione RootSIFT (Arandjelović & Zisserman 2012); sbiancamento PCA; vocabolario visivo per k-means appreso sul lotto stesso, senza etichette; codifica **VLAD** (Jégou et al. 2010) con normalizzazione a potenza, intra-normalizzazione e L2. È la pipeline classica dell'identificazione degli scriventi, ed è il riferimento con cui si confrontano i metodi profondi.
- **Scalari**: inclinazione (angolo di taglio che rende più nitido il profilo verticale), rapporto corpo/riga e posizione del corpo, spessore relativo del tratto e sua variabilità (contrasto fra pieni e filetti), densità, ampiezza mediana e al 90° percentile delle componenti connesse (grado di legatura). Sono normalizzati sul corpo della scrittura, quindi indipendenti dalla risoluzione.

Perché non una rete neurale? I metodi profondi più recenti hanno bisogno di molti dati etichettati o di un pre-addestramento su grandi corpora, e le collezioni di un singolo fondo sono di solito troppo piccole per addestrarli. Le loro decisioni, inoltre, sono difficili da spiegare a un editore. La scelta qui è un insieme di descrittori **classici, interpretabili e verificati in letteratura**, che girano su un normale computer o su GitHub Actions in minuti. Si veda [`stato-dell-arte.md`](stato-dell-arte.md).

## 6. Mani: raggruppamento e attribuzione

Ogni blocco di descrittori è riscalato in modo che la **distanza tipica fra due segmenti valga 1**: così nessun blocco domina per la sola scala numerica. Poi i blocchi si concatenano con pesi fissi: hinge 1, VLAD 1, scalari 0,7, direzioni 0,5.

- **Senza riferimenti**: clustering gerarchico di **Ward**. Il numero di mani è scelto per **silhouette** fra 2 e `k_max`, ma si dichiara più di una mano solo se la silhouette supera 0,25. Altrimenti si preferisce dire «una mano» che inventarne due. I gruppi sono numerati per ordine di apparizione (`h1` è la prima mano del lotto). La confidenza è il margine relativo fra il centroide assegnato e il più vicino degli altri.
- **Con riferimenti**: il vocabolario VLAD e la normalizzazione si stimano su lotto e riferimenti insieme; ogni segmento va al **centroide** di mano più vicino. Se dista più di 1,5 volte il raggio tipico di quella mano (90° percentile delle distanze dei suoi campioni), resta *non attribuito*. L'**accuratezza leave-one-out** sui riferimenti stima la qualità attesa.

## 7. Segnalazioni

- **Cambio di mano**: nel testo principale, la mano di una riga differisce da quella della riga precedente.
- **Mano isolata**: una riga di mano diversa fra due righe della stessa mano, da verificare: è un'aggiunta o un errore?
- **Interlineo**, **tratti in altro inchiostro**, **attribuzione incerta** (confidenza < 0,15), **segmento troppo piccolo**.

## 8. Confronto fra carte

Le carte di un lotto condividono gli identificativi di inchiostri e mani, perché il raggruppamento avviene su tutto il lotto. Il confronto ne trae tre letture.

- **Profili.** Per ogni carta: quota di pixel per inchiostro (dopo l'assegnazione per tratto), quota di inchiostro per mano, righe, cambi, segnalazioni.
- **Grafie fra carte.** L'unità di confronto è la coppia «carta · mano» con almeno due righe. Per due unità A e B, con le distanze calcolate nello spazio normalizzato dei descrittori (§ 6):

  R(A, B) = D̄(A, B) / √( D̄(A, A) · D̄(B, B) )

  dove D̄(A, B) è la distanza media fra le righe di A e quelle di B, e D̄(A, A) la distanza media fra righe distinte di A. È un rapporto di distanze del tipo usato nei test a due campioni basati sulla distanza. R ≈ 1 significa che le righe delle due unità si mescolano come righe della stessa unità; R > 1 che si separano. Sulle prove sintetiche la stessa mano su carte diverse dà R ≈ 0,9–1,0, mani diverse R ≈ 2,3. Le soglie 1,15 e 1,4 sono indicative. Si segnalano le coppie in cui R contraddice le etichette: stessa mano ma R alto (una deriva della grafia, o due mani simili raggruppate insieme), mani diverse ma R basso (una mano spezzata in due dal clustering).
- **Inchiostri fra carte.** Per ogni carta e ogni inchiostro: colore CIELAB del tratto a pieno carico, ΔE2000 dal colore medio del lotto, scarto della firma OD dal centro del gruppo. La soglia di 5 ΔE segnala uno scarto visibile. Il confronto ha senso solo fra immagini della stessa campagna fotografica.

## 9. Riproducibilità

`analisi.json` registra i parametri completi, il seme casuale, le versioni di Python e delle librerie, e lo **SHA-256 di ogni immagine**: a parità di immagini, parametri e versioni il risultato è identico. I parametri si fissano in un file TOML, che può essere versionato accanto ai dati.

## Riferimenti

- Arandjelović, R., Zisserman, A. (2012). Three things everyone should know to improve object retrieval. *CVPR*.
- Bulacu, M., Schomaker, L. (2007). Text-independent writer identification and verification using textural and allographic features. *IEEE TPAMI* 29(4).
- Christlein, V., Bernecker, D., Hönig, F., Maier, A., Angelopoulou, E. (2017). Writer identification using GMM supervectors and exemplar-SVMs. *Pattern Recognition* 63.
- Christlein, V., Gropp, M., Fiel, S., Maier, A. (2017). Unsupervised feature learning for writer identification and writer retrieval. *ICDAR*. [arXiv:1705.09369](https://arxiv.org/abs/1705.09369)
- Evangelidis, G. D., Psarakis, E. Z. (2008). Parametric image alignment using enhanced correlation coefficient maximization. *IEEE TPAMI* 30(10).
- Jégou, H., Douze, M., Schmid, C., Pérez, P. (2010). Aggregating local descriptors into a compact image representation. *CVPR*.
- Ruifrok, A. C., Johnston, D. A. (2001). Quantification of histochemical staining by color deconvolution. *Analytical and Quantitative Cytology and Histology* 23(4).
- Sauvola, J., Pietikäinen, M. (2000). Adaptive document image binarization. *Pattern Recognition* 33(2).
