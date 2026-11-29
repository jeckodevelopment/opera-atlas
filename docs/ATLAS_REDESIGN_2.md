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

## Lotto 2A – dettaglio opera e contesto compositore

- Composizione editoriale con manifesto verticale non ritagliato a sinistra, titolo, autore, trama e storia a destra; su mobile colonna unica.
- Collegamenti interni alle sezioni effettivamente disponibili, calendario e fonti esistenti preservati. Conteggio opera limitato alle recite future annunciate/confermate.
- Contesto compositore da integration index con ID canonici, opere correlate e indicazione delle opere con recite future; nessuna biografia dedotta. Ritratti solo se disponibili come asset locali e corredati di fonte. Il pannello è opzionale e non blocca la scheda.
- Stile comune titoli, schede produzioni e foto panoramiche dei teatri. La pagina autonoma compositore e il redesign strutturale delle altre tipologie sono ancora da realizzare. Collaudo visivo e disponibilità dell'indice localizzato da verificare sul sito.

## Lotto 2B – compositori, teatri, festival e produzioni

- Schede autonome compositore con URL `detail.html?type=composer&key=<id canonico>`, accessibili dalle schede opera, elenco del repertorio e rappresentazioni future attive (incluse le componenti di programmi). Non sono ancora route prerenderizzate. L'indice pubblico di integrazione viene validato, con fallback al JSON canonico su GitHub se la copia locale non è disponibile. Nessuna biografia inventata; immagini solo da asset locali con fonte. Le URL dell'indice di integrazione rimangono invariate fino alla verifica della nuova route in produzione.
- Teatro: copertina panoramica, titolo, accessi a mappa e sito ufficiale solo quando verificati, storia e programma; conservati i collegamenti e l'indicazione di calendario non acquisito.
- Festival: scheda permanente con copertina, città e programma delle sole recite future attive; mantenuti redirect delle edizioni e crediti fotografici.
- Produzioni, programmi e coproduzioni: manifesto non ritagliato, titolo, intervallo di date e accesso alle recite; calendario e collegamenti alle fonti invariati.
- Directory e In scena: identità cromatica e tipografica comune; il redesign specifico delle liste, dei filtri e delle navigazioni resta da completare. Collaudo visuale e verifica effettiva dell'indice e dei ritratti in produzione restano necessari.

## Lotto 3 – directory, In scena e URL compositori

- Directory: ricerca testuale conservata, filtro compositore/regione, ordinamento alfabetico bidirezionale, griglia/elenco accessibili; teatri in elenco per impostazione iniziale. Conteggi delle recite attive da oggi in poi, incluse opere di programmi composti; le schede festival mantengono l'ordine del programma e nascondono i filtri generali.
- In scena: hero fotografica bordeaux, filtro calendario in sovrapposizione, card compatte, menu mobile a sei voci; preservata la navigazione giorno per giorno e i filtri esistenti.
- Compositori: URL canonico `/atlas/compositori/oa-c-000000/` (ID effettivo dell'indice pubblicato); le precedenti URL con query restano valide e vengono canonicalizzate dopo risoluzione. Sitemap e prerender derivano dallo stesso indice pubblicato. Nessuna modifica alle identità, né al motore di acquisizione, né all'Osservatorio. L'integration index non cambia URL in questo lotto, in attesa della verifica effettiva del deploy.
- Verifica residua: rendering reale rispetto ai mockup desktop e mobile, asset localizzati, verifica dei link e dell'SFTP incrementale. Nessuna mappa interattiva nuova nella directory: è un intervento distinto dalla revisione grafica.

## Correzione dopo il primo riscontro in produzione

Il confronto dello screenshot pubblicato con il mockup ha mostrato un logo raster deteriorato, una hero sovradimensionata e controlli disallineati. Sostituzione con tracciati SVG, oro uniforme, fascia più compatta, fotografia della Fenice già accreditata, ricerca allineata, composizione editoriale inferiore a due colonne e rimozione della voce ridondante Spettacoli (resta la ricerca). Le schede prerender non incorporano più hash CSS/JS: URL stabili e revalidazione HTTP via Apache; confronto delle build e log per fase SFTP. Il primo deploy di migrazione può ancora aggiornare molte schede, quelli successivi devono essere delta effettivi. Non dichiarare fedeltà grafica o tempi verificati prima del collaudo reale.

## Composizione editoriale della homepage — correzione sul mockup originale

- Riferimento: mockup homepage approvato del 29 novembre 2026, con due colonne e due righe: Prossimi festival / Esplora le opere; Scopri i teatri / riquadro istituzionale.
- Una sola card orizzontale per sezione, immagine panoramica circa 55%, titolo serif corsivo, metadati con icone, chevron verso la scheda. Nessun carosello o scorrimento laterale. Collegamenti alle directory complete nella testata di ogni sezione.
- Festival: selezionato per prossima recita attiva; intervallo derivato dalle date future pubblicate, esclusi annullamenti e rinvii. Nessun periodo fittizio. Opere e teatri: rotazione giornaliera deterministica delle selezioni editoriali già approvate, senza rimuovere alcun elemento dal repertorio o directory.
- Riquadro informativo con maschere teatrali, divisore oro e curva decorativa; su mobile una colonna. Nessuna modifica a ricerca geografica, calendario o acquisizione dati.
- Collaudo visivo in produzione ancora necessario; immagini del mockup illustrative, non fonti editoriali.

## Rifinitura sullo screenshot reale: larghezze e hero

- Eliminati i selettori legacy per ID che mantenevano tre colonne dentro ciascuna sezione di discovery e causavano il taglio dei titoli. Card a tutta larghezza, testo su più righe, heading allineati e senza divisore superiore estraneo al mockup.
- Sfondo superiore bordeaux fino al bordo della viewport; nessun margine superiore su html, body e header.
- Hero locale WebP (1150 × 260), ricavata ritagliando le aree senza testo dell’illustrazione del mockup approvato (sipario a sinistra e palchi dorati a destra), ricomposte su sfondo bordeaux. Non è una fotografia documentaria; nessuna sostituzione con un altro teatro. Asset incluso nell'allowlist e nel trigger incrementale SFTP, crediti espliciti.
- Verifica residua: confronto visuale sul sito pubblicato alle larghezze reali desktop e mobile.

## Banner Opera+ e Magazine — proposta A

Due collegamenti editoriali prima del footer della homepage, rispettivamente al portale istituzionale e al Magazine. Fondo bordeaux e avorio, palchi dorati e penna su spartito ritagliati dalla proposta A approvata, separatore curvo oro, titoli e CTA HTML. Due colonne desktop, una mobile, focus da tastiera e nessun JavaScript aggiuntivo. Asset WebP locali, caricamento lazy e pubblicazione SFTP incrementale; nessun contenuto Osservatorio aggiunto. Collaudo visivo post-deploy necessario.
