# Opera+ Atlas — interfaccia approvata (20/11/2026)

## Finalità
Guida nazionale agli spettacoli operistici: identificare una rappresentazione, scegliere teatro e data, aprire la fonte/biglietteria ufficiale. Non è un'enciclopedia, un corso o una piattaforma di streaming. Le schede opera prevedono solo un'introduzione/sinossi brevissima.

## Decisioni di prodotto approvate
- Homepage: ricerca spettacoli → produzioni vicino a te → prossimi festival → esplora opere → teatri.
- Menu: Spettacoli, Opere, Teatri, Festival; su mobile barra inferiore persistente e intestazione compatta.
- Ricerca di riferimento: Torino, entro 100 km, prossimi 30 giorni, vista elenco raggruppata per produzione, ordinamento per prima data utile.
- Modalità alternative: calendario per singola replica e mappa delle sedi.
- Identità visiva: logo ufficiale Opera+ Atlas, nero/bianco/oro, avorio discreto.
- Modello: opera → produzione/allestimento → rappresentazioni; sede fisica distinta da soggetto organizzatore. Gestire festival, coproduzioni, circuiti e tournée senza duplicare l'opera o l'allestimento.
- Link alle fonti ufficiali e biglietterie solo quando verificati. Se l'orario manca, visualizzare «Orario da confermare».

## Stato di questa iterazione
Implementati nella UI statica: navigazione a quattro voci desktop/mobile, struttura della homepage con sezioni di scoperta, raggruppamento per produzione predefinito, periodo iniziale di 30 giorni e link a opere e teatri realmente presenti nel feed. Il calendario e la mappa non sono ancora realizzati.

**Limitazione esplicita:** il filtro «Torino» in questa iterazione è una ricerca per città esatta, **non** per raggio di 100 km. Non visualizzare distanze inesistenti né pretendere copertura geografica verificata. Il raggio richiede coordinate validate per i luoghi e un filtro geospaziale, così come l'eventuale localizzazione autorizzata. L'assenza di eventi nei risultati non prova l'assenza di programmazione nell'area.

Le sezioni festival sono attualmente vuote senza manifestazioni/edizioni validate nel feed. Le immagini e il logo grafico vanno incorporati solo da asset autorizzati; il marchio attuale resta testuale finché il logo approvato non sia integrato negli asset pubblicabili.

## Collaudi da effettuare prima del merge/deploy
1. Con dataset reale: vista iniziale raggruppata per produzione, Torino, 30 giorni e ordine cronologico; non duplicare le repliche.
2. Svuotare la città e vedere risultati nazionali; modificare città e periodo; «Azzera filtri» ripristina Torino e 30 giorni.
3. I link di «Opere» e «Teatri» risolvono gli URL canonici derivati dal feed, non titoli inventati.
4. Desktop: quattro collegamenti nella testata. Mobile: quattro voci nella barra inferiore, nessun contenuto coperto, supporto tastiera/screen reader.
5. Conservare «Orario da confermare» quando starts_at è null; link esterni esclusivamente HTTPS.
6. Fallback del catalogo remoto esplicitamente segnalato; assenza rete o feed non valido non crea rappresentazioni.
7. Nessuna azione GitHub Actions sul repository jeckodevsite per test; soltanto workflow di deploy SFTP dopo il merge.

## Interventi successivi (non dichiarati completati)
Geocodifica affidabile delle sedi e ricerca entro 100 km; viste calendario e mappa; feed festival con edizioni; effettivo logo approvato; controllo accessibilità e screenshot mobile/desktop; eventuale gestione preferenze locale e sinossi editoriali brevi validate.

## Iterazione di interfaccia completa — 20 novembre 2026

