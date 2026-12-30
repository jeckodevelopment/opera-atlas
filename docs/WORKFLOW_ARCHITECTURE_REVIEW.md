# Opera+ Atlas — inventario e riordino dei workflow

Baseline: 29 dicembre 2026, `ee938758`. 44 file Actions. Il contratto obiettivo
è già approvato in [CONNECTOR_ORCHESTRATION.md](CONNECTOR_ORCHESTRATION.md):
un motore di acquisizione indipendente dai teatri, evidenze persistenti,
riconciliazione centralizzata e verifiche generali. Non è ancora l'architettura
integralmente implementata.

## Flusso ordinario attuale

1. Fonti ufficiali e registro dei connettori: scoperta pagine ed estrazione dati.
2. Coda candidati/evidenze: nuove date e variazioni, verifiche e riconciliazione.
3. Catalogo: ID stabili, deduplicazione, controllo integrità, feed atomico.
4. Indice integrazione, immagini, pagine SEO e pubblicazione frontend.
5. Diagnostica operativa e notifiche. Non dovrebbero avviare autonomamente una
   nuova acquisizione nazionale quando non cambia la programmazione.

Prima del riordino l'health check partiva ogni tre ore al minuto 11 UTC,
oltre ai push sui file pertinenti e ai retry espliciti. Ora resta schedulato
e manuale; i push di parser/configurazione sono gestiti dalla scansione del
catalogo, che produce lo stesso health. Scansiona davvero gli indici e
salva stato/candidati, non è un semplice ping. L'obiettivo è produrre lo
stato per fonte dalla stessa acquisizione (esito, durata, ultimo successo,
causa dell'errore, candidate), con un errore locale isolato dalle altre fonti.

**Il problema attuale:** più job scrivono sullo stesso ramo e possono rendere
obsoleti i risultati di un altro job. Un controllo fonti completato non
dovrebbe perdere i suoi risultati né ripetere una scansione nazionale.

### 18 workflow ordinari o di servizio (non tutti devono rimanere autonomi)

| Gruppo | Workflow | Ruolo / obiettivo |
| --- | --- | --- |
| Acquisizione | refresh-source-health, refresh-catalog, collect-candidate-details-fast | Indici, dettagli, evidenze; eliminare ripetizioni e coordinare gli accessi |
| Catalogo | publish-cached-catalog | Scrittore canonico: consolidare pubblicazione e recupero |
| Media | prepare-atlas-media, refresh-work-artwork, refresh-composer-portraits, publish-venue-photos | Acquisizione e validazione media separate dal deploy |
| Pubblicazione | publish-integration-index, deploy-atlas | Generazione indice e un solo deploy per revisione utile |
| Altri prodotti | deploy-observatory, deploy-observatory-explore | Rilasci distinti (non accoppiare senza necessità ad Atlas) |
| Notifiche | deliver-publication-notifications, notify-catalog-publications | Invio ordinario tramite coda; secondo workflow soltanto replay manuale |
| Qualità e governo | python-tests, audit-atlas-ecosystem, audit-public-atlas, observe-catalog-pipeline | Test, verifica pubblica e copertura/diagnostica |

### 14 workflow di verifica storica 2026

Gli audit non sono connettori di monitoraggio futuro. Conservare script,
risultati e possibilità di esecuzione esplicita, senza moltiplicare scansioni
o commit durante le operazioni ordinarie. In questo lotto tutti sono esclusivamente manuali. Avviare i report derivati
solo dopo il completamento delle scansioni pertinenti: batch e continuation
→ national-reconciliation → editorial-triage → residual-catalog-check.
La matrice venue-month legge il catalogo corrente, senza partire dopo ogni
pubblicazione. I test offline continuano nella CI generale.

- audit-2026-editorial-triage
- audit-2026-first-half-gaps
- audit-2026-jan-jun-official
- audit-2026-jan-jun-reconciliation
- audit-2026-mass-reconciliation
- audit-2026-mass-scan
- audit-2026-national-reconciliation
- audit-2026-residual-catalog-check
- audit-2026-retrospective-batch
- audit-2026-retrospective-continuation
- audit-2026-retrospective-reconciliation
- audit-2026-venue-month-coverage
- audit-recite-2026
- recover-2026-mass-scan (recupero di uno specifico artifact; ora solo manuale)

### 12 workflow mirati / straordinari

- Diagnostica: camogli-connector-smoke, probe-cosenza-inprimafila,
  source-probe, san-carlo-dry-run, san-carlo-secondary-dry-run.
- Collaudi live mirati: festival-verdi-live, san-carlo-independent-check
  (solo su richiesta; la CI mantiene i test offline).
- Audit copertura città: city-coverage-audit (verifica occasionale, non acquisizione).
- Riparazioni: reconcile-petruzzelli-backlog, reconcile-reggio-backlog,
  reconcile-roma-backlog, review-pordenone-udine.

Nel primo lotto si mantengono gli strumenti, ma tutti i 14 audit/recuperi
storici e 12 strumenti mirati sono esclusivamente manuali (25 ingressi
automatici rimossi; Camogli era già manuale). I connettori, i dati e i test Python restano attivi ai rispettivi
punti di ingresso generali. Il controllo Cosenza non parte più per una
modifica del comune `collect_candidate_details.py`; nessuna riparazione
straordinaria scrive automaticamente sul main per una modifica al parser.

## Evidenza dei problemi di durata

- Acquisizione [52616135429](https://github.com/jeckodevelopment/opera-atlas/actions/runs/52616135429):
  50m31s totali, 21m24s in attesa, 29m06s effettivi. 16m19s nella prima
  scansione indici e 5m56s nel completamento.
- Health [52606613350](https://github.com/jeckodevelopment/opera-atlas/actions/runs/52606613350),
  [52610347634](https://github.com/jeckodevelopment/opera-atlas/actions/runs/52610347634)
  e [52615702429](https://github.com/jeckodevelopment/opera-atlas/actions/runs/52615702429):
  prima scansione riuscita, scrittura differita, il nuovo crawl supera
  il limite del job di 35 minuti. Il problema è nel recupero, non una
  prova di fallimento dei singoli parser.
- Il deploy dipende da due workflow paralleli, mentre la preparazione media
  ascolta anche l'indice dell'integrazione: questo genera più tentativi
  di deploy per la stessa modifica.
- Sanbàpolis è un caso storico stratificato: il JPEG ha uno staging
  speciale e un controllo HTTP esplicito in deploy-atlas. La migrazione
  deve conservare fotografia, URL, crediti e qualità; non basta cancellare
  l'assertion o cambiare il formato senza una prova di equivalenza.
- L'acquisizione nazionale contiene step specifici per Napoli, Rovigo,
  Roma e Firenze. I loro controlli non vanno persi: vanno estratti
  nell'orchestrazione per capacità/adapter prevista dal contratto F2.

## Recupero del checkpoint fonti senza rete

In caso di aggiornamento concorrente, la scansione già conclusa è
reintegrata sul nuovo main per identità di candidato e timestamp di fonte.
Le decisioni editoriali concorrenti e gli esiti più recenti prevalgono;
una nuova osservazione non sovrascrive una precedente già catalogata. I
feed diagnostici sono rigenerati offline e verificati. Se cambia il codice
o la configurazione delle fonti non si rigiocano osservazioni incompatibili:
il risultato originale resta in un artifact di recupero per 30 giorni e il
job segnala il problema. Nessun nuovo crawl nazionale per il solo conflitto
Git, né incremento dei timeout. Questo è il primo passo di #738, non ancora
la condivisione del ciclo di acquisizione fra tutti i workflow.

Anche il recupero del catalogo completo trasferisce il checkpoint
health degli indici insieme alle candidate e alle evidenze, anche se
non ci sono nuove candidate. Le osservazioni più recenti di main
prevalgono; le osservazioni compatibili delle altre fonti sono
ripristinate senza rete. Nessun aggiornamento dello stato health viene
inventato quando il parser o il perimetro autorizzato sono cambiati.
I soli wrapper operativi (report, replay e capacità supplementari)
sono esplicitamente distinti dal codice di parsing degli indici: una
loro modifica non rende obsolete le osservazioni effettive.
Questo corregge i recuperi riusciti che altrimenti lasciavano il feed
health fermo al checkpoint precedente (es. 52631709758 e 52634976604).

## Un solo passaggio sugli indici per una scoperta

Quando la scansione periodica trova nuove candidate, avvia soltanto il
catalogo, con il riferimento alla revisione che contiene le osservazioni
ufficiali. Il catalogo riusa questo checkpoint se tutte le fonti sono
state osservate nelle ultime tre ore, configurazione e codice sono
compatibili, lo snapshot è immutato e nessuna identità di scoperta manca.
Se non è utilizzabile scansiona normalmente; un esito negativo non diventa
un successo soltanto perché riusato. Non lancia in parallelo un secondo
acquisitore di dettagli per la stessa scoperta; il job dettagli conserva
la sua esecuzione periodica/manuale e le altre cause indipendenti.

La seconda passata del catalogo, dopo il rollover, visita solo fonti
modificate o non osservate nello stesso checkpoint. Non tenta nuovamente
nella stessa esecuzione gli errori transitori o le stagioni non pubblicate.
Eliminati i passaggi anticipati esclusivi Rovigo e Roma: entrambe continuano
tramite la normale scoperta, selezione nazionale dei dettagli e parser
specifici. Preservati checkpoint nazionali e regole di corroborazione.
Le verifiche speciali ancora presenti per Napoli, Firenze e migrazioni
editoriali richiedono ulteriore consolidamento nel contratto F2.

## Condivisione delle richieste identiche nel ciclo degli indici

Il run 52637038499 ha misurato 1111,6 secondi per 120 fonti: Santa
Cecilia 308,7 s; cinque degli indici Ferrara ripetevano la stessa URL,
con esiti non verificati e circa 38–41 s ciascuno; Modena e Rovereto
mostravano timeout di circa 73 s. Ora richieste identiche per lo stesso
ID e origine approvata riusano una sola osservazione per ciclo, con
cache in memoria limitata. Ogni connettore continua a interpretare
autonomamente la propria evidenza. Un errore di fetch già classificato
resta un errore, senza ulteriori tentativi identici nello stesso ciclo;
il prossimo ciclo riparte senza cache. I controlli di approvazione,
robots e limiti HTTP non cambiano. La durata resta da misurare sul
runner reale; nessun guadagno ipotetico è dichiarato come già ottenuto.

## Recupero dei dettagli senza nuova scansione

Anche il raccoglitore indipendente dei dettagli conserva le osservazioni
ufficiali al termine del primo ciclo. I run 52631137820 e 52631709748
avevano ripetuto due volte la scansione senza riuscire a scrivere su main:
un problema di contesa, non di raggiungibilità dei teatri. Ora si
riutilizzano le evidenze già ottenute, importando solo righe compatibili
con le identità e le decisioni correnti. Una diagnostica nazionale più
recente non viene sovrascritta; le osservazioni in conflitto restano
nell'artifact del checkpoint per 30 giorni. I retry Git non eseguono
richieste web. Il ciclo breve rimane periodico/manuale e per nuove
candidate indipendenti; le modifiche a parser o configurazione attivano
il solo catalogo centrale. Il coordinamento di tutti gli scrittori resta
un lotto successivo del contratto F2.

## Errori isolati per connettore

Il ciclo nazionale ora chiama una singola unità di scansione per fonte con
un delta di candidati privato. Se il parser fallisce in modo inatteso,
il delta incompleto è scartato, le osservazioni precedenti restano valide e
le altre fonti proseguono. L'errore è visibile come diagnostica tecnica;
le eccezioni globali di storage/integrità continuano a bloccare il job.
Anche il collettore dei dettagli preserva le prove precedenti e prosegue
sugli altri candidati in caso di guasto locale. Ogni scansione indice live
registra il tempo effettivo per singola fonte e lo rende disponibile al feed
diagnostico, senza creare falsi successi per fonti non disponibili.

La routine per fonte contiene ancora le strategie storiche dei singoli
adapter: l'estrazione in unità isolata è il prerequisito della loro migrazione
al registro dichiarativo F2, non la conclusione della migrazione.

## Lotti successivi

1. Separare i job straordinari e gli audit storici dal ciclo ordinario;
   fatto in questo lotto, da verificare dopo merge.
2. Far produrre lo stato di salute dalla scansione ordinaria, non da una
   seconda scansione nazionale. Conservare gli esiti e importarli sul main aggiornato,
   senza ricontattare tutte le fonti per una contesa; riusare i risultati
   compatibili tra health e acquisizione. Un unico percorso di scrittura.
3. Migrare gli step dei singoli teatri dall'YAML nel contratto dichiarativo
   dei connettori; nessuna regressione di copertura, evidenze, ID o date.
4. Generalizzare media e verifiche post-deploy (Sanbàpolis incluso),
   eliminare le dipendenze di deploy ridondanti e mantenere il gate HTTP.
5. Collaudo: stessi output canonici a parità di evidenze, no duplicati,
   no perdita dei risultati su contesa; più run reali misurando la durata
   effettiva oltre alla coda, nessun job di manutenzione scatenato da
   modifiche ordinarie non pertinenti.

Il primo lotto non dichiara completati i lotti successivi, né introduce
modifiche ai dataset generati, a host/credenziali o alle policy HTTP.

## Capacità supplementari registrate

Le capacità complementari di Napoli/San Carlo (osservazione, confronto,
futuro e bridge di revisione) e il calendario mensile di Firenze sono
ora registrate nei rispettivi adapter. Il workflow esegue tre fasi
generiche, senza riferimenti ai singoli teatri e senza cambiare i parser,
le fonti o le regole di pubblicazione. Il confronto e il bridge richiedono
i prerequisiti riusciti nello stesso run, non dati obsoleti; il timeout
del controllo futuro resta indipendente. Sono registrati esito, motivo
e durata di ciascuna capacità nelle note del job. Gli output di checkpoint
sono dichiarati dagli adapter, non da uno step per sede. Firenze conserva
l'isolamento dei mesi nel proprio collettore; gli errori globali di
integrità continuano a bloccare la pubblicazione. È una migrazione
incrementale, non ancora l'adozione completa del contratto F2.

## Migrazioni editoriali storiche separate dall'acquisizione

Le correzioni già approvate per Rovigo, Petruzzelli e Livorno sono
ora invocate da un registro di migrazioni offline idempotenti. I workflow
richiedono una fase generica (pre-validazione, riparazione canonica,
revisione delle candidate), senza conoscere opere o sedi particolari.
Le routine e i relativi gate restano invariati: dati storici già coerenti
non vengono riscritti; un conflitto di integrità blocca la pubblicazione.
Non sono connettori aggiuntivi, né generano richieste HTTP. I file
editoriali specifici continuano a essere input versionati e verificati.
Queste correzioni potranno essere ritirate separatamente dopo conferma
della migrazione e della non reintroduzione del difetto.

## Riepilogo operativo di ogni acquisizione

La pagina Summary del run GitHub contiene ora il risultato per ogni job
(indici, dettagli, catalogo completo e recupero offline). Le note usano il
checkout effettivo come baseline, riportano esito, durata, checkpoint Git,
fonti osservate, anomalie e attese di programmi, nuove candidate, evidenze
e variazioni del catalogo. Non confondono una candidata con una recita
pubblicata, una scansione riusata con una nuova scansione, né un checkpoint
locale con un deploy. Il riepilogo è prodotto senza rete anche in caso
di errore, purché il runner sia ancora disponibile.

## Riduzione delle richieste alle pagine di policy

La scansione degli indici legge robots.txt una sola volta per ciascuna
fonte e origine approvata nell'intero ciclo se la policy permette gli
accessi, conservando solo la regola interpretata (non il corpo HTTP). Anche l'assenza certa (HTTP 404/410)
viene conservata per quel ciclo e la scansione prosegue senza divieti
espliciti. Un errore temporaneo, risposta incompleta o non interpretabile
non viene conservato: alla richiesta successiva il controllo riprova
fino alla prima lettura valida o assenza certa. Una nuova scansione
riparte sempre con osservazioni nuove. Se una regola nega una pagina,
quella destinazione viene esclusa senza tentativi di aggiramento e per
le altre pagine della stessa fonte si effettua una nuova lettura robots
per pagina fino a fine ciclo. Liste di dettagli indipendenti continuano
dopo il divieto; la copertura parziale è esplicita, senza cancellare
le osservazioni già valide. Ogni URL viene verificata
separatamente contro la regola e il perimetro di accesso; nessun controllo
di autorizzazione, redirect, limitazione HTTP o contenuto è rimosso.

Le pagine di dettaglio nuove continuano a essere lette, anche se il
titolo/autore non è ancora nel catalogo. Nel collaudo sintetico Santa
Cecilia, 13 dettagli (12 non opere e un'opera sconosciuta) sono stati
tutti letti insieme alle due pagine indice: 1 sola lettura robots invece
di 15, risultato editoriale invariato. Il riepilogo del job misura
separatamente i riusi delle pagine identiche e quelli delle regole robots.
Il risparmio di tempo reale sarà verificato sul prossimo ciclo. Lo stesso
contesto di policy viene usato anche dagli acquisitori seriali di dettagli,
fonti giornaliere, rollover, calendari supplementari e metadati delle
immagini, senza condivisione fra esecuzioni o modifica dei parser.
