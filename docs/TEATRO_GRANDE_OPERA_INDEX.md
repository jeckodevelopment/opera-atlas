# Teatro Grande: indice ufficiale della stagione

La scansione del cartellone usa `https://teatrogrande.it/it/stagione`. Il parser raccoglie soltanto i collegamenti canonici `card-link` delle schede con categoria esatta `opera`, verifica dominio e percorso di dettaglio ufficiali e deduplica le schede ripetute per data. Concerti, danza, progetti ed eventi `educational` restano fuori dalla coda delle candidate. L'indice alimenta esclusivamente la revisione delle fonti: non pubblica recite né deduce date.

## Verifica

La fixture `tests/fixtures/teatro-grande-season.html` copre le categorie miste, le schede duplicate, i collegamenti esterni e i dettagli incompleti. Eseguire `python -m unittest tests.test_national_season_indexes -v`. Nella scansione reale, controllare `data/season-index-health.json` e `data/season-index-candidates.json`; il numero minimo di link è uno perché una stagione può presentare una sola produzione operistica pubblica.

## Comportamenti da testare

- La pagina ufficiale `/it/stagione` produce URL distinti solo per schede di categoria `opera`.
- Concerti ed eventi `educational`, inclusa Opera Domani, non diventano candidate.
- Link ripetuti per date diverse producono una sola candidata; URL esterni e schede senza dettagli validi sono scartati.
- Una struttura priva di collegamenti operistici validi o una pagina diversa dall'indice approvato viene segnalata come indice incompleto/non valido.
- L'acquisizione rimane una discovery di URL; non aggiunge o modifica recite nel catalogo.

Modifica correttiva senza variazione dell'interfaccia pubblica o dello schema dati; impatto SemVer: patch.
