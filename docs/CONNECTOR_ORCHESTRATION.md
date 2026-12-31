# Opera+ Atlas — Contratto dei connettori e orchestrazione

**Decisione architetturale approvata il 2 dicembre 2026.** Specifica obiettivo della fase F2; implementazione incrementale da avviare. Non costituisce dichiarazione di disponibilità delle funzioni descritte. Integra [ARCHITECTURE](ARCHITECTURE.md), [PROJECT_PLAN](PROJECT_PLAN.md), [SOURCE_ONBOARDING](SOURCE_ONBOARDING.md), [SOURCE_REGISTRY](SOURCE_REGISTRY.md) e [DATA_MODEL](DATA_MODEL.md). Le policy di accesso e pubblicazione esistenti prevalgono su qualsiasi ottimizzazione.

## 1. Obiettivi e invarianti

- Un motore unico, indipendente dai nomi dei teatri e dei festival; le differenze sono implementate nei connettori e nelle strategie configurate.
- Granularità per connettore, anche con N connettori per lo stesso ente, sede, festival o edizione. Il connettore non coincide con la sede fisica; può servire più enti/sedi (circuiti, tournée).
- Gestione amministrativa indipendente di ciascun connettore: aggiunta, disattivazione, riattivazione, modifica, ritiro. La storia, la provenienza e gli ID pubblici non vengono cancellati.
- Sospensione e ripresa tecniche automatiche senza modificare l'autorizzazione amministrativa o le policy delle fonti.
- Concorrenza controllata soltanto nell'acquisizione. Un unico percorso logico di riconciliazione e pubblicazione canonica, coordinato anche tra workflow distinti.
- Conservazione del last-known-good e delle evidenze valide. Un guasto di rete, parsing o indisponibilità locale non blocca le altre unità indipendenti; un errore globale d'integrità blocca la pubblicazione, non distrugge le evidenze.
- Riutilizzo dei parser e del motore di pubblicazione esistenti, mantenimento del frontend statico, Git come persistenza, nessun servizio a pagamento o backend dedicato imposto da questa decisione.

### 1.1 Completezza del catalogo: criteri di collaudo

- Non confondere un connettore che risponde, o il 100% delle recite già osservate, con un cartellone completo. Per il collaudo confrontare una seconda superficie ufficiale (programma di stagione, elenco per genere, calendario o turni) con le produzioni **e le singole date**: includere le opere integrali in concerto e i programmi composti, escludere concerti non operistici e riduzioni secondo la policy editoriale.
- Il connettore legge struttura, crediti e date, non liste chiuse di opere o compositori. Se una fonte ha più categorie o pagine, verificarne tutte quelle pertinenti. Una sola nuova opera valida è un risultato utile, anche se le altre pagine sono scomparse. Le soglie storiche non sono criteri di acquisizione.
- Il confronto è unidirezionale: nuove osservazioni positive diventano evidenze e passano al normale processamento. Per le date passate apparentemente mancanti, verificare anche comunicazioni successive, annullamenti, scioperi e resoconti dell’effettiva esecuzione: un cartellone preventivo o una biglietteria non aggiornata non provano che l’opera integrale si sia svolta. Una decisione documentata di esclusione vale per le singole date e mantiene gli ID ritirati, non esclude future edizioni con lo stesso URL. Una data aggiuntiva certa aggiorna la produzione esistente, mantenendo identificativi e storia; una nuova opera passa dalla stessa validazione editoriale e di identità già prevista. Assenza di una pagina/recita non equivale ad annullamento, non è un difetto né motivo di blocco.
- I test offline devono coprire almeno un titolo/compositore non noto, una stagione successiva, paginazione/complementi pertinenti, date aggiuntive, pagine ridotte o scomparse, conflitti (orario/sede/edizione), ripetizione idempotente ed esclusioni. Le attese numeriche sono ammesse soltanto su fixture immutabili, non sui cartelloni live.
- Prima del merge verificare il flusso effettivo di acquisizione e pubblicazione su dati di prova o evidenze salvate, oltre ai test mirati. Registrare limiti, fonte e periodo verificato; le lacune certe vanno risolte dal processo ordinario, le informazioni ambigue restano candidate. Nessuna seconda scansione nazionale obbligatoria e nessun nuovo blocco di diagnostica.

