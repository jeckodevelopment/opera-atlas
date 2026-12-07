# Recupero iconografico delle opere

Il workflow **Refresh Atlas work artwork** è indipendente dalla scansione delle recite: parte due volte al giorno (05:37 e 17:37 UTC), manualmente, su modifiche al registro e dopo i publisher delle recite conclusi con successo. Opera sull'ultimo main, con gruppo di concorrenza proprio. Il push è non forzato; un conflitto sui dati canonici rinvia la pubblicazione, senza sovrascrivere main né dichiarare riuscita una pubblicazione differita.

Il publisher privilegia le immagini storiche verificate, poi le fonti ufficiali approvate. Il rinvio è per coppia ID opera / URL, non per solo URL: una pagina di stagione che presenta più opere non può impedire il tentativo dell'altra opera. Mantiene i motivi dell'ultimo tentativo e le date di retry; un refresh offline non azzera l'ultima diagnostica di rete. Il report distingue tutte le tipologie di immagini e le opere ancora mancanti.

La ricerca Commons usa titolo e cognome del compositore e produce soltanto lead in `data/work-artwork-review.json`: corrispondenza e licenza richiedono verifica; nessuna immagine non verificata entra automaticamente nel catalogo. I workflow esistenti dell'indice integrazioni e della libreria media ascoltano il nuovo workflow; la preparazione media continua a verificare disponibilità e decodifica delle immagini autorizzate.

## Recupero del 7 dicembre 2026

- oa-w-000152 — La fille du régiment: [litografia del 1840](https://commons.wikimedia.org/wiki/File:La_Fille_du_r%C3%A9giment.png), Bibliothèque nationale de France, pubblico dominio.
- oa-w-000153 — Poliuto: [frontespizio del libretto del 1848](https://commons.wikimedia.org/wiki/File:Gaetano_Donizetti_-_Poliuto_-_titlepage_of_the_libretto_-_Naples_1848.png), pubblico dominio.
- Figlie di maggio, La piccola Cubana e Pimpinone restano in coda finché non è disponibile un documento riferito esattamente all'opera e con provenienza verificata. Per Pimpinone distinguere rigorosamente la composizione di Albinoni da quella di Telemann; la pagina di Roma riguarda due titoli distinti.

Non sono previsti placeholder inventati. La copertura del feed non equivale alla disponibilità effettiva di tutti i file sul sito: verificare anche la pipeline di media e il deployment.

## Verifica

```sh
python -m unittest tests.test_work_posters tests.test_work_artwork_recovery -v
python -m scripts.publish_work_posters --check
```

## 7 dicembre 2026 — Figlie di maggio

Su indicazione editoriale, in assenza di una locandina o foto di scena con diritti verificati, la scheda usa un documento d'archivio pertinente al soggetto: il bando del 19 agosto 1918 per l'assunzione di 100 sigaraie della Manifattura Tabacchi di Cagliari, Archivio di Stato di Cagliari, Fondo Manifattura Tabacchi (SAN IMG-00001416). Il [teatro conferma](https://www.liricocagliari.it/figlie-di-maggio-unopera-lirica-per-cagliari-e-per-tutta-la-sardegna/) che le sigaraie della Manifattura sono protagoniste dei moti del 1906 rappresentati nell'opera. Il [documento](https://commons.wikimedia.org/wiki/File:Manifattura_dei_tabacchi_di_Cagliari,_bando_di_concorso_per_l%27assunzione_di_100_sigaraie,_19_agosto_1918_-_san_dl_SAN_IMG-00001416.jpg) è contrassegnato Public Domain Mark 1.0; la data del bando è distinta dalla data dei moti. L'attribuzione e il testo alternativo esplicitano che non è la locandina né una fotografia della produzione. Il materiale autentico della produzione, una volta verificato, potrà sostituirlo con una revisione editoriale. La copertura del manifest sale di una unità; disponibilità sul sito da verificare separatamente. La ricerca delle altre copertine continua nella #1039.

## Completamento copertine residue — 7 dicembre 2026

- **La piccola Cubana (oa-w-000151)**: [cartolina storica di circa 1920](https://commons.wikimedia.org/wiki/File:Habana_-_Centro_Gallego_y_Teatro_Nacional.jpg), Harris Brothers, Havana, n. 4019, PD-Cuba. La [Fondazione Hans Werner Henze](https://www.hans-werner-henze-stiftung.de/en/hans-werner-henze/list-of-works/detail/la-piccola-cubana) colloca la vicenda nel mondo del varietà cubano, con episodi nel 1906–1927. È una immagine di contesto, non la protagonista, il Teatro Alhambra o una foto dell'allestimento. L'immagine specifica di scena potrà sostituirla dopo verifica dei diritti.
- **Pimpinone (oa-w-000154)**: [inizio del primo intermezzo del libretto veneziano del 1708](https://loc.getarchive.net/media/pimpinone-libretto-libretto-italian-dfbcb4), Library of Congress, Music Division, Albert Schatz Collection; riproduzione GetArchive in pubblico dominio. La pagina è stata controllata visivamente, il catalogo identifica Albinoni e Pariati. Il frontespizio dell'edizione parmense del 1724 è stato individuato alla pagina 73 del [PDF storico Commons](https://commons.wikimedia.org/wiki/File:Il_Venceslao%3B_dramma_eroico_per_musica%2C_da_rappresentarsi_in_Parma_nel_Teatro_di_Corte%2C_nella_primavera_dell%27anno_MDCCXXIV_%28IA_ilvenceslaodramm00cape%29.pdf), ma il relativo URL raster non è stato verificato raggiungibile: si usa quindi la pagina del 1708 effettivamente aperta. Non è il Pimpinone di Telemann. L'immagine è ammessa solo mediante pin esatto con titolo e compositore; il tipo tecnico `official_original_work_artwork` include già riproduzioni archivistiche di altre opere.

Il manifest proposto ha 154 ID con copertina su 154, nessun ID mancante. Il controllo della pubblicazione e della disponibilità dei file sul sito è distinto dalla copertura del manifest. Per nuove opere senza immagine specifica è ammesso un documento di contesto autentico, con didascalia esplicita, senza falsare identità o diritti. La ricerca automatica resta review-only per i candidati non verificati.
