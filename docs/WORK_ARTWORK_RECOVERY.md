# Recupero iconografico delle opere

Il workflow **Refresh Atlas work artwork** è indipendente dalla scansione delle recite: parte due volte al giorno (05:37 e 17:37 UTC), manualmente, su modifiche al registro e dopo i publisher delle recite conclusi con successo. Opera sull'ultimo main, con gruppo di concorrenza proprio. Il push è non forzato; un conflitto sui dati canonici rinvia la pubblicazione, senza sovrascrivere main né dichiarare riuscita una pubblicazione differita.

Il publisher privilegia le immagini storiche verificate, poi le fonti ufficiali approvate. Il rinvio è per coppia ID opera / URL, non per solo URL: una pagina di stagione che presenta più opere non può impedire il tentativo dell'altra opera. Mantiene i motivi dell'ultimo tentativo e le date di retry; un refresh offline non azzera l'ultima diagnostica di rete. Il report distingue tutte le tipologie di immagini e le opere ancora mancanti.

La ricerca Commons usa titolo e cognome del compositore e produce soltanto lead in `data/work-artwork-review.json`: corrispondenza e licenza richiedono verifica; nessuna immagine non verificata entra automaticamente nel catalogo. I workflow esistenti dell'indice integrazioni e della libreria media ascoltano il nuovo workflow; la preparazione media continua a verificare disponibilità e decodifica delle immagini autorizzate.

## Recupero del 7 dicembre 2026

- oa-w-000152 — La fille du régiment: [litografia del 1840](https://commons.wikimedia.org/wiki/File:La_Fille_du_r%C3%A9giment.png), Bibliothèque nationale de France, pubblico dominio.
- oa-w-000153 — Poliuto: [frontespizio del libretto del 1848](https://commons.wikimedia.org/wiki/File:Gaetano_Donizetti_-_Poliuto_-_titlepage_of_the_libretto_-_Naples_1848.png), pubblico dominio.
- Figlie di maggio, La piccola Cubana e Pimpinone restano in coda finché non è disponibile un documento riferito esattamente all'opera e con provenienza verificata. Per Pimpinone distinguere rigorosamente la composizione di Albinoni da quella di Telemann; la pagina di Roma riguarda due titoli distinti.

Non sono previsti placeholder inventati. La copertura del feed non equivale alla disponibilità effettiva di tutti i file sul sito: verificare anche la pipeline di media e il deployment.

## Verifica

```sh
python -m unittest tests.test_work_posters tests.test_work_artwork_recovery -v
python -m scripts.publish_work_posters --check
```
