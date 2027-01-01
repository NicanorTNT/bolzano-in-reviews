"""Testi della dashboard.

I numeri sono calcolati dai dati. Le conclusioni sono scritte a mano, quindi `verifica` ferma il
programma se con dati nuovi una di esse non è più vera.
"""
import html
from collections import Counter

from .dati import TIPI
from .rete import PERIODI, etichetta

PRIMA, COVID, DOPO = PERIODI[1:4]


def it(x, decimali=1):
    """Formato italiano: 1234.5 -> '1.234,5'"""
    return f"{x:,.{decimali}f}".translate(str.maketrans(",.", ".,"))


def intero(x):
    return it(x, 0)


def verifica(condizione, conclusione):
    if not condizione:
        raise ValueError(f"i dati non confermano più «{conclusione}»: aggiorna testi.py")


def quota(righe, condizione):
    righe = list(righe)
    return 100 * sum(map(condizione, righe)) / len(righe) if righe else 0


class Riepilogo:
    """Scorciatoie per i numeri citati nei testi."""

    def __init__(self, recensioni, attivita, periodi):
        self.recensioni = recensioni
        self.attivita = {a.id: a for a in attivita}
        self.validi = [r for r in recensioni if r.nel_periodo]
        self.anni = Counter(r.anno for r in self.validi)
        self.mesi = Counter(r.mese for r in self.validi)
        self.rete = {p["etichetta"]: p for p in periodi}
        self.id = {a.nome: a.id for a in attivita}

    def periodo(self, estremi):
        return [r for r in self.validi if estremi[0] <= r.anno <= estremi[1]]

    def tipo(self, nome):
        return lambda r: self.attivita[r.attivita].tipo == nome

    def struttura(self, nome):
        return lambda r: r.attivita == self.id[nome]

    def piu_strutture(self, estremi):
        p = self.rete[etichetta(*estremi)]
        return 100 * p["persone_con_piu"] / p["persone"]

    def prima_dopo(self, condizione):
        return quota(self.periodo(PRIMA), condizione), quota(self.periodo(DOPO), condizione)


def positive(recensioni):
    """Quota di sentiment positivo, solo in italiano: è l'unica lingua che il modello conosce."""
    return quota([r for r in recensioni if r.lingua == "it" and r.sentiment], lambda r: r.sentiment == "positive")


def voto_medio(recensioni):
    return sum(r.voto for r in recensioni) / len(recensioni)


