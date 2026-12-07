# Stato dell'arte e scelte di progetto

Ricognizione condotta a dicembre 2026 su letteratura e repository open source, per decidere che cosa adottare, che cosa integrare e che cosa lasciare fuori.

## Indice

- [Identificazione degli scriventi](#identificazione-degli-scriventi)
- [Distinzione degli inchiostri](#distinzione-degli-inchiostri)
- [Segmentazione e binarizzazione](#segmentazione-e-binarizzazione)
- [Che cosa ne deriva per manink](#che-cosa-ne-deriva-per-manink)
- [Fonti](#fonti)

## Identificazione degli scriventi

- **Descrittori classici.** Hinge e famiglie affini restano in uso sui manoscritti storici, anche combinati con altri descrittori (oBIF) e con misure di distanza dedicate ([De Gruyter 2023](https://www.degruyterbrill.com/document/doi/10.1515/jisys-2022-0244/html?lang=de)). Il motivo è dichiarato in letteratura: le collezioni storiche di solito non hanno abbastanza dati per addestrare reti profonde.
- **RootSIFT + codifica (GMM supervector / VLAD).** È la linea di Christlein e colleghi a Erlangen: RootSIFT densi sui contorni, codifica, Exemplar-SVM ([Pattern Recognition 2017](https://eld.bl.uk/catalog/100101324069_0x000001); [gruppo FAU](https://www5.cs.fau.de/en/research/groups/computer-vision/writer-identification/)). Il codice pubblicato per l'apprendimento non supervisionato ([VChristlein/icdar17code](https://github.com/VChristlein/icdar17code)) è dichiaratamente parziale e senza garanzie.
- **Benchmark storico.** La competizione ICDAR 2017 Historical-WI usa 3600 pagine dal XIII al XX secolo ([Fiel et al. 2017](https://repositum.tuwien.at/bitstream/20.500.12708/883/2/Fiel%20Stefan%20-%202017%20-%20ICDAR2017%20Competition%20on%20Historical%20Document%20Writer...pdf)).
- **Apprendimento non supervisionato e profondo.** Christlein et al. apprendono descrittori con una CNN senza etichette ([arXiv:1705.09369](https://arxiv.org/abs/1705.09369)). Peer, Kleber e Sablatnig combinano NetRVLAD e un riordino basato su grafi; il codice ufficiale è [marco-peer/icdar23](https://github.com/marco-peer/icdar23) ([arXiv:2305.05358](https://arxiv.org/abs/2305.05358v2)). Seguono il pre-addestramento auto-supervisionato SAGHOG ([arXiv:2404.17221](https://arxiv.org/html/2404.17221v1)), i Vision Transformer ([MDPI 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12194343/)) e un'analisi dei fattori che contano nei sistemi end-to-end ([arXiv:2510.18671](https://arxiv.org/html/2510.18671v1)).
- **Manoscritti medievali.** Lastilla et al. applicano il pre-addestramento auto-supervisionato a 24 manoscritti della Biblioteca Apostolica Vaticana; il codice è [L9L4/HI-SSL](https://github.com/L9L4/HI-SSL) ([post-print](https://iris.uniroma1.it/retrieve/e383532e-40e5-15e8-e053-a505fe0a3de9/Lastilla_Post-print_Self-supervised_2022.pdf)).

## Distinzione degli inchiostri

- **RGB contro iperspettrale.** Gli studi concordano: due inchiostri possono apparire identici a occhio e avere firme spettrali diverse (metamerismo), e in RGB restano indistinguibili. L'imaging iperspettrale porta più informazione ([Oslo, Eurographics](https://diglib.eg.org/bitstreams/f63f9fdd-8e33-417c-a9dc-24e57be5dcaa/download); [UWA](https://research-repository.uwa.edu.au/en/publications/hyperspectral-imaging-for-ink-mismatch-detection/)).
- **Il caso dei neri e l'illuminazione.** L'RGB è giudicato insufficiente in particolare per i neri, e un'illuminazione non uniforme sbilancia il clustering verso l'intensità della luce invece del colore dell'inchiostro ([Springer](https://link.springer.com/content/pdf/10.1007%2F978-3-319-05167-3_12.pdf)).
- **Clustering.** Sui cubi iperspettrali si usa il k-means sui soli pixel d'inchiostro, conservando la disposizione spaziale ([arXiv:2206.05539](https://arxiv.org/abs/2206.05539v1)). Per classificare inchiostri ferrogallici e non ferrogallici in dati iperspettrali, i modelli profondi raggiungono circa il 98% di F1, seguiti dalle SVM ([Granada 2025](https://pubmed.ncbi.nlm.nih.gov/40049019/)).
- **Strumenti RGB per l'editore.** Esistono approcci che leggono l'RGB per pixel dopo aver tolto il fondo, e che avvertono che il colore di un ferrogallico maturo non basta a datare ([ItalianOpera](https://www.italianopera.org/en/research/chromatic-triplet-analysis-inks/)); altri trattano ogni pixel come vettore RGB per rendere visibili differenze sottili ([AAFS 2018](https://www.aafs.org/sites/default/files/media/documents/AAFS-2018-J18.pdf)).
- **Codice.** La ricognizione non ha trovato repository open source maturi e riusabili per la distinzione degli inchiostri su manoscritti.

## Segmentazione e binarizzazione

- **Kraken / eScriptorium.** Sono lo standard aperto per la segmentazione in righe dei manoscritti: linee di base, regioni, esportazione PAGE XML, ALTO e TEI ([kraken.re](https://kraken.re/7.1/user_guide/training_segmentation.html); [mittagessen/kraken](https://github.com/mittagessen/kraken)). Comando base: `kraken -i pagina.jpg seg.json segment -bl` (le opzioni possono variare fra versioni).
- **Δoxa / doxapy.** Libreria CC0 di binarizzazione locale adattiva: Sauvola, Wolf, NICK (pensato per documenti antichi), Su (immagini di documenti storici) e altri ([PyPI](https://pypi.org/project/doxapy); [brandonmpetty/Doxa](https://github.com/brandonmpetty/Doxa)).

## Che cosa ne deriva per manink

| esito della ricognizione | scelta |
|---|---|
| Collezioni piccole: i metodi profondi richiedono dati che non ci sono | descrittori classici e interpretabili (hinge, VLAD su RootSIFT, scalari), vocabolario appreso sul lotto senza etichette |
| Il codice di riferimento per l'identificazione degli scriventi è parziale o di ricerca | implementazione propria e testata della pipeline RootSIFT → PCA → VLAD |
| L'illuminazione non uniforme falsa il clustering dei colori | normalizzazione *flat-field* rispetto alla carta prima di ogni analisi del colore |
| L'RGB non distingue gli inchiostri metamerici | firma generalizzata a N bande; UV/IR facoltative con registrazione automatica; limite dichiarato |
| La segmentazione in righe è il punto debole degli strumenti generici | lettura di PAGE XML / ALTO da Kraken, eScriptorium, Transkribus |
| Binarizzazioni specifiche per documenti storici già pronte | doxapy come dipendenza facoltativa (Wolf, NICK, Su) |
| Nessuno strumento dà proposte verificabili pronte per l'edizione | uscite per l'editore: CSV con colonne di decisione, TEI con facsimile e candidati, rapporto HTML, valutazione su verità di base |

**Estensioni possibili.** Per collezioni ampie, con migliaia di pagine, si può sostituire il blocco VLAD con descrittori appresi ([marco-peer/icdar23](https://github.com/marco-peer/icdar23), [L9L4/HI-SSL](https://github.com/L9L4/HI-SSL)). Il resto della pipeline (righe, inchiostri, uscite, valutazione) resta invariato.

## Fonti

Le fonti sono indicate in linea; elenco riassuntivo:
[De Gruyter 2023](https://www.degruyterbrill.com/document/doi/10.1515/jisys-2022-0244/html?lang=de) ·
[Fiel et al. 2017](https://repositum.tuwien.at/bitstream/20.500.12708/883/2/Fiel%20Stefan%20-%202017%20-%20ICDAR2017%20Competition%20on%20Historical%20Document%20Writer...pdf) ·
[arXiv:1705.09369](https://arxiv.org/abs/1705.09369) ·
[MDPI 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12194343/) ·
[arXiv:2510.18671](https://arxiv.org/html/2510.18671v1) ·
[VChristlein/icdar17code](https://github.com/VChristlein/icdar17code) ·
[Pattern Recognition 2017](https://eld.bl.uk/catalog/100101324069_0x000001) ·
[FAU](https://www5.cs.fau.de/en/research/groups/computer-vision/writer-identification/) ·
[marco-peer/icdar23](https://github.com/marco-peer/icdar23) ·
[arXiv:2305.05358](https://arxiv.org/abs/2305.05358v2) ·
[arXiv:2404.17221](https://arxiv.org/html/2404.17221v1) ·
[L9L4/HI-SSL](https://iris.uniroma1.it/retrieve/e383532e-40e5-15e8-e053-a505fe0a3de9/Lastilla_Post-print_Self-supervised_2022.pdf) ·
[Oslo](https://diglib.eg.org/bitstreams/f63f9fdd-8e33-417c-a9dc-24e57be5dcaa/download) ·
[Granada 2025](https://pubmed.ncbi.nlm.nih.gov/40049019/) ·
[arXiv:2206.05539](https://arxiv.org/abs/2206.05539v1) ·
[UWA](https://research-repository.uwa.edu.au/en/publications/hyperspectral-imaging-for-ink-mismatch-detection/) ·
[Springer](https://link.springer.com/content/pdf/10.1007%2F978-3-319-05167-3_12.pdf) ·
[AAFS 2018](https://www.aafs.org/sites/default/files/media/documents/AAFS-2018-J18.pdf) ·
[ItalianOpera](https://www.italianopera.org/en/research/chromatic-triplet-analysis-inks/) ·
[Kraken](https://kraken.re/7.1/user_guide/training_segmentation.html) ·
[doxapy](https://pypi.org/project/doxapy)