Implementati nel frontend statico:
- Homepage conforme all'ordine approvato: ricerca, produzioni vicino a te, prossimi festival, opere, teatri.
- Ricerca iniziale Torino, raggio 100 km, 30 giorni, ordinamento cronologico, schede raggruppate per produzione. Filtri avanzati richiudibili e possibilità di visualizzare tutta Italia.
- Vista calendario mensile con repliche individuali e vista mappa geografica **schematica** delle città con produzioni verificate. Nessun servizio di mappe a pagamento, nessun dato o contatore inventato.
- Distanze calcolate in linea d'aria su coordinate indicative dei **centri delle quattordici città attualmente censite**; non sono distanze teatro-teatro né stradali. Se una città futura è priva di coordinate, non viene inclusa nei risultati entro un raggio finché non viene registrata la sua posizione. L'opzione «Tutta Italia» include tutti gli eventi.
- Localizzazione solo su richiesta esplicita: la posizione dell'utente viene convertita nella città censita più vicina, solo entro 80 km, e non è memorizzata.
- Directory dedicate Opere, Teatri, Festival; una breve sinossi originale per le opere note; schede produzione con date future e link alle fonti ufficiali per ogni replica.
- Indice festival editoriale in \`public/catalog/v2/festival-index.json\`, letto da GitHub indipendentemente dal deploy SFTP. Una manifestazione con programmazione futura viene mostrata solo se associata a ID di produzioni già presenti nel feed verificato. Le fonti censite senza date non diventano eventi.
- Barra inferiore mobile, quattro destinazioni principali e test di compatibilità statica più verifica della sintassi JavaScript.

**Limitazioni ancora presenti:** la vista mappa è una rappresentazione schematica per località e non un servizio cartografico stradale; i punti non sono coordinate geocodificate delle singole sedi. Il catalogo nazionale e il programma dei festival non sono ancora completi. La pagina Teatro non può mostrare indirizzo o accessibilità finché non sono presenti nell'export. Non è stata verificata visivamente la resa in un browser reale o su dispositivo mobile. Il logo raster fornito dall'utente resta da includere come asset effettivo; il marchio nell'header è testuale, coerente nella palette ma non sostituisce il logo originale.

### Comportamenti da collaudare
1. Torino, 100 km, 30 giorni e vista elenco di default; nessuna recita fuori intervallo.
2. Raggio 25/50/100/200 km, oppure tutta Italia; etichetta distanza solo quando calcolabile per i centri cittadini.
3. Cambio intervallo, ricerca testuale e filtri avanzati; reset della ricerca.
4. Calendario: singole date corrette, navigazione mesi e link produzione; mappa: pin e link corrispondenti alle città del filtro.
5. Geolocalizzazione negata e accettata (solo dopo azione utente); nessuna necessità di permesso per la ricerca manuale.
6. Festival con/senza staging verificati, assenza di recite inventate, feed disponibile senza nuovo SFTP.
7. Opera → produzione → teatro e link alle fonti con orari sconosciuti conservati.
8. Mobile: bottom navigation senza sovrapposizioni, focus/tastiera e layout di filtri e calendario.
9. Sintassi dei JS, test Python, integrità della build JSON e verifica statica delle sorgenti.

### Pubblicazione e responsabilità
Test, script, controlli e feed esclusivamente nel repository \`opera-atlas\`. L'unico ruolo di \`jeckodevsite\` è il workflow SFTP per HTML, CSS, JS e asset quando necessario. Nessuna modifica ai JSON richiede rilascio del frontend.

### Coproduzioni OperaLombardia 2026/27
Il registro di gruppo unisce, senza confondere le diverse opere, le sei produzioni condivise di L'italiana in Algeri, Turandot, Death in Venice, Cavalleria rusticana, Pagliacci e Un ballo in maschera. Il teatro di Torino rimane distinto dalle coproduzioni del circuito. Il feed canonico attuale comprende 208 recite e 14 teatri; le date senza ora restano esplicitamente non confermate.

## Rifinitura editoriale e fotografica — 20 novembre 2026

Le card non sono più elenchi tecnici privi di immagini: i cataloghi mostrano fotografie illustrative con attribuzione documentata in `site/credits.html` e componenti visivi condivisi da `site/image-client.js`. Per le immagini le fonti e le licenze sono verificate su Wikimedia Commons; foto storiche e documentarie **non** sono spacciate per immagini delle produzioni attualmente in vendita. Non vengono copiate le immagini temporanee delle demo senza autorizzazione.

Layout approvato: 3 colonne per la vista elenco delle produzioni, 4 per le directory su desktop; riduzione responsiva fino a 2 colonne su mobile, con fallback a 1 solo su schermi molto stretti. Homepage con fotografia editoriale e cataloghi di scoperta illustrati.

Copy destinato ai visitatori e non agli operatori: eliminati ripetitivi avvisi di audit e disponibilità dai cataloghi, rimossi i collegamenti «Fonte ufficiale» dalle card, conservate le verifiche nel backend e i link dell'organizzatore soltanto in fondo alle **schede di dettaglio** sotto «Programma e biglietti». Festival con etichette semplici, non tecniche. Permangono messaggi di errore essenziali se il catalogo non viene caricato e l'avvertenza sulle distanze stimate.

Verificare: il correttissimo comportamento delle card a 3/4/2 colonne, il caricamento delle immagini (con fallback cromatico), l'accessibilità delle fotografie, i link dei crediti e l'effettiva assenza di collegamenti esterni ufficiali nelle viste catalogo. Il publisher SFTP di jeckodevsite deve includere i nuovi asset `credits.html` e `image-client.js`, senza aggiungere logica o test applicativi.

## Recupero catalogo, presentazione dei teatri e link — 20 novembre 2026

Il catalogo principale continua a essere aggiornato dal repository GitHub, con manifest v2 verificato tramite SHA-256. Il client ora verifica nell'ordine l'endpoint raw GitHub, il mirror del repository su jsDelivr e, in caso di mancata raggiungibilità di entrambi, la copia locale statica (esplicitamente identificata come copia di riserva). Sono presenti test funzionali Node senza rete che simulano tutti e tre gli scenari. Le immagini editoriali sono facoltative: l'assenza di `image-client.js` o un errore fotografico non deve più far fallire la lista né essere interpretato come errore del feed.

Le 14 schede Teatro riportano un breve testo introduttivo e indirizzo verificato in `site/theatre-profiles.json`, accompagnato da «Come arrivare» e programma futuro dal feed. I siti dei teatri vengono elencati soltanto alla fine della scheda, in una sezione dedicata e con etichette pertinenti. Le pagine generali delle opere rimandano alle produzioni interne senza elencare decine di link esterni ripetitivi; quelle delle produzioni riportano link deduplicati e contestualizzati alla rappresentazione. Le schede restano prive di contenuti didattici.

Fonti per gli indirizzi: pagine contatti/biglietteria dei teatri e siti istituzionali comunali (Torino, Como, Pavia, Brescia, Cremona, Milano, Verona, Venezia, Palermo, Parma, Novara, Bergamo, Reggio Emilia e Ravenna). Le coordinate dei luoghi non sono confuse con i centri cittadini usati dal filtro geografico. Il profilo viene caricato indipendentemente dal feed, e un suo errore non impedisce la consultazione del calendario.

Da collaudare: tab Opere/Teatri/Festival anche con blocco del server immagini, scena con 30+ date che mostra il solo link pertinente, «Come arrivare», area di biglietteria al fondo, confronto con il feed GitHub e con fallback locale.

## Ripristino fotografie — 20 novembre 2026

Corretto il blocco dell'intera libreria immagini: tre asset referenziati (Traviata, Tosca e Fenice) erano usati senza dichiarazione e causavano un errore JavaScript all'avvio. Il client usa il redirect pubblico Wikimedia Commons e, per singole fotografie non raggiungibili, passa automaticamente a `site/opera-stage.svg`, un'illustrazione locale originale in palette nero/oro, indipendente da fornitori esterni. Il fallback è valido anche per l'immagine hero della homepage. Introdotto uno smoke Node in `tests/image_client_smoke.cjs` per inizializzazione, immagini caratteristiche e gestione degli errori di caricamento. Il publisher SFTP di `jeckodevsite` deve trasferire `opera-stage.svg` insieme agli asset HTML e JS, senza eseguire test applicativi.

## Schede editoriali essenziali — 20 novembre 2026

Le descrizioni delle opere e dei teatri approvate per Atlas non devono restare nascoste nei file JSON: le directory visualizzano brevi testi direttamente sotto titolo e località/compositore, mentre le pagine di dettaglio mantengono l'introduzione e il calendario degli spettacoli. Le sinossi sono presenti per tutti i titoli canonici, compresi Don Giovanni e Nabucco. Le pagine Festival leggono solo il campo pubblico `description`, non note operative di censimento o verifica; gli indicatori di completezza restano esclusivamente nei dati o nel sistema di manutenzione. Nessun corso o approfondimento enciclopedico in Atlas.

## Calendari compatti e fotografie individuali — 20/11/2026

Le pagine delle produzioni e delle coproduzioni mostrano le recite come mini-calendari selezionabili. Ciascuna miniatura presenta **mese, giorno e giorno della settimana**, non l'orario. Selezionando una data vengono aggiornati **data completa, orario se noto e teatro/sede** senza cambiare pagina. I pulsanti hanno etichette accessibili, focus e `aria-pressed`; non viene inventato alcun orario. Le produzioni condivise mantengono i raggruppamenti per teatro; il collegamento alla biglietteria resta in fondo al dettaglio. Nella pagina Teatro il titolo di ogni opera ha dimensioni maggiori (27px desktop, 23px mobile).

La precedente libreria immagine riutilizzava lo stesso segnaposto per la maggior parte di opere e teatri. Il client contiene adesso una fotografia **distinta per ognuna delle 14 città dei teatri censiti**, oltre a una foto dedicata alla città del Rossini Opera Festival (Pesaro). Le 25 opere del catalogo hanno un visual distinto: per quelle con locandine storiche liberamente disponibili e verificate viene usata la fotografia o locandina di Wikimedia Commons; per le altre una **illustrazione editoriale originale differenziata per titolo**, generata come SVG self-contained (non la stessa immagine di fallback). Le URL fotografiche e i relativi collegamenti alle pagine di fonte sono documentati in `site/credits.html`. Immagini illustrative non identificano gli allestimenti moderni.

**Test obbligatori:** `python -m unittest discover -s tests -v` e i Node smoke per interazione delle date e unicità delle 14 foto e delle 25 rappresentazioni grafiche delle opere. L'eventuale fallimento di Commons deve caricare un SVG originale diverso per titolo/teatro, senza immagini rotte. La pubblicazione HTML/CSS/JS usa esclusivamente il workflow SFTP di `jeckodevsite`, senza test applicativi nel repository di pubblicazione.

## Rifiniture homepage e uniformità archivistica — 20 novembre 2026

- Homepage: le schede delle produzioni includono **tre mini-calendari compatti** delle prossime rappresentazioni, senza orari accanto (circa 53 × 67 px su desktop, 48 px su mobile). Non modifica i calendari delle pagine Produzione, che rimangono grandi e selezionabili.
- Titolo dei risultati calcolato sui gruppi di produzione filtrati: **X opere in scena vicino a te** (singolare per 1); resta un conteggio di allestimenti, non di opere del repertorio uniche.
- Fascia Festival: fondo scuro blu-ardesia/verde, testo chiaro, distacco visivo a tutta larghezza pur mantenendo le card allineate al contenitore.
- Schede Teatro: i titoli delle opere avevano un vecchio selettore `.staging-group a {font-size:12px}` che sovrascriveva la dimensione impostata sull'heading. Ora viene ripristinata l'eredità font: dimensione titolo 30px desktop, 26px mobile; i mini-calendari nelle pagine Teatro sono più piccoli (circa 55 × 68 px). Rimane invariata la dimensione dei mini-calendari nella pagina Produzione.
- Sinossi: visibili nella homepage su ogni anteprima d'opera, oltre che nelle directory e nelle schede. I JSON editoriali vengono letti prima in locale, quindi da GitHub come fallback; questo recupero è **non bloccante** per la lista degli spettacoli.
- Copertine: il repertorio censito possiede 25 riferimenti individuali a documenti e immagini d'archivio. Per *Cavalleria rusticana* viene usato il manifesto originale disponibile su Wikimedia Commons; per *Pagliacci* la copertina della partitura Sonzogno (1892), in luogo delle due immagini vettoriali generiche. Gli altri documenti comprendono libretti, manifesti, figurini e fotografie d'epoca; *Death in Venice* usa la copertina della novella di Mann, esplicitamente identificata come tale, non come manifesto dell'opera. Tutti i link sono documentati nei crediti. Se una fonte esterna non si carica, viene visualizzato un fallback editoriale chiaramente identificato, mai attribuito a una produzione attuale.

### Verifiche
Test catalogo: default, conteggio dinamico e filtri; homepage miniature e foto/sinossi; dimensioni differenziate fra Teatro e Produzione; festival full-bleed, leggibilità mobile; mappa/calendario generale e deep link inalterati. Regres­sioni automatiche in `tests/test_home_refinements.py` e `tests/image_client_smoke.cjs`. Nessuna modifica a `jeckodevsite` se non il normale workflow SFTP di pubblicazione frontend.

## Identità, privacy e ulteriori rifiniture — 20/11/2026

- Home, ordine dei teatri in evidenza: **Teatro Regio di Torino per primo**, poi gli altri secondo denominazione; nessun cambiamento all'ordinamento cronologico dei risultati delle rappresentazioni.
- Fotografia Arena di Verona: esterno dell'anfiteatro dalla Piazza Bra, file Wikimedia Commons `Arena di Verona esterno.jpg`, distinto dall'immagine precedentemente scelta dell'interno.
- Copertina *Samson et Dalila*: manifesto storico di Georges-Antoine Rochegrosse, `Samson et Dalila. Opéra de C. Saint-Saens affiche, Georges Antoine Rochegrosse.jpg`, file catalogato in Wikimedia Commons.
- Pagina Opera: nome del teatro sotto «Dove vedere...» aumentato a 27px desktop/23px mobile, eliminata la vecchia sovrascrittura da 12px sui link.
- Intestazione: usa **il logo approvato dall'utente**, conservando il disegno Opera+ e lo swoosh dorato. Per ridurre il traffico la versione pubblicabile è incorporata nell'asset SVG locale `site/atlas-logo.svg`; non viene sostituita con un logo ricreato.
- Footer: su tutte le pagine «Associazione Opera+ · C.F. 97925160018» con link a Privacy e cookie e ai crediti fotografici.
- Informativa unica in `site/privacy.html`; dettagli tecnici, audit e verifiche residue in `docs/PRIVACY_COOKIE_AUDIT.md`. Nessun banner per cookie non necessari finché il codice rimane senza tali cookie e l'audit in produzione non rileva tecnologie che lo rendano necessario.
- Conformità definitiva subordinata a verifica hosting, contratti, durata log e sessione browser reale.

Collaudi: homepage Torino primo, copertine Arena e Samson, nomi teatri visibili, logo su tutte le pagine, footer legale, policy raggiungibile anche su mobile, test statici assenza tracking, geolocalizzazione solo volontaria e verifica del dominio pubblico. SFTP unicamente sul publisher `jeckodevsite`.


## Refinement: pagine Opera, schede Teatro e contatti privacy — 20/11/2026

La scheda di ciascuna **opera** conserva l'intestazione con titolo e compositore, ma presenta una composizione editoriale a due colonne: **sinossi e breve testo a sinistra**, **manifesto storico verticale a destra**, con `object-fit:contain` per non tagliare la locandina. Sui dispositivi più stretti le colonne si dispongono verticalmente, testo prima dell'immagine. L'elenco «Dove vedere...» segue sotto questa introduzione. Le pagine Produzione conservano invece il precedente calendario e layout, senza variazioni.

Nelle schede della pagina **Teatro** i calendari piccoli possono svilupparsi su una o più righe. Le card della stessa riga sono alte quanto la card maggiore; il blocco date si espande e il collegamento **«Scopri la produzione»** è allineato al fondo, dopo una sottile linea divisoria. La separazione visiva deve restare visibile anche in mobile.

La pagina `site/privacy.html` omette l'indirizzo civico della sede del titolare, non espressamente richiesto dall'art. 13 GDPR se sono disponibili dati di contatto idonei. Rimangono la denominazione, la sede nel Comune di Torino, il C.F. e l'email ordinaria, cui viene aggiunta la PEC **operaplus@pec.it** comunicata dall'Associazione. Non modificare altri dati o termini di retention senza una verifica dell'hosting.

**Test:** `tests/test_work_detail_layout.py` verifica PEC e assenza della via nell'informativa, la griglia intro/manifesto verticale, l'impaginazione mobile e la posizione dell'azione con bordo superiore. Validare in browser anche card Teatro con date distribuite su due file e la proporzione della copertina. Tutti i test e lo sviluppo restano su `opera-atlas`, con sola pubblicazione SFTP su `jeckodevsite`.

## Manifesti verticali anche nelle produzioni — 20/11/2026

Il manifesto storico mantiene il rapporto verticale **anche nelle pagine Produzione e Produzione condivisa**, non soltanto nella pagina Opera. L'immagine è visualizzata senza ritagli con `object-fit:contain`, a destra del breve testo quando lo schermo è sufficientemente ampio, e su una riga separata su mobile. Le schede Teatro, le date selezionabili, i mini-calendari e i link di biglietteria mantengono le dimensioni e la collocazione precedentemente approvate. La verifica automatica controlla entrambe le tipologie di produzione e l'assenza di crop.

## Correzione urgente schede Teatro (20/11/2026)

Segnalato un allungamento indefinito delle card quando si scorre la pagina di un teatro, riproducibile in particolare nella pagina del Teatro Regio Torino. Causa nel CSS introdotto per l'allineamento delle CTA: `height:100%` con `min-height:100%` applicati a item di griglia con altezza automatica, generando un possibile ciclo nel calcolo dell'altezza. Le percentuali sono rimosse (`height:auto`, `min-height:0`), il contenitore mantiene `align-self:stretch` e la CTA `margin-top:auto` per restare allineata al fondo. Il selettore delle date non forza il riempimento dell'altezza (`flex:0 0 auto`); il riquadro con la recita selezionata non usa più margini verticali automatici.

Collaudi: Torino Teatro Regio con card contenenti uno o più file di date, scorrimento dall'inizio al footer, altezza stabile dopo selezione di date diverse, titoli leggibili e azione finale in basso. Verificare anche mobile e altre sedi con numero di rappresentazioni differente. Regression test automatico sulla rimozione di altezze percentuali.


## Sinossi sulle produzioni, dati storici del repertorio e CTA uniformate — 20 novembre 2026

Le schede `/città/teatro/opera/` e le pagine delle produzioni condivise mostrano ora **la sinossi dell’opera**, recuperata dallo stesso feed editoriale già usato nella scheda repertorio. La sinossi è presentata accanto al manifesto verticale e non viene confusa con il testo relativo allo specifico allestimento.

Sotto la sinossi della **scheda Opera**, la sezione «L’opera in breve» presenta i seguenti metadati: **librettista/i, anno di composizione se documentato, anno della prima rappresentazione, teatro e città della prima**. L’anno di composizione non viene inferito dalla data della prima. I dati provengono da `site/work-history.json`, con sorgenti documentate per ciascun record e recupero da GitHub se la copia statica del sito non è raggiungibile. I record attualmente pubblicati sono coperti; ulteriori schede già documentate possono essere disponibili per produzioni future. Un unico collegamento all’archivio della fonte, con titolo comprensibile, è disponibile **in fondo** alla pagina Opera, non nelle liste.

**Pattern unificato per le card con calendarietti**: elenco date, eventuale dettaglio della recita selezionata, sottile divisore e azione finale in fondo. È applicato alle card delle produzioni in homepage e alle schede in pagine Teatro e «Dove vedere». Non vengono reintrodotte `height:100%` o `min-height:100%` che hanno provocato la crescita incontrollata delle schede Teatro. I mini-calendari delle pagine Produzione conservano le dimensioni approvate.

**Collaudi:** controllare *Cavalleria rusticana* nella pagina del Teatro Regio: sinossi visibile, manifesto verticale, date selezionabili e biglietteria invariati. Controllare pagina Opera: sinossi, librettisti, 1889 come anno di composizione dove verificato, prima 1890 al Teatro Costanzi di Roma e link archivio in fondo. Confrontare schede con una e due file di date, scorrimento senza crescita delle card, layout desktop e mobile. Verificare il caricamento del JSON locale e del fallback GitHub e la suite `tests/test_work_history.py` / `tests/work_history_smoke.cjs`. CI e dati in `opera-atlas`; solo SFTP su `jeckodevsite`.

## Logo senza fondino bianco — 20 novembre 2026

Il logo Opera+ Atlas approvato conserva lettering e dettagli dorati ma non mostra più un rettangolo bianco. L'asset SVG applica un filtro locale di eliminazione del colore chiaro del supporto PNG incorporato (senza modificare il disegno originale); il CSS `.brand-logo` ha sfondo trasparente. Test automatico di regressione per filtro e assenza di sfondo bianco. Verificare in browser che il fondo della testata appaia continuo su desktop e mobile. Nessuna modifica alla navigazione o al catalogo.

## Immagine associata all'opera nei programmi dei festival — 20/11/2026

Nella pagina specifica di un festival, le schede relative a produzioni (es. *Aida* all'Arena di Verona) devono mostrare il **manifesto dell'opera** identificato tramite `work_slug`, non la fotografia della sede del festival. La fotografia dell'Arena resta correttamente associata al luogo/festival. Corretto il renderer di directory con `imageKind:work` per le card dei titoli in cartellone, preservando l'identità dell'opera; vale per tutti i festival e non solo per Aida. Test di regressione in `tests/test_festival_artwork_identity.py`. Nessuna modifica ai dati delle rappresentazioni o al feed.


## Narrazione storica e ciclo autonomo delle nuove opere — 20 novembre 2026

La scheda Opera usa **La trama** (breve sinossi, non spoiler) e **La storia dell'opera** (paragrafo narrativo) a sinistra del manifesto verticale; non presenta più la griglia etichettata di metadati. Il racconto viene composto deterministicamente da campi strutturati: autore del libretto, anno di composizione **solo se documentato**, anno, teatro e città della prima rappresentazione. Nessuna frase inventa una data o un teatro. I riferimenti archivistici restano in fondo alla pagina; non si riproducono testi lunghi delle fonti. Le pagine Produzione continuano a mostrare la breve sinossi e il manifesto, senza appesantire la scheda con la storia completa.

Il ciclo autonomo `refresh-catalog.yml` distingue tre momenti all'interno della **stessa esecuzione**: (a) rilevamento di un titolo nuovo da fonte ufficiale consentita; (b) risoluzione univoca dell'identità tramite Wikidata, lettura di testo enciclopedico autorizzato e generazione di una sinossi originale più estrazione di librettista, anno e luogo della prima con **passaggi di evidenza letterali**; (c) promozione atomica dell'opera soltanto dopo conferma delle repliche, sede, identità e **profilo storico completo**, insieme alla scrittura di `site/work-synopses.json` e `site/work-history.json`. Il documento pubblico `public/catalog/work-editorial.json` incorpora sinossi e `history` e viene aggiornato direttamente da GitHub, indipendentemente da SFTP.

Se mancano sinossi, autore del libretto o dati verificati della prima mondiale, **nessuna scheda incompleta viene pubblicata**. Il candidato resta nel circuito automatico, con tentativi successivi; non si sostituisce l'anno di composizione con l'anno del debutto. La disponibilità effettiva di fonti e della chiave API del modello determina la capacità di completare nuovi titoli: non è lecito dichiarare pubblicabile ogni opera del mondo senza fonte. La validazione del feed editoriale impone profilo storico e sinossi per ogni opera pubblicata. La ricerca non salva nel catalogo i passaggi copiati dalle fonti.

Collaudi: schede attuali con due paragrafi, anno composizione omesso se sconosciuto, titolo appena scoperto con tutti i dati pubblicato contestualmente a recita/identità; record con dati storici incompleti respinto automaticamente e rivalutabile in futuro. Invariati gli URL pubblici e l'estetica delle locandine.


## Schede Teatro: storia e scheda indirizzo compatta — 20 novembre 2026

Per ogni teatro censito, la pagina di dettaglio mostra ora **un'introduzione sintetica**, seguita da «La storia del teatro»: un breve racconto originale di circa due o tre frasi che evidenzia inaugurazione, vicende architettoniche e una particolarità culturale quando documentata. La data di inaugurazione è registrata in `opening_year` soltanto per i teatri con un anno preciso verificato: per l'Arena di Verona non si finge una data d'inaugurazione moderna, ma si racconta la costruzione romana del I secolo e l'inizio del festival lirico nel 1913. Ogni storia dispone di `source` HTTPS a supporto nel JSON `site/theatre-profiles.json`; non vengono riprodotti testi dei siti ufficiali.

«Dove si trova» diventa un **riquadro allineato a sinistra e largo soltanto quanto il suo contenuto** (con limite al 100% dell'area disponibile): non lascia più un grande spazio bianco a destra del recapito. Il link a OpenStreetMap resta quello già funzionante. In mobile il riquadro si adatta alla larghezza disponibile. La lista di produzioni e i mini-calendari sono invariati.

Il catalogo Teatri continua a mostrare la descrizione breve nelle card: il racconto storico più ampio compare soltanto nella pagina del singolo teatro. La futura acquisizione di nuovi teatri dovrà usare lo stesso schema, senza inferire date sconosciute.

**Collaudi:** 14 profili con racconto e fonte, Regio Torino 1740/1936/1973, Arena I secolo/1913, riquadro «Dove si trova» compatto su desktop/mobile, nessun overflow e date/recite inalterate. Regression test in `tests/test_theatre_editorial_history.py`. Solo SFTP frontend via `jeckodevsite`; codice, contenuti e test in `opera-atlas`.

## Formula storica centrata sulla prima rappresentazione — 20/11/2026

La sezione «La storia dell’opera» comincia ora preferibilmente con «La prima rappresentazione ebbe luogo nel {anno} al {teatro} di {città} su libretto di {librettista}.»; se esiste una data completa verificata nel record `premiere_date` (ISO `YYYY-MM-DD`, coerente con `premiere_year`) si usa «il {giorno mese anno}». La frase iniziale integra tutti i dati accertati, senza inventare campi mancanti. L’anno di composizione, ove documentato, compare dopo, in una frase separata. Il modello è unico per schede presenti e per quelle aggiunte dal processo automatico di catalogazione, perché è costruito dai dati storici strutturati al momento del rendering. Restano invariati i testi della trama, le fonti in fondo pagina e i manifesti verticali.

## Placeholder ricerca homepage — 20 novembre 2026

L'etichetta del filtro resta «Opera, compositore o teatro». Il suggerimento della casella di ricerca segue lo stesso ordine semantico: **«Es. Rigoletto, Verdi, La Scala»**. Non cambiano logica dei filtri né risultati.

## Mappa homepage: scala adattiva e stato vuoto comprensibile — 20 novembre 2026

La visualizzazione **Mappa** si basava su un SVG schematico fisso esteso a tutta l'Italia, rendendo poco visibili i punti in presenza di filtri locali (impostazione predefinita Torino, raggio 100 km, prossimi 30 giorni). Con la nuova implementazione la finestra SVG si adatta dinamicamente alle città dei teatri effettivamente presenti nei risultati filtrati: anche un unico teatro produce un punto chiaramente individuabile, con area cliccabile, etichetta testuale e collegamento accessibile al dettaglio. Se le sedi sono più di una, la scala le comprende tutte. I collegamenti testuali sotto il disegno rimangono disponibili per navigazione da tastiera e lettori di schermo.

Se non ci sono spettacoli nei filtri correnti, la Mappa indica «Nessun teatro corrisponde ai filtri attuali» e suggerisce di ampliare periodo/località; non disattiva o sovrascrive i filtri dell'utente. Il disegno continua a essere una **mappa schematica indicativa**, non una mappa stradale o una geocodifica dell'ingresso del teatro: usa soltanto le coordinate pubbliche già presenti nel catalogo, non raccoglie posizione dell'utente e non richiede servizi cartografici di terzi. Il messaggio descrive tale limite. Test automatici Node e Python verificano un teatro, più teatri e zero risultati, URL dei punti, conta delle recite e viewport adattivo.

**Collaudo manuale necessario:** dal sito pubblico selezionare «Mappa» con Torino/100 km e poi con «Tutta Italia»; verificare la visualizzazione dei punti, i link verso i teatri, il passaggio Elenco/Calendario/Mappa, la modifica dei filtri e la visualizzazione mobile. L'accesso live al sito non è garantito nell'ambiente di controllo e il deploy deve essere confermato prima di dichiarare il problema chiuso.

## Rimozione vista Mappa dalla homepage — decisione del 20 novembre 2026

La vista «Mappa» schematica introdotta nella homepage è stata **ritirata** su richiesta del committente: anche con lo zoom adattivo non era utile alla scoperta degli spettacoli e occupava troppo spazio. Restano **Elenco** (raggruppato per produzione) e **Calendario**. Sono mantenuti invariati ricerca per titolo/compositore/teatro, filtri per città, regione, periodo, raggio/distanza, ordinamento e localizzazione facoltativa, oltre al collegamento «Come arrivare» nelle pagine Teatro.

Rimossi dalla homepage il pulsante e il pannello Mappa, dal JavaScript il renderer SVG inutilizzato, dal CSS le regole dedicate e dai test gli smoke obsoleti; aggiunte asserzioni di regressione che garantiscono la presenza delle due viste superstiti e dei filtri. Non rimuovere `CITY_CENTERS` o `haversine`: servono ancora per il filtro distanza. Non modificare i JSON del catalogo né la pipeline di aggiornamento. I precedenti capitoli relativi alla Mappa restano come cronologia delle decisioni, ma questa decisione successiva li sostituisce.

**Comportamenti da testare:** in homepage non compare «Mappa»; Elenco e Calendario funzionano, anche dopo cambi dei filtri; localizzazione e calcolo del raggio invariati; «Come arrivare» nelle schede Teatro ancora attivo; layout mobile senza spazi vuoti. Pubblicazione esclusivamente tramite SFTP in `jeckodevsite`.


## Homepage: intervallo temporale progressivo (22/11/2026)

La ricerca iniziale continua a partire da Torino, raggio 100 km, prossimi 30 giorni e ordinamento cronologico. Se e solo se la ricerca iniziale non trova alcuna recita si passa automaticamente ai successivi 90 giorni (opzione «Prossimi 3 mesi»); se ancora vuota, si includono tutte le date future. Il selettore Periodo deve riflettere l'intervallo effettivo; un messaggio accessibile informa del motivo. La ricerca non amplia mai automaticamente il raggio, e non interviene se esiste almeno una recita nella finestra corrente.

Quando l'utente interviene manualmente su qualunque filtro, testo, date o ricerca esplicita, i suoi parametri vengono rispettati senza ulteriori fallback. «Ripristina ricerca» riattiva l'ampliamento progressivo, riportando prima l'intervallo a 30 giorni. In assenza di risultati anche su tutte le date future, il messaggio vuoto offre «Amplia la distanza», che passa al raggio 200 km e poi a tutta Italia su nuova attivazione, senza modifiche automatiche alla geografia.

**Comportamenti da testare:** (1) una recita entro 30 giorni mantiene «30»; (2) prima recita tra 31 e 90 giorni seleziona «3 mesi» e mostra spiegazione; (3) prima recita dopo 90 giorni seleziona «Tutte le date future»; (4) catalogo senza recite nell'area mostra un messaggio e l'azione per ampliare distanza; (5) selezionare manualmente «30 giorni» lascia zero risultati e non cambia il selettore; (6) ripristino riabilita il fallback; (7) viste Elenco/Calendario e paginazione mantengono filtri e messaggio; (8) nessuna modifica al feed o al sistema di pubblicazione.

## Marchio orizzontale compatto — 29 novembre 2026

Il concept essenziale approvato per Opera+ Atlas usa il lettering del marchio e la sola dicitura Atlas, senza elementi cartografici o cornici. La variante per lo sfondo chiaro del sito conserva il disegno e i dettagli dorati, con lettering Opera più scuro per leggibilità. Il PNG trasparente ritagliato è incorporato nel medesimo SVG locale già distribuito dal publisher (324 × 82 pixel). L'header mantiene l'altezza e la navigazione esistenti; il marchio è alto 52 CSS px su desktop e 42 su mobile, con larghezza intrinseca di circa 205 e 166 px rispettivamente. Dimensioni HTML allineate all'aspect ratio su homepage, directory, dettaglio, In scena, crediti e privacy. Nessuna richiesta esterna aggiuntiva.

Collaudo visivo da effettuare sul sito pubblicato: desktop (in particolare MacBook Air), mobile, link alla homepage, contrasto e assenza di overflow del menu. L'Osservatorio non è modificato da questo intervento.

## Firma editoriale nell’intestazione — 8 dicembre 2026

La proposta 1 approvata sostituisce la ricostruzione del logo nell’intestazione: il PNG trasparente ufficiale fornito da Opera+ è servito senza modifiche, affiancato dalla dicitura Atlas in avorio e da un separatore oro vettoriali. Homepage, In scena, directory, schede, crediti e privacy condividono la stessa firma. Il nome accessibile e il collegamento alla homepage restano invariati. Il marchio precedente resta disponibile al suo URL storico. Nessuna modifica all’Osservatorio.

## Tipografia della homepage — 8 dicembre 2026

Titoli di sezione in P052 Roman regolare, il carattere della firma Atlas; file originale servito localmente con licenza e fonte. Il titolo dei risultati resta stabile; il riepilogo annuncia opere distinte e rappresentazioni filtrate in sans regolare, senza ripetere la posizione. Titoli delle schede, menu, hero, logo e altre pagine non cambiano.
