# Opera+ Atlas — registro di riconciliazione requisiti 1.0.0

> Audit aggiornato il 4 dicembre 2026. Riconciliazione implementativa; collaudi manuali separati. Roadmap: [PROJECT_PLAN.md](PROJECT_PLAN.md). I dati operativi correnti si leggono dai feed pubblicati e dai workflow, non dagli snapshot contenuti nelle issue.

## Criteri di classificazione

- **Implementazione esistente, non verificata:** una funzione, un parser o una pagina è presente, ma i test/casi di accettazione dell'issue non sono tutti attestati. Non chiudere come `completed`.
- **Da completare:** resta almeno un criterio oggettivamente non soddisfatto.
- **Da verificare per chiusura:** il comportamento risulta costruito; servono verifica test/integrità e link a evidenze prima di chiudere.
- **Tracker aggregato:** issue che coordina sottosistemi e anomalie, da mantenere senza duplicarne il lavoro in issue pilota.
- **Duplicato amministrativo:** possibile chiusura `duplicate` soltanto dopo aver copiato i requisiti residui nel tracker vivo. Non significa funzionalità completata.

## Registro delle issue e stato implementativo

| Issue | Fase | Ruolo/stato di audit | Verifica / passo necessario |
| --- | --- | --- | --- |
| [#1](https://github.com/jeckodevelopment/opera-atlas/issues/1) | F1 | Chiusa `completed` | Censimento originario implementato; #1011. Casi incerti e copertura continuativa #178/#679/#730; collaudi e policy non attestati in #1015. |
| [#2](https://github.com/jeckodevelopment/opera-atlas/issues/2) | F1 | Chiusa (audit precedente) | Schema e migrazioni: evidenze nell'audit precedente. |
| [#3](https://github.com/jeckodevelopment/opera-atlas/issues/3) | F1 | Chiusa (audit precedente) | Identità e deduplicazione: evidenze nell'audit precedente. |
| [#4](https://github.com/jeckodevelopment/opera-atlas/issues/4) | F2 | Chiusa `completed` | Parser, fixture, idempotenza e provenienza; PR #35; copertura continuativa #178. |
| [#5](https://github.com/jeckodevelopment/opera-atlas/issues/5) | F2 | Chiusa `completed` | PR #70, #608, #896; tour, sedi, deduplicazione e rollover; copertura #178/#730. |
| [#6](https://github.com/jeckodevelopment/opera-atlas/issues/6) | F2 | Chiusa `completed` | Pipeline schedulata/manuale, log, esiti, retry, cache, variazioni e salvaguardie; evoluzione #738, collaudi residui #1015. |
| [#7](https://github.com/jeckodevelopment/opera-atlas/issues/7) | F3 | Chiusa `completed` | PR #44, #929, #917; CI e smoke pubblico storico. Collaudi manuali separati. |
| [#8](https://github.com/jeckodevelopment/opera-atlas/issues/8) | F3 | Chiusa `not_planned` | Decisione approvata 3/12; PR #94 ha rimosso mappa schematica. Conservare ricerca geografica opt-in e indicazioni esterne; Leaflet non implementato. |
| [#9](https://github.com/jeckodevelopment/opera-atlas/issues/9) | F4 | Chiusa `completed` | Osservatorio ed Esplora, KPI, confronti, rare, CSV/PDF, metodologia. PR #780/#901/#904/#905/#908/#917. |
| [#10](https://github.com/jeckodevelopment/opera-atlas/issues/10) | F4 | Chiusa `completed` (riconciliazione implementativa) | #1014: CI, feed statici, sicurezza, deployment e documentazione; verifiche residue e rilascio effettivo trasferiti a #1015. |
| [#178](https://github.com/jeckodevelopment/opera-atlas/issues/178) | F2 | Tracker nazionale | Copertura effettiva per tutte le sedi e stagioni, continuità pluriennale. Include il sottoinsieme storico delle otto fonti di #53. |
| [#679](https://github.com/jeckodevelopment/opera-atlas/issues/679) | F2 | Tracker tecnico | Anomalie scan/index e gestione delle future stagioni: distinguere fetch, parser, policy e assenza di programma. |
| [#685](https://github.com/jeckodevelopment/opera-atlas/issues/685) | F2 | Tracker riconciliazione | Candidati residui, prove, pubblicazione automatica, coverage e differenze per sede; ha assorbito #320. |
| [#730](https://github.com/jeckodevelopment/opera-atlas/issues/730) | F2/F3 | Tracker festival | Copertura edizioni italiane e relazioni festival–produzione–venue; feed automatico e directory senza schede vuote. Parte pubblica in F3, ingestione in F2. |
| [#738](https://github.com/jeckodevelopment/opera-atlas/issues/738) | F2 | Tracker orchestrazione | Evoluzione architetturale autonoma: checkpoint, isolamento, separazione acquisizione/pubblicazione, lotti A1–A8. |
| [#806](https://github.com/jeckodevelopment/opera-atlas/issues/806) | Evoluzione | Aperta | Identità di stagione e inaugurazioni. |
| [#833](https://github.com/jeckodevelopment/opera-atlas/issues/833) | Integrazione | Aperta | Export Joomla e registro ritratti; fuori da questo audit. |

**Censimento 4/12 dopo riconciliazione:** tutte le 10 issue originarie chiuse (9 completed, 1 not planned). Restano 8 tracker complessivi, incluso #1015 per i collaudi e il rilascio. Non è una percentuale di completamento software.

## Duplicati amministrativi consolidati

| Issue chiusa | Motivo | Requisiti trasferiti |
| --- | --- | --- |
| [#320](https://github.com/jeckodevelopment/opera-atlas/issues/320) | `duplicate`: vecchia coda di riconciliazione | [#685](https://github.com/jeckodevelopment/opera-atlas/issues/685): checkpoint nazionale, motivazioni, idempotenza, pubblicazione automatica, audit |
| [#53](https://github.com/jeckodevelopment/opera-atlas/issues/53) | `duplicate`: perimetro delle otto fonti pilota oggi contenuto nel nazionale | [#178](https://github.com/jeckodevelopment/opera-atlas/issues/178): otto fonti obbligatorie, confronti cartellone/recite, tour, cancellazioni, tempi ignoti, prove per fonte; ROF anche #730 |

## Sequenza operativa di verifica

1. **F1:** #1–#3 chiuse per il perimetro implementativo originario. Verifiche manuali e condizioni d'uso non attestate restano nel dossier #1015; copertura e anomalie nei tracker continuativi.
2. **F2:** #4/#5 chiuse, #6 riconciliata come requisito originario implementato; #738 per evoluzione dell'orchestrazione. Monitorare #178/#679/#685/#730 senza duplicazioni.
3. **F3:** conservare regressioni #7, registrare #8 fuori perimetro e completare #730.
4. **F4:** mantenere regressioni #9 e completare #1015 fino alla release 1.0.0.

## Evidence gate per chiusura

Per chiudere una issue `completed` riportare almeno: commit/PR di implementazione, test pertinenti superati, fonte o fixture di verifica, confronto con ciascun acceptance criterion, stato dei collaudi manuali e aggiornamento documentazione. Non chiudere automaticamente su numero di linee di codice, esistenza della pagina, scansione `success` o generica presenza di un adapter. Per chiusura `duplicate` riportare esplicitamente il tracker che conserva i criteri non ancora soddisfatti.

## Evidenze di riconciliazione — 3 dicembre 2026

PR mergiate e run CI conclusi con successo letti da Actions; nessuna nuova esecuzione della suite in questa sessione. Collaudi manuali separati.

| Issue | Riscontri rispetto all'acceptance | CI storica riuscita | Residuo |
| --- | --- | --- | --- |
| #4 | `opera_atlas/regio_parser.py`, `tests/test_ingestion.py` (date, idempotenza, approvazione, provenienza, esclusione balletto), `tests/test_regio_page_evidence.py` (recite e intervalli), `docs/REGIO_CONNECTOR.md`; #35 confronta nove opere con pagine ufficiali e monitoraggio robots-gated. Feed source-automation: nove scansioni Regio success il 3/12. | [44793520113](https://github.com/jeckodevelopment/opera-atlas/actions/runs/44793520113) | Copertura continuativa #178. |
| #5 | `opera_atlas/operalombardia_calendar.py`, `opera_atlas/pesaro_rof.py`, `tests/test_pesaro_rof.py`, `docs/CIRCUIT_EQUIVALENCE.md`; #70 auto-promozione e idempotenza per sede, #608 edizioni e rollover, #896 regressione dittico Brescia; feed 3/12 circuito e ROF success. | [44820780211](https://github.com/jeckodevelopment/opera-atlas/actions/runs/44820780211), [45063974242](https://github.com/jeckodevelopment/opera-atlas/actions/runs/45063974242), [45684319777](https://github.com/jeckodevelopment/opera-atlas/actions/runs/45684319777) | Copertura ed edizioni future #178/#730. |
| #7 | `site/index.html`, `site/app.js`, `site/detail.js`, `site/catalog-client.js`: filtri data/regione/teatro/compositore, elenco/calendario, stati vuoti, orario ignoto, fonti e biglietti, URL condivisibili e catalogo reale; #929 directory e SEO; #917 smoke pubblico mobile, caricamento e route. | [46211590889](https://github.com/jeckodevelopment/opera-atlas/actions/runs/46211590889), [46084543526](https://github.com/jeckodevelopment/opera-atlas/actions/runs/46084543526), [46084543571](https://github.com/jeckodevelopment/opera-atlas/actions/runs/46084543571) | Nuovo audit visivo, tastiera e accessibilità complessiva non eseguito; conservare nel piano F3 e collaudo #10. |
| #8 | #94 rimozione renderer schematico e test obsoleti; conserva elenco/calendario, ricerca raggio, geolocalizzazione esplicita e indicazioni. Leaflet/OSM non implementato; decisione di escluderlo dalla 1.0.0 approvata 3/12. | [44831996457](https://github.com/jeckodevelopment/opera-atlas/actions/runs/44831996457) | Eventuale reintroduzione richiede nuovo requisito. |
| #9 | `observatory/index.html` metodologia, classifiche e rare; `observatory-explore/engine.js` KPI canonici, filtri periodo/stagione/regione e stati; `analysis.js` aggregazioni e rare 1–3; #905 CSV/PDF, #908 parità; `tests/observatory_explore_engine.cjs` fixture, date, duplicati rifiutati, programmi composti, annullati/rinviati, zero risultati; `docs/OBSERVATORY_EXPLORE.md` contratto. | [45809972397](https://github.com/jeckodevelopment/opera-atlas/actions/runs/45809972397), [45827821974](https://github.com/jeckodevelopment/opera-atlas/actions/runs/45827821974), [46084543571](https://github.com/jeckodevelopment/opera-atlas/actions/runs/46084543571) | Collaudo grafico e verifica periodica; KPI del campione osservato, non completezza nazionale. |

## Riconciliazione F1/F2 — 4 dicembre 2026

**#1:** chiusa il 4/12 con decisione del proprietario. PR #1011, CI [47343545935](https://github.com/jeckodevelopment/opera-atlas/actions/runs/47343545935); 74 sedi, 19 organizzazioni, 107 fonti, 73 sedi operative e nessuna senza connettore nel checkpoint 4/12. Casi incerti conservati; non prova di completezza perpetua o di termini verificati. #1012 chiusa senza merge. Campione manuale regionale e condizioni d'uso residue trasferiti a #10 e successivamente a #1015; copertura e anomalie a #178/#679/#730.

**#6:** criterio originario distinto dal refactoring #738. Riscontri sul codice corrente, senza attestare una nuova esecuzione dei test:

| Acceptance #6 | Evidenza |
| --- | --- |
| Schedule e dispatch manuale | `.github/workflows/refresh-catalog.yml` (schedule, workflow_dispatch) |
| Log per fonte, esito e report errori | `data/season-index-health.json`, `data/catalog-source-health.json`, `public/catalog/source-automation.json`, `scripts/pipeline_operations_health.py` |
| Timeout e retry controllato | `opera_atlas/controlled_fetch.py` (12 s, retry limitato su guasti transitori, nessun bypass di policy); `tests/test_bounded_catalog_retry.py` |
| Caching e recupero | checkpoint e job recover_from_checkpoint nel refresh, `tests/test_independent_cached_feed.py`; riutilizzo di evidenze, non cache HTTP universale |
| Variazioni, annullamenti e rinvii | `opera_atlas/changes.py`, `opera_atlas/incremental.py`, `docs/REGIO_CONNECTOR.md`: transizioni con prova, modifiche in review, no cancellazione per omissione |
| Run positivo, variazione e guasto isolato | `tests/test_scan.py`, `tests/test_batch.py` (savepoint), `tests/test_incremental.py` (date cambiate, snapshot vuoti, date scomparse, ID stabili) |

Il runbook operativo di riferimento è la sezione F2 del piano, con procedura di recupero e riscontri nei documenti di deployment e del connettore. Il collaudo end-to-end con timeout/annullamento e fonte singola indisponibile resta nel dossier #1015; l'isolamento completo, i budget/cache per unità e replay duraturo sono requisiti evolutivi #738/A1–A8, non prerequisiti retroattivi della #6. #6 chiusa dopo merge #1013 (CI 47355876215); #1015 e tracker continuativi restano aperti. Il dossier di rilascio è in [RELEASE_READINESS.md](RELEASE_READINESS.md).

## Chiusura della riconciliazione originaria — 4 dicembre 2026

#10 chiusa con approvazione del proprietario dopo #1014 (commit `4f4d9f82`, CI [47359553550](https://github.com/jeckodevelopment/opera-atlas/actions/runs/47359553550)). Tutti i residui sono conservati nel tracker [#1015](https://github.com/jeckodevelopment/opera-atlas/issues/1015), stesso milestone, e nel dossier. Nessuna attestazione di lint completo, collaudi manuali, licenza generale o release effettiva. Restano autonomi #178/#679/#685/#730/#738/#806/#833.