## 2. Componenti e confini

```mermaid
flowchart TD
  G[GitHub Actions: schedule / dispatch / CI] --> O[Orchestratore]
  R[Registro e policy versionati] --> O
  H[Stato operativo e storico] --> O
  O --> A[Worker di acquisizione isolati]
  A --> E[Deposito persistente delle evidenze]
  A --> H
  E --> C[Scrittore canonico coordinato]
  C --> V[Validazione integrale]
  V --> P[Commit atomico e manifest v2]
  C --> Q[Coda di revisione]
  H --> D[Diagnostica per connettore e aggregata]
  Q --> D
```

GitHub Actions gestisce trigger, ambiente, risorse, checkpoint/artifact e accesso Git. L'orchestratore decide quali unità eseguire, dipendenze, priorità, budget, attese e retry. I worker non ricevono credenziali di pubblicazione e non modificano i file canonici. La persistenza delle evidenze avviene mediante un coordinatore che valida e serializza gli output; nessun worker modifica contemporaneamente lo stesso JSON o database condiviso. L'unico scrittore logico assegna ID, deduplica, riconcilia e valida prima del commit. Le notifiche e il deploy restano conseguenti alla pubblicazione verificata, non a un semplice fetch.

## 3. Registro dichiarativo e identità

Schema versionato, validato all'avvio, con riferimenti stabili al registro delle fonti esistente. Campi proposti (nomi definitivi e migrazione in A1/A2):

| Campo | Funzione |
| --- | --- |
| connector_id | Identità stabile, univoca, indipendente dalla URL e dal nome visualizzato |
| adapter / contract_version | Implementazione registrata esplicitamente e versione dell'interfaccia |
| source_refs | Fonti e policy approvate, URL/host/perimetro autorizzato |
| organization_refs / venue_refs / festival_refs | Relazioni molti-a-molti con entità canoniche, non nuove identità arbitrarie |
| capabilities | Scoperta stagioni, indici, dettagli, calendario, corroborazione, aggiornamenti, ecc. |
| enabled / retired | Controllo amministrativo; ritiro mantiene lo storico |
| schedule / priority / dependencies | Frequenza minima, urgenza, dipendenze esplicite; grafo aciclico |
| domain_budget / timeout / retry_policy | Limiti massimi e policy conservative, non derogabili dall'adapter |
| evidence_policy | Livello di autorità, requisiti di corroborazione e percorso di revisione |

Una configurazione non autorizza import dinamici arbitrari né esecuzione di comandi arbitrari: gli adapter sono codice registrato e testato. Disabilitare un connettore non disabilita automaticamente gli altri connettori dello stesso teatro. In caso di ritiro, si impediscono nuovi fetch conservando identificatore, storico e provenienza.

Separare il registro stabile dal relativo stato operativo (file/versioni distinti). Non riscrivere il registro di approvazione dopo ogni errore tecnico.

## 4. API interna, non servizio HTTP

Il contratto è una API Python versionata; eventuale CLI e integrazione con diagnostica possono usare lo stesso contratto. Nessuna API pubblica di scrittura né apertura di porte o nuovo server richiesta. Esempio concettuale, non codice già disponibile:

```python
class Connector:
    def capabilities(self) -> Capabilities: ...
    def acquire(self, task: AcquisitionTask, ctx: AcquisitionContext) -> AcquisitionResult: ...

class Orchestrator:
    def plan(self, scope: Scope, state: OperationalState) -> list[AcquisitionTask]: ...
    def run(self, plan: list[AcquisitionTask]) -> RunReport: ...
```

Il task contiene connector_id, fonte, capacità, stagione/perimetro e budget. Il contesto espone solo fetch controllato, clock, logger, cache autorizzata, input immutabili e cancellazione. Il risultato contiene osservazioni strutturate, esito, motivazione, metriche e riferimenti alla provenienza, non commit Git o modifiche al catalogo. Non consentire bypass del fetch controllato. Adapter esistenti possono essere avvolti progressivamente senza riscrivere i parser.

