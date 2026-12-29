# Changelog

Le modifiche significative sono registrate qui secondo Semantic Versioning. Le revisioni dei dati, le nuove recite e la normale acquisizione non costituiscono da sole una nuova versione del software.

## Unreleased — preparazione 1.0.0

### Funzionalità consolidate
- Catalogo nazionale di opere, produzioni, recite, compositori, sedi, organizzatori e festival; identità canoniche, deduplicazione e provenienza.
- Pipeline automatica di acquisizione controllata, riconciliazione, checkpoint e pubblicazione verificata.
- Portale statico con ricerca, filtri, elenco/calendario e pagine canoniche; ricerca geografica facoltativa.
- Osservatorio pubblico ed Esplora con motore statistico condiviso, metodologia, filtri ed export CSV/PDF.
- Feed statici versionati, integrazione Joomla, media verificati e deployment frontend indipendente dai dati.
- Diagnostica delle fonti e degli esiti di pubblicazione.

### Interfaccia
- Uniformati i titoli di sezione della homepage al serif regolare del marchio; il riepilogo distingue opere e rappresentazioni senza ripetere «vicino a te» (#1059).
- Le intestazioni di Atlas adottano la firma editoriale approvata: marchio Opera+ ufficiale, sottile separatore oro e scritta Atlas in avorio (#1057).

### Privacy e trasparenza
- Aggiornata l'informativa e il verbale privacy/cookie dopo la localizzazione dei media: immagini locali e richieste residue, feed pubblici e Google Maps, dati biografici, hosting e criteri di conservazione; verifiche contrattuali e di rete esplicitamente ancora aperte (#1079).

### Correzioni
- Vicenza: il credito d’autore del post WordPress non è più confuso con il compositore della produzione. Verificate le pagine autentiche del Filosofo di campagna e del Barbiere di Siviglia, con attribuzioni Galuppi/Rossini e date invariate.
- Vicenza in Lirica riconosce le nuove opere a Villa Pisani Bonetti (Lonigo) senza attribuirle al Teatro Olimpico; Cagliari distingue recite esplicitamente datate di nuove stagioni dalla brochure storica; Rosmini legge l’anno della nuova stagione dall’intestazione. Il Centro operativo separa gli scenari automatici documentati, le prove parziali e i cartelloni osservati, senza trasformare la mancanza di un test in un errore tecnico della fonte.
- Festival Puccini: nuove stagioni e nuove produzioni si scoprono dalle vere schede opera, con autore, sede e singole recite dichiarati nel dettaglio; eliminati i vincoli sul repertorio futuro, preservata la riconciliazione del Trittico 2027. OperaLombardia: le prime date di una nuova stagione e le opere ancora sconosciute vengono raccolte per verifica, senza soglia fissa di 30 recite né riuso involontario delle produzioni storiche.
- Spoleto: anche Teatro Nuovo è monitorato dalla fonte permanente TLS con repertorio dinamico, separato da Caio Melisso e dai tour regionali. Lecce: le nuove stagioni provinciali attribuiscono ogni recita alla sede dichiarata, Politeama Greco oppure Apollo, senza default impliciti; la copertura di fonte futura è visibile nella diagnostica per otto sorgenti prima non associate.
- Messina: discovery strutturale delle schede ufficiali anche per nuove opere aggiunte alla stagione corrente, supporto a una prima produzione della prossima stagione e raccolta dei crediti non ancora in catalogo. Pesaro: attribuzione di autore e sede dalla scheda per nuove produzioni. Gregorianum: acquisizione di nuove opere esplicitamente classificate e accreditate, non ancora nel registro.
- Lucca, Piacenza, Reggio Emilia, Catania e Trieste: i dettagli con recite esplicitamente datate non sono più limitati alla stagione 2026/27. Per Lucca e Piacenza la scoperta anticipata può acquisire una singola nuova produzione verificata, senza sostituire prematuramente il cartellone precedente. Le attribuzioni storiche di Catania non valgono per stagioni future.
- Vicenza in Lirica e Sabbioneta: le schede ufficiali riconoscono anche opere e autori nuovi, mediante crediti espliciti anziché elenchi di compositori ammessi; test di discovery e raccolta su una stagione futura sintetica, senza cambiare il catalogo storico.
- Sabbioneta: il collector usa esclusivamente il parser ufficiale per titolo, compositore, sede e orario locale; escluse le due schede non operistiche Edipo e Sipario all’Organo per Santa Cecilia dopo verifica del programma (#685).
- La scansione può validare l'HTML restituito con HTTP 202; l'esito resta subordinato alla verifica strutturale dell'estrattore ufficiale (#679).
- La diagnostica degli indici conserva il codice HTTP osservato e distingue accesso negato e limitazione di frequenza, senza registrare contenuti remoti (#679).
- Ripristinata la discovery ufficiale del Teatro Grande di Brescia sul calendario stagione; estrazione limitata alle schede `opera`, con deduplicazione delle date ed esclusione di concerti ed eventi didattici (#679).
- Audit Teatro Regio di Torino: 13 recite storiche del 2026 recuperate (8 ordinarie di Tosca e 5 anteprime con biglietteria Under 30); verifica di 102 appuntamenti da fonti ufficiali e correzione del preflight offline dei workflow mirati (#679, #685).
- Riconciliazione dei quattro dittici storici Cavalleria rusticana / Pagliacci (Torino, Como, Cremona, Pavia): 30 righe individuali sostituite da 15 recite di programma, con alias permanenti, gruppi condivisi e protezione dalla reimportazione (#679, #685).
- Audit OperaLombardia: recuperati otto orari ufficiali per Como e Cremona senza modificare gli ID; documentata la riconciliazione ancora necessaria dei dittici storici di Como, Cremona e Pavia (#679, #685).
- Recupero delle due recite di Pimpinone al Ridotto di Rovigo e della recita pubblica del dittico The Telephone / Trouble in Tahiti tramite decisione editoriale circoscritta, con fonti regionali e dell'orchestra, senza duplicare biglietti o includere sessioni scolastiche (#679, #685, #178).
- Audit Rovigo, Brescia, Taormina: registrate le tre recite pubbliche ancora da acquisire a Rovigo con fonti regionali e dell'orchestra; verificati quattro orari mancanti di Brescia senza duplicare le recite; normalizzata la sede abbreviata del Teatro Comunale di Bologna nelle evidenze storiche (#679, #685).
- Corretta la diagnostica recite per sedi omonime: ID canonici, alias circoscritti alla città, risoluzione delle evidenze tramite connettore e separazione delle identità non risolte (#679, #685).
- Ripristinata la dipendenza Pillow nel workflow di riconciliazione Petruzzelli prima della suite; estesa la protezione di regressione ai workflow mirati di Bari, Roma e Reggio (#679, #685).
- Formalizzati i due ambiti di acquisizione della stessa anteprima Donizetti: il connettore padre mantiene il rollover verificato, mentre le identità figlie non possono esistere senza collegamento esplicito alla fonte padre approvata. Nessuna nuova eccezione generica per fonti annuali.
- Donizetti Opera 2027: acquisizione delle tre produzioni e nove recite dall'anteprima ufficiale, anche senza collegamenti a schede individuali; identità, teatri e storia verificati separatamente, senza inventare URL o duplicare opere (#679, #685, #178).
- Ripristinata la dipendenza Pillow nel refresh delle fonti, necessaria alla validazione canonica durante il salvataggio concorrente dei checkpoint (#679).
- Festival Puccini: acquisizione del Trittico come programma composito con tre opere e due sole serate, dopo verifica concordante del programma italiano e della biglietteria; nessuna duplicazione dei componenti (#679, #685).
- Festival Puccini: supportato il nuovo cartellone 2027 e individuata la biglietteria ufficiale come candidato distinto per le due recite della Rondine, concordanti con il nuovo programma. Il Trittico resta da riconciliare come programma unico, non come recite autonome dei componenti (#679, #685).
- Trieste: riconosciuta la riduzione in un atto di Hänsel und Gretel, con sede Sala Victor de Sabata e 13 orari corroborati in due calendari ufficiali; mantenuti identità canonica, titolo di produzione e versione, senza duplicare le recite nella stessa giornata (#685, #178).
- Allineato il test delle immagini per opere omonime al contratto con copertine facoltative: ogni ID canonico deve essere presente nel feed oppure esplicitamente registrato tra quelli senza copertina (#685).
- Separata la pubblicazione di recite e schede editoriali verificate dalla disponibilità delle copertine; le immagini mancanti restano in diagnostica e non vengono sostituite da arte fittizia. Conservati tutti i controlli di identità, fonte, date e storia (#685, #178).
- Roma: separazione delle due serate del programma Henze 100; acquisizione delle recite della versione cameristica La piccola Cubana senza attribuire al catalogo operistico il recital El Cimarrón. Cagliari: riconciliazione dell'esatto evento di balletto Lo schiaccianoci (#685).
- Cagliari: discovery del cartellone straordinario e verifica puntuale delle date di Figlie di maggio; riconciliazione delle schede 2026 tramite archivio ufficiale, senza duplicare le recite (#685, #178).
- Ripristinate le dipendenze dei workflow mirati di Roma e Reggio; esclusa dal conteggio la prova generale Under 25 del Figaro a Cosenza e riconciliati tre eventi non operistici di Parma e Venezia (#685, #679).
- Ammissibilità delle recite indipendente dalla presenza nel cartellone: le assenze dagli indici non chiudono la revisione; le date ufficiali prevalgono sulla stagione di scoperta (#685).

### Decisioni di perimetro
- Mappa Leaflet/OSM esclusa dalla 1.0.0 (#8); restano ricerca geografica e indicazioni esterne.
- Riconciliazione dei requisiti originari: #1010, #1011, #1013, #1014; tutte le issue originarie chiuse (9 completed, 1 not planned); evoluzione dell'orchestrazione separata in #738.

### Prima del rilascio
- Completare #1015 e il dossier [RELEASE_READINESS](docs/RELEASE_READINESS.md) e approvare i collaudi ancora pendenti.
- Verificare che il commit candidato corrisponda alle evidenze e alle note di rilascio.
- Solo dopo approvazione esplicita, promuovere questa sezione a 1.0.0 con data effettiva e riferimento immutabile al commit/tag.

Non è stata pubblicata una release 1.0.0 con l'introduzione di questo changelog. La cronologia precedente è consultabile nelle PR e nella cronologia Git; non si attribuiscono versioni retroattive senza evidenze.
