# Dossier di rilascio 1.0.0 — #1015 (residui #10)

Stato: preparazione, 4 dicembre 2026. Nessun tag o rilascio creato. Il dossier distingue i controlli implementati da quelli effettivamente eseguiti sul candidato. I tracker #178, #679, #685, #730 e #738 sono attività di copertura, qualità e refactoring; non diventano automaticamente nuovi criteri originari di #10.

## Matrice di accettazione

| Criterio | Evidenza esistente | Residuo |
| --- | --- | --- |
| CI unit test e validazione schema | `.github/workflows/python-tests.yml`: preflight catalogo, indice integrazione, unittest, test checkpoint differiti | Verificare CI del commit candidato; lint generale separato non attestato |
| Packaging dati statici | `scripts/catalog_finalize.py`, `scripts/publish_catalog_v2.py`, `scripts/publish_integration_index.py`; preflight deploy con check dei feed | Riprodurre build sul candidato, registrare digest/commit |
| Sicurezza e diritti | `opera_atlas/controlled_fetch.py`, `scripts/atlas_media_policy.py`, `docs/MEDIA_LOCALIZATION.md`, allowlist e confinamento SFTP | Verifica condizioni d'uso e casi controversi; riesaminare asset senza prova; decisione del proprietario sulla licenza del codice, senza attribuirne una arbitrariamente |
| Deployment configurabile | `.github/workflows/deploy-atlas.yml`, `scripts/deploy_atlas_sftp.py`, `docs/DEPLOY_OPERA_PLUS.md` | Verificare pubblicazione HTTPS e recupero; rename per file e journal non sono rollback globale |
| Documentazione | README, piano, registro, guida deployment, questo dossier e CHANGELOG | Allineare note alla versione effettivamente approvata |
| SemVer e release note | `docs/CONTRIBUTING.md`, `CHANGELOG.md` Unreleased | Approvazione, tag e note effettive solo al rilascio |

## Piano di collaudo

Usare un checkout isolato del commit candidato; le prove con fixture non devono alterare i dati pubblici o usare credenziali reali. Registrare per ogni caso commit, data, risultato, riferimento al run o evidenza manuale, e responsabile. Non trasformare i casi non eseguiti in successi.

| ID | Prova | Evidenza/risultato atteso | Stato iniziale |
| --- | --- | --- | --- |
| CI-01 | PR e suite completa | Python tests, preflight e regressioni verdi | Da verificare sul candidato |
| CI-02 | Build dei feed statici e check | Digest coerenti, schema e riferimenti canonici validi | Da verificare sul candidato |
| CI-03 | Controlli sintattici/lint e schema | Nessun errore; distinguere controlli esistenti da eventuali lacune | Da verificare |
| F1-01 | Campione manuale per ogni regione e casi controversi | URL, calendario, sede/organizzatore, policy, timestamp; incerti marcati | Manuale pendente |
| F1-02 | Condizioni d'uso e asset | Diritti, attribuzioni, accesso e casi non attestati documentati | Pendente |
| F2-01 | Run positivo | Evidenze acquisite, log e feed coerenti | Da verificare sul candidato |
| F2-02 | Timeout e fonte singola indisponibile | Errore isolato, nessuna cancellazione silenziosa, last-known-good | Fixture e verifica end-to-end pendenti |
| F2-03 | Variazione data, annullamento/rinvio | Solo prove ufficiali, nessuna duplicazione o annullamento per omissione | Fixture e verifica end-to-end pendenti |
| F2-04 | Pubblicazione interrotta | Recupero da checkpoint/journal, nessuna modifica estranea | Da verificare senza alterare produzione |
| F3-01 | Portale pubblico desktop/mobile e tastiera | Filtri, elenco/calendario, zero risultati, orario ignoto, deep link e fonti | Manuale pendente |
| F3-02 | Schede e immagini | Opera, compositore, sede, produzione, festival, crediti e fallback | Manuale pendente |
| F4-01 | Osservatorio ed Esplora | KPI coerenti, filtri, metodologia, rarità, CSV/PDF | Manuale pendente |
| DEP-01 | HTTPS e deploy | URL canonici, asset, rewrite e dati separati | Da verificare sul candidato |

Lo smoke storico #917 (run 46084543571) e la CI storica #1013 (run 47355876215) sono evidenze pregresse, non attestazioni del futuro candidato. I casi F1/F2 conservano i collaudi trasferiti dalle issue #1 e #6. Per i risultati già disponibili consultare il registro dei requisiti.

## Procedura di rilascio

1. Completare i controlli del candidato e annotare i rischi residui; l'utente svolge i collaudi manuali separatamente.
2. Approvare il perimetro e il commit da rilasciare; risolvere eventuali blocker effettivi. Nessun tag automatico da un semplice aggiornamento dei dati.
3. Aggiornare CHANGELOG, note SemVer e riferimento immutabile al commit; creare il tag/release 1.0.0 solo dopo approvazione.
4. Usare il publisher esistente e la guida DEPLOY_OPERA_PLUS; verificare HTTPS, manifest e asset. Non pubblicare dati tramite SFTP né avviare un deploy estraneo.
5. In caso di errore, interrompere la promozione, conservare evidenze e utilizzare il recupero documentato. Non dichiarare rollback globale automatico; per un ritorno a una revisione precedente occorre un intervento controllato e verificato.

#10 chiusa il 4/12 per riconciliazione implementativa, dopo #1014. La chiusura di [#1015](https://github.com/jeckodevelopment/opera-atlas/issues/1015) richiede una decisione sulla release e le evidenze dei criteri residui. La presente documentazione non dichiara superati i collaudi o pubblicata la versione.