Le osservazioni riportano almeno fonte e connettore, URL, timestamp, versione del parser, riferimento/digest dell'evidenza, tipo di prova e fatti normalizzati. Separare le osservazioni dagli ID canonici: non allocare ID nei worker. Contratto idempotente e schema con compatibilità esplicita, validazione anche al confine di import. L'eventuale errore di un adapter inatteso viene registrato come errore software e isolato; non è successo né assenza di eventi.

## 5. Stati, sospensione e riattivazione

| Dimensione | Stati indicativi | Regola |
| --- | --- | --- |
| Amministrativa | enabled, disabled, retired | Modifica versionata e auditabile; mai riabilitata automaticamente |
| Autorizzazione fonte | approved, pending, blocked | Prevale sempre; robots e condizioni controllate per URL |
| Operativa | ready, running, degraded, cooling_down, half_open | Stato tecnico indipendente dalla policy |
| Esito unità | success, no_change, partial, unavailable, invalid, blocked, skipped, software_error | Distinguere assenza di novità da impossibilità di osservare |

Circuit breaker per connettore, con stato persistente tra esecuzioni: errori temporanei classificati, soglia configurabile, backoff limitato con jitter, tentativo singolo di verifica in half_open, ritorno a ready dopo successo. Parametri iniziali da validare con misure in A6 (non valori già approvati). Rispettare Retry-After e limiti del dominio. Un guasto comune al dominio può imporre pausa condivisa; non penalizzare altri domini. Un divieto esplicito, autorizzazione assente o robots non verificabile non è un errore da aggirare con retry aggressivi: nessuna acquisizione vietata; un nuovo controllo di policy deve precedere ogni ripresa. Errori di parser persistenti richiedono diagnosi/test prima della riabilitazione del parser. Nessuna riaccensione automatica di un connettore amministrativamente disabilitato o ritirato.

## 6. Pianificazione, parallelismo e limiti

- Piano deterministico per esecuzione, filtrabile per ente, connettore, capacità, fonte o stagione; non eseguire unità disabilitate o non ammissibili. Rollover è una capacità generale.
- Dipendenze esplicite, per esempio indice -> dettaglio -> corroborazione; indipendenti in parallelo. Un figlio privo di prerequisito valido viene saltato con causa, non segnato come guasto autonomo.
- Pool limitato a livello globale e per dominio, con frequenza per URL, limiti HTTP, timeout, dimensione massima, redirect e robots invariati. Iniziare prudentemente; misurare prima di aumentare la concorrenza. Coordinare budget anche tra acquisizioni indipendenti; se non è possibile farlo con certezza, serializzare gli accessi allo stesso dominio.
- Priorità dinamica per novità, scadenze stagionali, lacune e anzianità dell'ultimo successo, con quota anti-starvation per le altre fonti. La configurazione non deve creare privilegi hardcoded nel workflow.
- Cache per URL/policy/versione del parser e osservazione fresca, con riuso solo quando compatibile. Le richieste fallite non si trasformano in cache di successo. Retry selettivi con budget totale per job e per unità; nessun ciclo infinito o nuova acquisizione nazionale per un errore locale.
- Persistenza degli esiti e checkpoint a livello di unità/lotto, prima delle fasi costose. Il coordinatore può raggruppare scritture per limitare commit e overhead, ma non scartare risultati in caso di guasto successivo. Timeout e cancellazione devono conservare i risultati completati; dichiarare esplicitamente l'eventuale perdita di lavoro solo in memoria.

## 7. Deposito, riconciliazione e pubblicazione

Riutilizzare i registri di candidati/evidenze, i checkpoint, l'handoff e il motore offline introdotti nel refactoring precedente. Evolvere verso un journal versionato/idempotente per unità, con identità dell'osservazione, origine, revisione di configurazione/codice e stato di consegna. L'handoff di un run differito deve restare disponibile anche dopo una seconda contesa, con retention documentata e coda di recupero; non limitarsi alla memoria del runner. Definire la persistenza effettiva e i limiti di retention prima di promettere durabilità.