def risultati_bolzano(s):
    """Risultati principali: (titolo, testo, nota, scheda, etichetta del link)."""
    estate, dicembre = (lambda r: r.mese in (6, 7, 8)), (lambda r: r.mese == 12)
    mesi = {m: 100 * n / len(s.validi) for m, n in s.mesi.items()}
    per_peso = sorted(mesi, key=mesi.get)
    musei, bunker = s.tipo("Musei"), s.struttura("Bunker H")
    dopo = s.periodo(DOPO)
    senza_bunker = quota([r for r in dopo if not bunker(r)], musei)
    archeologico = s.prima_dopo(s.struttura("Museo Archeologico dell'Alto Adige"))
    passaggi = {t: "dal {}% al {}%".format(*(it(x) for x in s.prima_dopo(s.tipo(t))))
                for t in ("Enogastronomia e locali", "Funivie e trasporti", "Tour ed esperienze")}
    tour = [r for r in s.recensioni if s.tipo("Tour ed esperienze")(r)]
    mercatino = [r for r in s.validi if s.struttura("Mercatino di Natale di Bolzano")(r)]
    trasporti = Counter(r.attivita for r in dopo if s.tipo("Funivie e trasporti")(r))
    transfer, n_transfer = trasporti.most_common(1)[0]
    voti = {t: voto_medio([r for r in s.recensioni if s.tipo(t)(r)]) for t in TIPI if t != "Altro"}
    a = s.anni

    def cresce(condizione):
        prima, poi = s.prima_dopo(condizione)
        return poi > prima

    verifica(max(a, key=a.get) == 2016 and a[2016] > a[2019] > a[2025], "le recensioni calano dal 2016")
    verifica(set(per_peso[-2:]) == {8, 12} and set(per_peso[:2]) == {2, 3}, "picchi in agosto e dicembre")
    verifica(cresce(estate) and not cresce(dicembre), "l'estate pesa di più, dicembre di meno")
    verifica(cresce(musei) and senza_bunker < s.prima_dopo(musei)[0], "i musei crescono solo grazie a Bunker H")
    verifica(not cresce(s.tipo("Piazze e vie")) and all(cresce(s.tipo(t)) for t in passaggi),
             "meno piazze, più esperienze")
    verifica("transfer" in s.attivita[transfer].nome.lower(), "un servizio di transfer guida i trasporti")
    verifica(max(voti, key=voti.get) == "Tour ed esperienze", "i tour hanno i voti migliori")
    verifica(s.piu_strutture(PRIMA) > s.piu_strutture(DOPO), "si combinano meno tappe")
    return [
        ("Le recensioni calano dal 2016, prima del Covid",
         f"Da {intero(a[2016])} nel 2016 a {intero(a[2019])} nel 2019, {intero(a[2021])} nel 2021 "
         f"e {intero(a[2025])} nel 2025.",
         "Il calo inizia prima del Covid. Può dipendere da un minor uso di TripAdvisor o da una raccolta "
         "incompleta: non dimostra che i turisti siano diminuiti.", "anni", "Vedi il trend annuale"),
        ("Dicembre e agosto sono i mesi di punta",
         f"Valgono il {it(mesi[12])}% e il {it(mesi[8])}% delle visite recensite. I più deboli sono "
         f"febbraio ({it(mesi[2])}%) e marzo ({it(mesi[3])}%).",
         f"Il {intero(quota(mercatino, dicembre))}% delle recensioni del Mercatino di Natale riguarda dicembre.",
         "stagioni", "Vedi la stagionalità"),
        ("Dopo il Covid l'estate pesa di più, dicembre di meno",
         "Tra il 2012-2019 e il 2022-2025 l'estate passa dal {}% al {}%, dicembre dal {}% al {}%.".format(
             *(it(x) for x in s.prima_dopo(estate) + s.prima_dopo(dicembre))),
         None, "stagioni", "Confronta i periodi"),
        ("I musei crescono solo grazie a Bunker H",
         "Salgono dal {}% al {}%. ".format(*(it(x) for x in s.prima_dopo(musei)))
         + f"Senza Bunker H, che da solo vale il {it(quota(dopo, bunker))}%, sarebbero al {it(senza_bunker)}%.",
         "Il Museo Archeologico scende dal {}% al {}%.".format(*(it(x) for x in archeologico)),
         "anni", "Vedi i tre periodi"),
        ("Calano piazze e vie, crescono locali, funivie e tour",
         "Piazze e vie scendono dal {}% al {}%. ".format(*(it(x) for x in s.prima_dopo(s.tipo("Piazze e vie"))))
         + "Salgono enogastronomia ({}), funivie e trasporti ({}) e tour ({}).".format(*passaggi.values()),
         f"Il {intero(100 * n_transfer / trasporti.total())}% delle recensioni recenti su funivie e trasporti "
         "viene da un solo servizio di transfer.",
         "anni", "Vedi i tipi anno per anno"),
        ("I tour hanno i voti migliori",
         f"Voto medio {it(voto_medio(tour), 2)}, contro {it(voto_medio(s.recensioni), 2)} in generale.",
         f"Sentiment positivo nelle recensioni in italiano: {it(positive(tour))}%, "
         f"contro {it(positive(s.recensioni))}% in generale.", "cosa", "Confronta i tipi di visita"),
        ("Meno persone recensiscono più di una struttura",
         f"Chi recensisce almeno due strutture scende dal {it(s.piu_strutture(PRIMA))}% del 2012-2019 "
         f"al {it(s.piu_strutture(DOPO))}% del 2022-2025.", None, "collegamenti", "Apri la mappa"),
    ]


def risultati_generici(s):
    """Usati con i dati di esempio, dove le strutture sono inventate."""
    anno, n = s.anni.most_common(1)[0]
    return [
        ("Anno con più recensioni", f"{anno}, con {intero(n)} visite recensite.", None,
         "anni", "Vedi il trend annuale"),
        ("Voto medio", f"{it(voto_medio(s.recensioni), 2)} su 5.", None, "cosa", "Confronta i tipi di visita"),
    ]


def protetto(testo):
    return html.escape(testo, quote=False)


def elenco_risultati(risultati):
    voci = []
    for titolo, testo, nota, scheda, link in risultati:
        dopo = f'<span class="ip">{protetto(nota)}</span>' if nota else ""
        voci.append(f'<li><strong>{protetto(titolo)}</strong>{protetto(testo)}{dopo}'
                    f'<a href="#{scheda}" data-tab="{scheda}">{protetto(link)}</a></li>')
    return "\n".join(voci)


