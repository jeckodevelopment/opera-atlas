# Opera+ Atlas — registro di riconciliazione requisiti 1.0.0

> Audit aggiornato il 3 dicembre 2026. Riconciliazione implementativa; collaudi manuali separati. Roadmap: [PROJECT_PLAN.md](PROJECT_PLAN.md). I dati operativi correnti si leggono dai feed pubblicati e dai workflow, non dagli snapshot contenuti nelle issue.

## Criteri di classificazione

- **Implementazione esistente, non verificata:** una funzione, un parser o una pagina è presente, ma i test/casi di accettazione dell'issue non sono tutti attestati. Non chiudere come `completed`.
- **Da completare:** resta almeno un criterio oggettivamente non soddisfatto.
- **Da verificare per chiusura:** il comportamento risulta costruito; servono verifica test/integrità e link a evidenze prima di chiudere.
- **Tracker aggregato:** issue che coordina sottosistemi e anomalie, da mantenere senza duplicarne il lavoro in issue pilota.
- **Duplicato amministrativo:** possibile chiusura `duplicate` soltanto dopo aver copiato i requisiti residui nel tracker vivo. Non significa funzionalità completata.

## Registro delle issue e stato implementativo

| Issue | Fase | Ruolo/stato di audit | Verifica / passo necessario |
| --- | --- | --- | --- |
| [#1](https://github.com/jeckodevelopment/opera-atlas/issues/1) | F1 | Da completare | Censimento e policy fonte/venue/festival per l'intera rete, con timestamp e casi controversi. Coordinare i dati con #178 e #679. |
| [#2](https://github.com/jeckodevelopment/opera-atlas/issues/2) | F1 | Chiusa (audit precedente) | Schema e migrazioni: evidenze nell'audit precedente. |
| [#3](https://github.com/jeckodevelopment/opera-atlas/issues/3) | F1 | Chiusa (audit precedente) | Identità e deduplicazione: evidenze nell'audit precedente. |
| [#4](https://github.com/jeckodevelopment/opera-atlas/issues/4) | F2 | Implementata, chiusura proposta | Parser, fixture, idempotenza e provenienza; PR #35; copertura continuativa #178. |
| [#5](https://github.com/jeckodevelopment/opera-atlas/issues/5) | F2 | Implementata, chiusura proposta | PR #70, #608, #896; tour, sedi, deduplicazione e rollover; copertura #178/#730. |
| [#6](https://github.com/jeckodevelopment/opera-atlas/issues/6) | F2 | Da verificare / completare | Refresh schedulato, retry, audit, last-known-good, annullamenti, rinvii, guasto di fonte, assenza cancellazioni silenziose; prove end-to-end. |
| [#7](https://github.com/jeckodevelopment/opera-atlas/issues/7) | F3 | Implementata, chiusura proposta | PR #44, #929, #917; CI e smoke pubblico storico. Collaudi manuali separati. |
| [#8](https://github.com/jeckodevelopment/opera-atlas/issues/8) | F3 | Fuori perimetro 1.0.0, chiusura not planned proposta | Decisione approvata 3/12; PR #94 ha rimosso mappa schematica. Conservare ricerca geografica opt-in e indicazioni esterne; Leaflet non implementato. |
| [#9](https://github.com/jeckodevelopment/opera-atlas/issues/9) | F4 | Implementata, chiusura proposta | Osservatorio ed Esplora, KPI, confronti, rare, CSV/PDF, metodologia. PR #780/#901/#904/#905/#908/#917. |
| [#10](https://github.com/jeckodevelopment/opera-atlas/issues/10) | F4 | Da verificare / completare | Test, release SemVer, quality gates, diritti/licenze, rollback, deployment e collaudi/documentazione. |
| [#178](https://github.com/jeckodevelopment/opera-atlas/issues/178) | F2 | Tracker nazionale | Copertura effettiva per tutte le sedi e stagioni, continuità pluriennale. Include il sottoinsieme storico delle otto fonti di #53. |
| [#679](https://github.com/jeckodevelopment/opera-atlas/issues/679) | F2 | Tracker tecnico | Anomalie scan/index e gestione delle future stagioni: distinguere fetch, parser, policy e assenza di programma. |
| [#685](https://github.com/jeckodevelopment/opera-atlas/issues/685) | F2 | Tracker riconciliazione | Candidati residui, prove, pubblicazione automatica, coverage e differenze per sede; ha assorbito #320. |
| [#730](https://github.com/jeckodevelopment/opera-atlas/issues/730) | F2/F3 | Tracker festival | Copertura edizioni italiane e relazioni festival–produzione–venue; feed automatico e directory senza schede vuote. Parte pubblica in F3, ingestione in F2. |

| [#738](https://github.com/jeckodevelopment/opera-atlas/issues/738) | F2 | Tracker orchestrazione | Checkpoint e separazione acquisizione/pubblicazione, coordinare #6. |
| [#806](https://github.com/jeckodevelopment/opera-atlas/issues/806) | Evoluzione | Aperta | Identità di stagione e inaugurazioni. |
| [#833](https://github.com/jeckodevelopment/opera-atlas/issues/833) | Integrazione | Aperta | Export Joomla e registro ritratti; fuori da questo audit. |

**Censimento prima della riconciliazione (3/12):** 15 issue aperte, 8 originarie. Proposta: #4/#5/#7/#9 completed, #8 not planned dopo merge e verifica; restano 10 issue se tutte le chiusure sono eseguite. Non è una percentuale di completamento software.

## Duplicati amministrativi consolidati

| Issue chiusa | Motivo | Requisiti trasferiti |
| --- | --- | --- |
| [#320](https://github.com/jeckodevelopment/opera-atlas/issues/320) | `duplicate`: vecchia coda di riconciliazione | [#685](https://github.com/jeckodevelopment/opera-atlas/issues/685): checkpoint nazionale, motivazioni, idempotenza, pubblicazione automatica, audit |
| [#53](https://github.com/jeckodevelopment/opera-atlas/issues/53) | `duplicate`: perimetro delle otto fonti pilota oggi contenuto nel nazionale | [#178](https://github.com/jeckodevelopment/opera-atlas/issues/178): otto fonti obbligatorie, confronti cartellone/recite, tour, cancellazioni, tempi ignoti, prove per fonte; ROF anche #730 |

## Sequenza operativa di verifica

1. **F1:** eseguire e documentare verifiche su #2 e #3; risolvere eventuali gap come interventi unitari, con collaudi manuali separati. Completare registro #1 in relazione alla piattaforma nazionale.
2. **F2:** verificare #4/#5 come evidenza storica, non come nuovi progetti di singolo teatro; #6 per l'orchestrazione; monitorare #178/#679/#685 in modo aggregato, con baseline automatica e motivazioni.
3. **F3:** conservare regressioni #7, registrare #8 fuori perimetro e completare #730.
4. **F4:** mantenere regressioni #9 e completare #10 fino alla release 1.0.0.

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

#1, #6, #10 e tracker successivi restano aperti. Feed 3/12: 74 sedi, 72 operative, 2 configurate non operative e nessuna priva di connettore. Non prova accettazione F1 né copertura nazionale.