In caso di errore, mantenere il catalogo precedente e importare le evidenze indipendenti compatibili sul main corrente. Non rigiocare ID o snapshot canonici obsoleti, non eseguire force push. Se una fonte o policy è cambiata, conservare l'evidenza con motivo di revisione. Risolvere conflitti per produzione/recita e provenienza senza cancellazioni per omissione. Non derivare un annullamento da errore di fetch. L'atomicità di una pagina/produzione con date discordanti resta vincolante.

Le proposte di nuove date del collettore giornaliero dovranno diventare evidenze/proposte riconciliabili, non mutazioni autonome di dati canonici. Ogni pubblicazione deve passare dagli stessi controlli di identificazione, deduplicazione, integrità referenziale, programmi composti, provenienza, orari e policy editoriali. Manifest e blob immutabili nello stesso commit; no-op senza commit inutile. Coordinare gli scrittori tra workflow mediante un lock/compare-and-swap e recovery limitato; i worker non devono aspettare inutilmente la pubblicazione. Conservare possibilità di pubblicazione anticipata per le evidenze già valide.

## 8. Diagnostica e governo granulare

Ogni tentativo registra run_id/task_id, connector_id, fonte, stagione, capacità, versione del parser, stato amministrativo/autorizzazione, esito tecnico, causa classificata, durata, richieste HTTP, cache hit, retry, prossima verifica, ultimo tentativo/successo, stato del circuito e numero di osservazioni. Distinguere osservazioni acquisite, accettate, in revisione, già note, produzioni/recite effettivamente pubblicate e differimenti. Misurare separatamente coda, acquisizione, riconciliazione, validazione e pubblicazione. Aggregare per teatro/festival e dominio senza duplicare recite o confondere successo tecnico con completezza di stagione.

Il centro di governo dovrà mostrare stato, dipendenze, storico, causa e azioni ammissibili per connettore; nessuna azione di riattivazione bypassa l'approvazione o i test. Il pubblico non deve ricevere stack trace, credenziali, HTML originale o dettagli interni non necessari. Log e artefatti con limiti di dimensione e retention. Gli esiti reali devono rimanere distinguibili da quelli simulati nei test.

## 9. Onboarding e migrazione

Per aggiungere una fonte: (1) approvare perimetro/policy; (2) scegliere o implementare adapter registrato; (3) dichiarare capacità, relazioni, priorità e fallback; (4) collaudare con fixture reali autorizzate e casi negativi; (5) registrare e abilitare. Nessuna modifica al workflow o al core per un adapter conforme. Un nuovo tipo di capacità richiede invece evoluzione versionata del contratto.

San Carlo (fonti complementari e riscontri ufficiali), Rovigo (URL diretti e corroborazione), Roma (priorità dettagli), Firenze (calendario mensile), Petruzzelli e Livorno (riparazioni storiche) non devono essere eccezioni nell'orchestratore. Le correzioni di dati storici sono migrazioni idempotenti o regole di riconciliazione, non retry permanenti di un connettore. Mantenere tutti i gate di verifica esistenti; non trattare un aggregatore come fonte ufficiale. Migrare anche tutti gli altri adapter in inventario. Verificare equivalenza per ciascuna capacità, senza doppia acquisizione live o doppia pubblicazione: usare fixture, replay delle osservazioni autorizzate e confronto offline degli output.

## 10. Piano A1–A8 e criteri di accettazione

Tutti i lotti sono **da implementare/validare**; il refactoring precedente costituisce baseline riutilizzabile, non prova del completamento di questi requisiti. PR incrementali con test e collaudo; non sostituire i tracker F2 esistenti con duplicati.