NOTA_RETE = ("Un collegamento indica che le stesse persone hanno recensito entrambe le strutture, non che siano "
             "passate direttamente dall'una all'altra. I visitatori sono riconosciuti da nome e località: "
             "qualche omonimo è possibile.")


def rete_bolzano(s):
    dopo = s.rete[etichetta(*DOPO)]
    bunker, renon = s.id["Bunker H"], s.id["Renon’s Cable Car"]
    altre, tutti = dopo["con_altre"][bunker], dopo["visitatori"][bunker]
    passa = {p: 100 * s.rete[p]["con_altre"][renon] / s.rete[p]["persone_con_piu"]
             for p in ("2017", "2018", "2019", etichetta(*DOPO))}

    cuore = {s.id[n] for n in ("Piazza Walther", "Museo Archeologico dell'Alto Adige",
                               "Duomo Maria Assunta", "Via dei Portici")}
    for estremi in (PRIMA, COVID, DOPO):
        posizione = s.rete[etichetta(*estremi)]["posizione"]
        verifica(all(posizione[x] <= 4 for x in cuore), "il cuore della rete resta lo stesso")
    verifica(altre / tutti < 0.1, "Bunker H è isolato")
    verifica(min(passa["2018"], passa["2019"]) > 1.5 * max(passa["2017"], passa[etichetta(*DOPO)]),
             "la funivia del Renon ha un picco nel 2018-2019")
    return [
        f"Si combinano meno tappe: chi ha recensito almeno due strutture scende dal {it(s.piu_strutture(PRIMA))}% "
        f"del 2012-2019 al {it(s.piu_strutture(DOPO))}% del 2022-2025.",
        "Il cuore resta lo stesso: Piazza Walther, Museo Archeologico, Duomo e Portici sono le strutture più "
        "collegate in tutti e tre i periodi.",
        f"Bunker H è molto recensito ma isolato: nel 2022-2025 solo {altre} dei suoi {tutti} visitatori "
        f"({it(100 * altre / tutti)}%) hanno recensito anche altro.",
        "La funivia del Renon è stata centrale soprattutto nel 2018 e 2019: ci passavano "
        f"il {intero(passa['2018'])}% e il {intero(passa['2019'])}% dei visitatori con più strutture, contro "
        f"il {intero(passa['2017'])}% del 2017 e il {intero(passa[etichetta(*DOPO)])}% del 2022-2025.",
    ]


def elenco(voci):
    return "<ul>\n" + "\n".join(f"<li>{v}</li>" for v in voci) + "\n</ul>"


def limiti(s, n_lette, n_ripetute, n_condivise):
    r = s.recensioni
    senza_mese = sum(x.anno is None for x in r)
    fuori = len(r) - senza_mese - len(s.validi)
    escluse = sum(x.lingua != "it" for x in r)
    return [
        f"<strong>Totali.</strong> Le recensioni raccolte sono {intero(n_lette)}. Ne sono contate "
        f"{intero(len(r))}, perché le copie valgono una volta sola: {intero(n_ripetute)} sono ripetute nella "
        f"stessa attività, {intero(n_condivise)} compaiono anche sulla pagina di un'altra attività.",
        f"<strong>Periodo.</strong> Trend e stagionalità usano {intero(len(s.validi))} recensioni. Restano fuori "
        f"{intero(senza_mese)} senza mese di visita e {intero(fuori)} di anni troppo scarsi o parziali.",
        "<strong>Raccolta incompleta.</strong> Per alcune attività sono state raccolte meno recensioni di quelle "
        "dichiarate da TripAdvisor, quindi il loro peso è sottostimato. Il confronto è nella tabella delle attività.",
        f"<strong>Tipo di viaggio.</strong> Manca nel {intero(quota(r, lambda x: not x.viaggio))}% delle recensioni "
        "e la voce «famiglia» non compare mai.",
        f"<strong>Sentiment.</strong> È assegnato da un modello che conosce solo l'italiano. Per questo le "
        f"percentuali escludono {intero(escluse)} recensioni in altre lingue o senza lingua indicata. Può "
        "sbagliare sulla singola recensione.",
        "<strong>Privacy.</strong> Questa versione non contiene testi, titoli, date di pubblicazione, nomi utente "
        "o località. Per ogni recensione restano attività, mese della visita, voto, sentiment, tipo di viaggio e "
        "lingua.",
    ]
