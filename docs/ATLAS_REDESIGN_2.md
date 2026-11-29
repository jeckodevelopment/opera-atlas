# Atlas – Redesign 2.0

Decisione del 29 novembre 2026: seguire il mockup approvato (bordeaux profondo, oro satinato, avorio, serif editoriale, fotografia panoramica, ricerca geografica centrale). L'intervento riguarda il frontend, non l'acquisizione.

## Lotto 1 – homepage e identità comune

- Header bordeaux e logo orizzontale avorio/oro, 52 px desktop e 42 px mobile.
- Menu Home, In scena, Spettacoli, Opere, Teatri, Festival; nessun collegamento pubblico all'Osservatorio. Non modificare il servizio interno.
- Hero “L’atlante dell’opera in Italia”, fotografia già presente nel catalogo, cinque indicatori dinamici nazionali.
- Indicatori a partire dalla data civile corrente in Europe/Rome, inclusa. Announced e confirmed, esclusi cancelled/postponed. Deduplicazione per ID recita, produzione per gruppo di coproduzione o staging; opere distinte, incluse componenti di programmi; sedi e città effettive ove disponibili. Non sono influenzati dai filtri locali. Valori non disponibili rappresentati da un trattino, non da zero.
- Ricerca “Opera vicino a te” sovrapposta alla fascia fotografica, mantenendo geolocalizzazione solo volontaria, località, distanza, periodo, filtri avanzati, elenco, calendario, paginazione e fallback temporale.
- Conservare i contenuti esistenti di repertorio, festival e teatri. Card compatte, date e link individuali preservati.
- Mobile: hero ridotto, contatori su griglia, ricerca accessibile e menu inferiore con tutte le destinazioni.
- L'immagine hero esistente è una risorsa Wikimedia già presente prima di questo intervento; coordinare la sostituzione con il lavoro di internalizzazione delle immagini. Nessuna nuova dipendenza esterna.

## Lotti successivi

1. Schede opera/compositore: manifesto/ritratto autentico, dati disponibili, sinossi, rappresentazioni future.
2. Schede teatro/festival: fotografia reale e correttamente attribuita, storia, indirizzo/mappa, programma; scheda festival permanente.
3. Schede produzione: date e biglietti, nessuna foto d'archivio presentata come foto dell'allestimento, nessun campo inventato.
4. Directory e In scena: stessi token grafici, filtri e collegamenti esistenti.
5. Collaudo visivo e funzionale desktop (MacBook Air M1), mobile, tastiera, contrasto, performance, asset locali e deploy incrementale.

I mockup sono riferimenti visivi e non fonti di dati. Nessuna cifra, data, fotografia di produzione o metadato dimostrativo deve essere introdotto come fatto nel catalogo. Il collaudo grafico in browser è necessario prima di dichiarare la fedeltà al mockup.
