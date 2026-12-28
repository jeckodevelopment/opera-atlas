# Salerno — Teatro Municipale Giuseppe Verdi, stagione lirica 2026

Indice ufficiale: https://cultura.comune.salerno.it/categoria-evento/rassegne/stagione-lirica-teatro-verdi/
Le sei produzioni liriche/operettistiche incluse sono Il trovatore, Il signor
Bruschino, Il barbiere di Siviglia, Macbeth, La vedova allegra e Turandot.
Le due schede di danza (Carmen e La vie en rose/Bolero) sono escluse.
I dettagli sono letti soltanto da /eventi/<slug>-2026/ sullo stesso host,
con parser che verifica titolo, compositore, sede, giorno della settimana,
data e orario da APPUNTAMENTI. Il 28 dicembre 2026 l’indice stagionale precedente non mostrava più le
produzioni concluse. L’archivio permanente del Comune espone ancora
tutti e sei i dettagli, anche dopo la fine del cartellone.

Robots.txt resta obbligatorio per ogni richiesta (fail closed).
Le candidate confluiscono nella riconciliazione unica, senza cataloghi
separati o nuovi deploy FTP. La fonte storica preserva l’evidenza 2026. La fonte rolling usa il filtro ufficiale degli eventi in corso:
https://cultura.comune.salerno.it/eventi/?filtro_cat=opera. Scopre le nuove
schede del Teatro Verdi senza un elenco fisso di titoli e restituisce attesa del programma ufficiale quando vi sono solo
edizioni passate o il portale espone esplicitamente «Nessun evento in programma».

## Comportamenti da testare
- python -m unittest tests.test_salerno_opera_source -v
- python -m unittest discover -s tests -v
- python -m scripts.source_automation --check
- Verificare dopo il merge in season-index-health.json la fonte
  salerno-verdi-opera-2026 e le sei candidate ufficiali.
- Verificare negli evidence dettagliati gli orari di Turandot:
  21 e 23 dicembre 2026 ore 21, 26 dicembre ore 18.
- Escludere i due balletti, le recite delle scuole e gli URL esterni;
  non contare come pubblicate date non ancora promosse nei JSON canonici.
