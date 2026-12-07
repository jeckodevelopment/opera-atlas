# Indicatore recite individuate / pubblicate

Feed: `public/catalog/recite-coverage.json`, rigenerato dai workflow di
pubblicazione del catalogo. La dashboard tecnica `diagnostics/index.html`
legge il feed da GitHub Raw, senza FTP per gli aggiornamenti dati.

**Pubblicate:** recite presenti nel manifesto editoriale approvato
(`data/verified-launch-catalog.json`), deduplicate per sede, giorno e ora.
**Individuate:** unione delle recite pubblicate e delle date/ore riconosciute
nei dettagli delle candidate ufficiali (`data/candidate-detail-evidence.json`).
Non confondere date delle recite, link a produzioni e titoli delle opere.

Lo stesso evento scoperto più volte conta una volta sola. Un dittico con
due opere allo stesso orario in un teatro conta una sola rappresentazione.
Un orario sconosciuto viene accoppiato a un'osservazione dello stesso giorno
solo quando non ci sono ambiguità. I luoghi omonimi non devono essere fusi:
le equivalenze di sede sono deliberate, esplicite e circoscritte alla città.
Il campo `venue_key` contiene l'ID del registro canonico quando disponibile;
per sedi non ancora registrate usa una chiave locale città/nome. Le evidenze
sono risolte tramite il risolutore delle fonti già usato dall'acquisizione o
tramite l'URL esatto di una produzione con sede concordante. Le evidenze
non attribuibili con certezza restano separate con città nulla, chiave
`unresolved:` e scope `unresolved_venue_identity`: non sono assegnate
arbitrariamente a una sede omonima e richiedono revisione. Non rappresentano
una misura definitiva di recite distinte a livello nazionale.

**Importante:** un rapporto come `73/73` significa che tutte le date *finora
rilevate nel nostro sistema* sono pubblicate, non che il teatro non abbia
altre rappresentazioni. Un 100% con zero osservazioni indipendenti si basa
soltanto sul catalogo già curato; il feed dichiara il numero di osservazioni
indipendenti, in modo da rendere riconoscibile questo limite. La copertura
assoluta richiede un censimento esaustivo dei calendari ufficiali.

Per rigenerare:
```sh
python -m scripts.recite_coverage
python -m scripts.recite_coverage --check
python -m unittest tests.test_recite_coverage -v
```

Il feed contiene per sede `published`, `found`, `missing`, `percent`,
`independent_observations` e `scope`. Le nuove date mancanti vanno
sottoposte alle normali regole di identificazione e promozione del catalogo,
mai pubblicate automaticamente soltanto perché compaiono in questo rapporto.


## Teatro Regio Torino — revisione indipendente del 7 dicembre 2026

Il documento `data/regio-torino-reviewed-schedule.json` registra
64 appuntamenti della stagione principale 2026/27 verificati sulle
schede ufficiali, non un'acquisizione automatica simulata. Il dittico
è un singolo appuntamento per data. La diagnostica incorpora inoltre
le 38 recite del primo semestre 2026 validate mediante il registro
storico, incluse cinque anteprime con biglietteria Under 30.
L'origine della prova è esplicita nel campo `source_evidence`.
La recita di Carmen del 25 maggio 2027 alle ore 15:00 è stata
corretta dal refresh giornaliero; l'ID oa-r-000071 è invariato.
La Tragédie de Carmen e La bohème, il primo amore appartengono
al cartellone In famiglia, escluso dall'audit; Juditha triumphans
è un oratorio. Non si presume copertura di eventi futuri non annunciati.