| Lotto | Deliverable | Criteri verificabili |
| --- | --- | --- |
| A1 | Contratto comune e schemi versionati | Validazione input/output; adapter fixture; nessuna scrittura canonica da worker; errori distinti |
| A2 | Registro e inventario unificato | Tutte le fonti mappate senza perdita di autorizzazioni; N connettori per ente, molti-a-molti; enable/disable/retire indipendenti; dipendenze validate |
| A3 | Orchestratore seriale e integrazione offline | Piano deterministico, filtri, esiti e dipendenze; nessun nome teatro nel core; riuso dei gate esistenti |
| A4 | Migrazione progressiva degli adapter | Equivalenza semantica per ogni capacità; nessun ID perso/riassegnato; fallback e correzioni storiche preservati; parità con inventario |
| A5 | Isolamento e deposito duraturo | Guasto/timeout di una unità non perde le altre; riavvio, contesa, replay idempotente, recupero senza rete; conflitti conservati |
| A6 | Parallelismo, limiti e circuit breaker | Concorrenza globale/per dominio misurata; rispetto robots/budget; cooldown/half_open automatici, disabilitazione manuale rispettata; anti-starvation |
| A7 | Workflow e diagnostica | Niente step per singoli teatri; scrittore centrale coordinato; pubblicazione anticipata e checkpoint mantenuti; diagnostica per connettore, aggregazioni e runbook |
| A8 | Collaudo end-to-end | Replay equivalente, verifica hash/ID/contenuti, fault injection, misure comparabili su più run (durata, richieste, cache, errori, throughput, completezza); live e rollback |

Gate di rilascio: nessuna perdita di funzionalità o evidenza recuperabile, nessuna regressione di policy o integrità, nessuna doppia recita da fonti multiple. Non misurare prestazioni soltanto confrontando un run riuscito con uno fallito o usando tempi di coda come durata di acquisizione. Confrontare stessi perimetri e condizioni, riportando differenze.

## 11. Baseline operativa del 2 dicembre 2026

L'esecuzione [46978227388](https://github.com/jeckodevelopment/opera-atlas/actions/runs/46978227388) ha completato l'acquisizione ma fallito un test finale che ereditava lo stato operativo di differimento del runner. Il job offline di recupero ha importato 37 record candidati e 23 record di evidenza, nessuno trattenuto per conflitto, e il push è riuscito. Non sono necessariamente nuove opere o recite. Tempo complessivo registrato 18m55s contro 29m31s della precedente esecuzione di confronto [46936307056](https://github.com/jeckodevelopment/opera-atlas/actions/runs/46936307056): entrambi i run hanno avuto una validazione finale fallita; differenza indicativa, non benchmark controllato. Conservare questi esiti come baseline storica, non come KPI permanenti.


## Coordinamento incrementale dei publisher (30 dicembre 2026)

I job di pubblicazione offline delle candidate, recupero del catalogo,
copertine e indice di integrazione condividono la coda
`atlas-canonical-publication` a livello di job, con `queue: max`:
le richieste di publisher in attesa non si sostituiscono a vicenda. La
scansione nazionale, health e dettagli conservano i propri gruppi; restano
validi il confronto su main e il recupero dei checkpoint, anche in caso
di modifiche esterne o coda satura. Non si introduce un lock durante
l'intera scansione nazionale. Le sole osservazioni diagnostiche
indipendenti elencate in `safe_push_catalog` non invalidano un commit
canonico disgiunto; un aggiornamento concorrente dello stesso file
non viene mai sovrascritto. È un passo verso A7, non l'estrazione
completa dei checkpoint dei worker nello scrittore unico.

### Castello Festival, Padova (31 December 2026)

The independent season review found an omitted integral concert performance of
*Cavalleria rusticana* (Pietro Mascagni), 29 July 2026, 21:15, Piazza Eremitani.
The festival [event detail](https://www.castellofestival.it/eventi/2026-07-29-cavalleria-rusticana/)
and the municipality [individual event](https://padovacultura.padovanet.it/it/attivita-culturali/cavalleria-rusticana-0)
agree on the time; the municipality's later
[season notice](https://padovacultura.padovanet.it/it/attivita-culturali/stagione-lirica-di-padova-2026)
explicitly confirms that the July performance took place at the outdoor venue.
The general festival announcement's earlier 21:30 does not supersede the
individual ticketed event. The regular indoor Teatro Verdi schedule is
unchanged. Monitor the festival's permanent programme (not its 2026
repertoire); the physical venue and explicit genre/composer/date evidence
must come from the event, never from a fallback venue, ticket office or
URL slug.
