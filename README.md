# Bolzano: cosa si visita, quando e come cambia

Che cosa visitano le persone a Bolzano, in quali mesi, e che cosa è cambiato dopo il Covid? Ho provato a rispondere con 13.521 recensioni TripAdvisor di 194 attrazioni, dal 2010 al 2026.

## The story, in English

It started with a simple question: what do people go to see in Bolzano, and did Covid change it?

I had 13,990 TripAdvisor reviews of 194 attractions, but they weren't ready to answer. 469 were copies, and some of them created links between places that did not exist. The sentiment model only understood Italian, so it recognised just 7% of happy German reviews as positive.

Once the data was clean, a picture emerged. The city peaks in December and August. Reviews were already falling before Covid. Museums gained ground, but only thanks to one place: Bunker H. And people combine fewer stops: those reviewing two or more places dropped from 25% in 2012-2019 to 10% in 2022-2025.

Reviews are not visits, so this is not the whole story of tourism in Bolzano. It is the story its reviewers left behind.

*The results come from the real data. The dashboard included here uses made-up data, because the reviews cannot be redistributed.*

## La dashboard

![Scheda Sintesi della dashboard](docs/immagini/sintesi.jpg)

Le immagini e i risultati di questa pagina vengono dai dati reali. La dashboard da provare, [docs/index.html](docs/index.html), funziona allo stesso modo ma usa **dati inventati**, perché quelli reali [non si possono ridistribuire](#dati-diritti-e-privacy). È un unico file: scaricalo e aprilo nel browser, funziona anche offline.

## Risultati

- **Le recensioni calano da prima del Covid.** Passano da 2.341 nel 2016 a 1.433 nel 2019 e 388 nel 2025. Può dipendere da un minor uso di TripAdvisor: non dimostra che i turisti siano diminuiti.
- **I picchi sono dicembre e agosto**, con il 18,7% e il 15,8% delle visite. Dopo il Covid l'estate pesa di più e dicembre di meno.
- **I musei crescono solo grazie a Bunker H.** Salgono dal 30,4% al 35,7%, ma senza Bunker H scenderebbero al 19,9%.
- **Si combinano meno tappe.** Chi recensisce almeno due luoghi scende dal 25,0% del 2012-2019 al 10,1% del 2022-2025.

## La rete dei luoghi visitati insieme

![Mappa dei collegamenti tra strutture](docs/immagini/collegamenti.jpg)

Due luoghi sono collegati quando le stesse persone li hanno recensiti entrambi. Emergono due gruppi: il centro con le sue piazze, e i musei con castelli e funivie.

Gli algoritmi di clustering trovano gruppi anche in dati casuali, quindi li ho messi alla prova in due modi:

- **Confronto con il caso.** La separazione dei gruppi (modularità) è 0,102. Abbinando le visite a caso per 20 volte, il massimo è 0,025.
- **Ricampionamento.** Un luogo entra in un gruppo solo se ci ricade in almeno il 60% di 200 ripetizioni. Così 127 luoghi su 153 restano senza gruppo.

## Problemi trovati nei dati

**Recensioni doppie.** Su 13.990 recensioni raccolte, 469 erano copie:
- 253 erano ripetute nella stessa pagina, di solito con la data spostata di un giorno.
- 216 comparivano su due pagine diverse, per esempio quella di un operatore e quella di un suo tour. Creavano legami inesistenti nella rete.

**Sentiment sbagliato nelle altre lingue.** Il modello conosce solo l'italiano. Il confronto con il voto lo mostra bene:

| Lingua | Recensioni | Voto 4-5 giudicato positivo | Voto 1-2 giudicato negativo |
|---|---:|---:|---:|
| Italiano | 10.351 | 92,7% | 69,0% |
| Inglese | 657 | 88,7% | 47,1% |
| Tedesco | 1.419 | 7,3% | 1,2% |

Per questo la dashboard calcola il sentiment solo sulle recensioni in italiano. Il voto resta comunque un riferimento approssimativo: per misurare davvero gli errori servirebbero recensioni etichettate a mano.

## Come funziona

| Passaggio | File | Cosa fa |
|---|---|---|
| 1 | [estrazione.py](bolzano/estrazione.py) | Legge le pagine salvate e crea il database SQLite |
| 2 | [sentiment.py](bolzano/sentiment.py) | Assegna sentiment (BERT italiano) e aspetti (Llama 3.2) con modelli locali |
| 3 | [dati.py](bolzano/dati.py) | Converte i campi e toglie le copie |
| 4 | [rete.py](bolzano/rete.py) | Costruisce la rete e trova i gruppi stabili |
| 5 | [dashboard.py](bolzano/dashboard.py) | Crea la pagina HTML dai file in [web](web) |
| Controlli | [controlli.py](bolzano/controlli.py) | Ripete le verifiche su sentiment e gruppi |

## Provare il codice con dati inventati

I risultati qui sopra non si possono riprodurre, perché le recensioni reali non sono incluse. Si può però vedere il codice in funzione con attività, utenti e recensioni **inventati**. Serve Python 3.11 o successivo:

```
pip install -r requirements.txt
python esempio/genera_dati.py
python -m bolzano.dashboard --esempio
python -m pytest
```

Il risultato è in `docs/index.html`.

## Dati, diritti e privacy

- Le recensioni vengono da pagine TripAdvisor salvate dal browser nel 2026. I termini del sito non permettono di ridistribuirle, quindi **qui non ci sono**: né testi e nomi, né voti e date delle singole recensioni.
- Dei dati reali restano solo i risultati complessivi, le immagini e l'elenco delle attrazioni con la loro categoria ([tipi_visita.csv](config/tipi_visita.csv)).
- Il progetto è uno studio personale, senza scopo commerciale e senza alcun legame con TripAdvisor.

## Limiti

- Una recensione non è una visita: chi recensisce non rappresenta tutti i turisti.
- Per alcune attrazioni la raccolta è incompleta, quindi il loro peso è sottostimato.
- Le pagine vengono dal sito italiano: gli italiani possono essere sovrarappresentati.
- Dopo il 2020 i numeri sono piccoli. I visitatori con più tappe nel 2022-2025 sono solo 139.
- I visitatori sono riconosciuti da nome e località. La stessa persona può comparire con e senza località: unendo questi casi, chi visita più luoghi passerebbe da 1.978 a 2.047.
- I tipi di visita sono stati assegnati a partire dalle categorie di TripAdvisor e, dove mancavano, dal nome.

## Licenza

Il codice è distribuito con [licenza MIT](LICENSE). La licenza non riguarda i dati di TripAdvisor.
