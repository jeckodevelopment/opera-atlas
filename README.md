# Opera+ Atlas

Catalogo nazionale delle rappresentazioni operistiche in Italia e osservatorio statistico del progetto culturale Opera+.

**Stato:** piattaforma pubblica operativa, versione 1.0.0 in preparazione. Le dieci issue originarie sono state riconciliate e chiuse; collaudi e rilascio restano in [#1015](https://github.com/jeckodevelopment/opera-atlas/issues/1015). Il completamento implementativo dei requisiti originari non equivale al rilascio SemVer né all'esecuzione di tutti i collaudi manuali. Seguire il [piano](docs/PROJECT_PLAN.md), il [registro dei requisiti](docs/REQUIREMENTS_STATUS.md) e il [dossier di rilascio](docs/RELEASE_READINESS.md).

## Servizi

- [Atlas](https://opera.plus/atlas/): ricerca delle recite, elenco e calendario, directory e schede di opere, compositori, teatri e festival, filtri geografici e geolocalizzazione facoltativa.
- [Osservatorio](https://opera.plus/osservatorio/) e [Esplora](https://opera.plus/osservatorio/esplora/): statistiche del catalogo osservato, filtri e aggregati esportabili.
- [Centro di governo](https://jeckodevelopment.com/dev/atlas/): diagnostica separata dal portale pubblico.

La mappa interattiva Leaflet/OSM è fuori perimetro 1.0.0; restano ricerca geografica e indicazioni esterne. Non si inventano eventi, orari o attribuzioni. Una scansione riuscita non garantisce la completezza di una stagione. Una recita operistica pubblica con identità, sede e data ufficialmente verificate è ammissibile anche fuori stagione o festival; la presenza in cartellone non è un requisito.

## Architettura e dati

- Registro nazionale di sedi e fonti: `data/venue-directory.json`, `data/season-index-config.json`, `data/daily-source-config.json`. Le otto fonti in `data/sources.json` sono il seed storico SQLite, non l'inventario nazionale.
- Acquisizione controllata, riconciliazione e pubblicazione con workflow [refresh-catalog](.github/workflows/refresh-catalog.yml), checkpoint, diagnostica e protezione contro cancellazioni per omissione.
- Catalogo canonico e registro identità: `data/verified-launch-catalog.json`, `data/identity-registry.json`. Feed versionati con digest in `public/catalog/v2/`, indici editoriali e [contratto di integrazione](docs/INTEGRATION_API.md).
- Frontend statico `site/` e osservatori `observatory/`, `observatory-explore/`. I dati pubblici GitHub si aggiornano indipendentemente dal publisher frontend. Il deploy Atlas usa SFTP/22 e l'environment dedicato, non il publisher di un altro repository. Vedi [guida deployment](docs/DEPLOY_OPERA_PLUS.md).

## Sviluppo locale e qualità

Python 3.12+, SQLite con JSON1, Pillow per validazione raster; consultare i workflow per le dipendenze operative.

```bash
python -m pip install 'Pillow==12.0.0'
python -m scripts.catalog_finalize --profile preflight-ci
python -m scripts.publish_integration_index --revision "$(git rev-parse HEAD)"
python -m unittest discover -s tests -v
```

Eseguire la generazione in un checkout di lavoro isolato: modifica file generati, ma non esegue un deploy. Per inizializzare il database locale:

```bash
python -c "from opera_atlas.db import connect, migrate; c=connect('atlas.sqlite3'); migrate(c); c.close()"
python -m scripts.audit_source_registry
```

Il database locale non è un dataset pubblico. Per i test frontend usare un server HTTP locale, non `file://`; i percorsi canonici e la configurazione sono descritti nella guida di deployment. I test possono richiedere Node per gli harness JavaScript, come previsto dai singoli test.

## Operazioni e documentazione

| Argomento | Riferimento |
| --- | --- |
| Modello e persistenza | [DATA_MODEL](docs/DATA_MODEL.md), [STORAGE](docs/STORAGE.md) |
| Fonti, accesso e onboard | [SOURCE_REGISTRY](docs/SOURCE_REGISTRY.md), [SOURCE_ONBOARDING](docs/SOURCE_ONBOARDING.md) |
| Pipeline e refactoring | [PROJECT_PLAN](docs/PROJECT_PLAN.md), [CONNECTOR_ORCHESTRATION](docs/CONNECTOR_ORCHESTRATION.md) |
| UX pubblica e statistiche | [ATLAS_UI_APPROVED](docs/ATLAS_UI_APPROVED.md), [OBSERVATORY_EXPLORE](docs/OBSERVATORY_EXPLORE.md) |
| Media e diritti | [MEDIA_LOCALIZATION](docs/MEDIA_LOCALIZATION.md) |
| Deployment e rilascio | [DEPLOY_OPERA_PLUS](docs/DEPLOY_OPERA_PLUS.md), [RELEASE_READINESS](docs/RELEASE_READINESS.md), [CHANGELOG](CHANGELOG.md) |
| Contribuzione | [CONTRIBUTING](docs/CONTRIBUTING.md) |

Il controllo dell'accesso è conservativo, specifico per fonte e policy; nessuna autorizzazione implicita deriva da un URL pubblico. Conservare provenienza e diritti dei materiali, non introdurre segreti nei file pubblici. I casi incerti restano in revisione. Il progetto non dichiara una licenza generale del codice o dei materiali di terzi in assenza di una decisione esplicita.

## Storia della fase pilota

Le istruzioni e le fotografie storiche del primo catalogo del 20 novembre 2026 restano nella cronologia Git di questo README e nella [guida al connettore Regio](docs/REGIO_CONNECTOR.md). Non descrivono lo stato attuale del servizio.
