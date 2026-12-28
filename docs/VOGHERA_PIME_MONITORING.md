# Monitoraggio Voghera e Teatro PIME

- **Voghera – Teatro Valentino Garavani:** calendario ufficiale permanente `https://www.teatrovalentinogaravani.it/eventi/`. La scansione riconosce le schede evento e segue soltanto la paginazione esplicita sullo stesso sito, senza titoli o anni preimpostati. La scheda di un'opera deve confermare luogo, credito musicale, data e ora. Riduzioni, opere brevi, anteprime scolastiche, concerti e spettacoli non qualificati non sono pubblicati. Un calendario strutturalmente valido senza opere ammissibili è una scansione riuscita, non un guasto.
- **Milano – Teatro PIME:** il connettore ufficiale `pime-milano-rolling-opera` era già attivo, ma mancava l'associazione tecnica alla sede. Il monitoraggio non modifica le esclusioni editoriali: Don Giovanni e Rigoletto della stagione 2026/27 sono Opera Breve, non recite integrali.

Verifica del 28 dicembre 2026: il calendario Voghera include nove eventi; soltanto La traviata (30 dicembre, 20:30) ha un credito lirico esplicito, già pubblicata nel catalogo. Il calendario PIME ha 13 collegamenti già esclusi dalla revisione; nessuna nuova candidata. I test sintetici verificano paginazione, calendario senza opere, provenienza, crediti, luogo, date e rifiuto delle riduzioni. Le stagioni future non sono dichiarate verificate prima della loro pubblicazione.

I dati JSON di stato sono generati e pubblicati dal workflow di acquisizione. La PR di configurazione non modifica gli snapshot diagnostici pubblicati; la CI rigenera il report in un ambiente temporaneo prima delle verifiche di coerenza.
