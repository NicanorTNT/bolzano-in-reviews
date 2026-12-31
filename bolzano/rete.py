"""Rete delle strutture recensite dalle stesse persone, con gruppi stabili nel tempo.

Nodo = struttura. Collegamento = visitatori che hanno recensito entrambe nello stesso periodo.
"""
import random
from collections import Counter, defaultdict
from itertools import combinations

import networkx as nx
import numpy as np

from .dati import PRIMO_ANNO, ULTIMO_ANNO

PERIODI = [(2012, 2025), (2012, 2019), (2020, 2021), (2022, 2025)]
PERIODI += [(anno, anno) for anno in range(PRIMO_ANNO, ULTIMO_ANNO + 1)]

RICAMPIONAMENTI = 200
STABILITA_MINIMA = 0.6
VISITATORI_MINIMI = 10


def etichetta(inizio, fine):
    return str(inizio) if inizio == fine else f"{inizio}-{fine}"


def strutture_per_visitatore(recensioni, inizio, fine):
    visite = defaultdict(set)
    for r in recensioni:
        if r.anno is not None and inizio <= r.anno <= fine:
            visite[r.visitatore].add(r.attivita)
    return visite


def rete_periodo(recensioni, inizio, fine):
    """Conta visitatori e collegamenti di un periodo e ordina le strutture per PageRank."""
    visite = strutture_per_visitatore(recensioni, inizio, fine)
    archi, visitatori, con_altre = Counter(), Counter(), Counter()
    for strutture in visite.values():
        visitatori.update(strutture)
        if len(strutture) > 1:
            con_altre.update(strutture)
            archi.update(combinations(sorted(strutture), 2))
    grafo = nx.Graph()
    grafo.add_weighted_edges_from((a, b, n) for (a, b), n in archi.items())
    pagerank = nx.pagerank(grafo, weight="weight") if grafo else {}
    ordine = sorted(pagerank, key=lambda x: -pagerank[x])
    return {
        "etichetta": etichetta(inizio, fine),
        "persone": len(visite),
        "persone_con_piu": sum(len(s) > 1 for s in visite.values()),
        "archi": archi,
        "visitatori": visitatori,
        "con_altre": con_altre,
        "posizione": {x: i + 1 for i, x in enumerate(ordine)},
        "grafo": grafo,
    }


def disponi(grafo, visitatori):
    """Calcola posizioni fisse, valide per tutti i periodi, così i cambiamenti si vedono."""
    forza = dict(grafo.degree(weight="weight"))
    # Si parte dai legami ripetuti, pesati sulla popolarità: altrimenti le strutture
    # più famose attirano tutto al centro.
    principale = nx.Graph()
    for a, b, d in grafo.edges(data=True):
        if d["weight"] > 1:
            principale.add_edge(a, b, weight=(d["weight"] - 1) / (forza[a] * forza[b]) ** 0.5 * 8)
    if not principale:
        raise ValueError("nessuna coppia di strutture ha almeno due visitatori in comune: dati insufficienti")
    nucleo = max(nx.connected_components(principale), key=len)
    pos = nx.spring_layout(principale.subgraph(nucleo), weight="weight", k=0.42, iterations=600, seed=7)

    resto = [n for n in grafo if n not in pos]
    if resto:
        iniziali = dict(pos)
        for n in resto:
            vicini = [pos[m] for m in grafo[n] if m in pos] or [[0, 0]]
            disturbo = np.random.RandomState(n).normal(0, 0.05, 2)
            iniziali[n] = np.mean(vicini, axis=0) * 1.15 + disturbo
        pos = nx.spring_layout(grafo, pos=iniziali, fixed=list(pos), k=0.3, iterations=60, seed=7, weight=None)

    nodi = sorted(grafo, key=lambda x: -forza[x])
    xy = np.array([pos[n] for n in nodi])
    xy -= np.median(xy, axis=0)
    return nodi, _distanzia(xy, np.array([visitatori[n] for n in nodi]))


def _distanzia(xy, visitatori):
    """Distribuisce i nodi nello spazio e separa quelli che si sovrappongono."""
    raggio = 0.03 + 0.115 * (visitatori / visitatori.max()) ** 0.5
    angolo = np.arctan2(xy[:, 1], xy[:, 0])
    ordine = np.argsort(np.linalg.norm(xy, axis=1))
    area = (raggio + 0.03) ** 2
    cumulata = np.empty(len(xy))
    cumulata[ordine] = np.cumsum(area[ordine]) - area[ordine] / 2
    distanza = (cumulata / area.sum()) ** 0.5
    xy = np.c_[np.cos(angolo) * distanza * 1.45, np.sin(angolo) * distanza]
    for _ in range(1500):
        delta = xy[:, None] - xy[None]
        separazione = np.linalg.norm(delta, axis=2) + 1e-9
        sovrapposizione = np.clip((raggio[:, None] + raggio[None]) * 0.95 - separazione, 0, None)
        np.fill_diagonal(sovrapposizione, 0)
        if sovrapposizione.max() < 2e-3:
            break
        xy += (delta / separazione[..., None] * sovrapposizione[..., None]).sum(1) * 0.2
    return (xy - xy.min(0)) / (xy.max(0) - xy.min(0))


def rete_pesata(visite):
    """Ogni persona pesa in modo simile: chi recensisce 30 posti non domina la rete."""
    pesi, persone = defaultdict(float), Counter()
    for strutture in visite:
        for coppia in combinations(strutture, 2):
            pesi[coppia] += 1 / (len(strutture) - 1)
            persone[coppia] += 1
    grafo = nx.Graph()
    grafo.add_weighted_edges_from((a, b, p) for (a, b), p in pesi.items() if persone[a, b] >= 2)
    return grafo


def gruppi_stabili(recensioni, nodi, nuclei, con_altre):
    """Assegna un gruppo solo alle strutture che ci ricadono con regolarità.

    Louvain trova sempre dei gruppi, anche in dati casuali. Qui si ripete su visitatori
    ricampionati: una struttura entra in un gruppo se finisce insieme al suo nucleo in
    almeno il 60% dei casi. Restituisce {struttura: indice del gruppo, -1 se nessuno}.
    """
    visite = strutture_per_visitatore(recensioni, PRIMO_ANNO, ULTIMO_ANNO)
    visite = [sorted(s) for s in visite.values() if len(s) > 1]
    casuale = random.Random(7)
    presenze = Counter()
    insieme = [Counter() for _ in nuclei]
    for prova in range(RICAMPIONAMENTI):
        grafo = rete_pesata([casuale.choice(visite) for _ in visite])
        comunita = nx.community.louvain_communities(grafo, weight="weight", seed=prova)
        dove = {n: i for i, c in enumerate(comunita) for n in c}
        presenze.update(dove.keys())
        for conteggio, nucleo in zip(insieme, nuclei, strict=True):
            for n in dove:
                altri = [m for m in nucleo if m != n and m in dove]
                if altri:
                    conteggio[n] += sum(dove[n] == dove[m] for m in altri) / len(altri)

    esito = {}
    for n in nodi:
        quote = [c[n] / presenze[n] if presenze[n] else 0 for c in insieme]
        migliore = max(range(len(quote)), key=quote.__getitem__)
        stabile = (
            presenze[n] >= RICAMPIONAMENTI / 2
            and con_altre[n] >= VISITATORI_MINIMI
            and quote[migliore] >= STABILITA_MINIMA
        )
        esito[n] = migliore if stabile else -1
    return esito


def chi_unisce(recensioni, gruppo, inizio, fine):
    """Persone con più strutture: [solo gruppo 0, solo gruppo 1, entrambi, nessuno]."""
    conteggi = [0, 0, 0, 0]
    for strutture in strutture_per_visitatore(recensioni, inizio, fine).values():
        if len(strutture) > 1:
            g = {gruppo[s] for s in strutture}
            conteggi[2 if {0, 1} <= g else 0 if 0 in g else 1 if 1 in g else 3] += 1
    return conteggi


def analizza(recensioni, attivita, config_gruppi):
    """Prepara tutto ciò che serve alla mappa della dashboard.

    Restituisce i dati per app.js e le reti dei singoli periodi. Le chiavi sono brevi perché
    finiscono nella pagina: n = riga dell'attività, p = posizione, f = periodi, v = visitatori,
    m = visitatori con altre strutture, r = posizione per PageRank, e = collegamenti,
    g = gruppo, gn = nomi dei gruppi, gu = persone che uniscono i gruppi.
    """
    if len(config_gruppi) != 2:
        raise ValueError(f"la dashboard confronta due gruppi, gruppi.json ne contiene {len(config_gruppi)}")
    recensioni = [r for r in recensioni if r.nel_periodo]
    periodi = [rete_periodo(recensioni, a, b) for a, b in PERIODI]
    totale = periodi[0]
    nodi, posizioni = disponi(totale["grafo"], totale["visitatori"])

    id_da_nome = {a.nome: a.id for a in attivita}
    sconosciute = {nome for g in config_gruppi for nome in g["nucleo"]} - id_da_nome.keys()
    if sconosciute:
        raise ValueError(f"strutture di gruppi.json assenti dal database: {sorted(sconosciute)}")
    nuclei = [[id_da_nome[nome] for nome in g["nucleo"]] for g in config_gruppi]
    gruppo = gruppi_stabili(recensioni, nodi, nuclei, totale["con_altre"])

    indice = {n: i for i, n in enumerate(nodi)}
    riga = {a.id: i for i, a in enumerate(attivita)}
    archi = sorted(totale["archi"], key=lambda e: -totale["archi"][e])
    mappa = {
        "n": [riga[n] for n in nodi],
        "p": [[round(float(v), 4) for v in xy] for xy in posizioni],
        "f": [[p["etichetta"], p["persone"], p["persone_con_piu"]] for p in periodi],
        "v": [[p["visitatori"][n] for p in periodi] for n in nodi],
        "m": [[p["con_altre"][n] for p in periodi] for n in nodi],
        "r": [[p["posizione"].get(n, 0) for p in periodi] for n in nodi],
        "e": [[indice[a], indice[b], [p["archi"][a, b] for p in periodi]] for a, b in archi],
        "g": [gruppo[n] for n in nodi],
        "gn": [g["nome"] for g in config_gruppi],
        "gu": [chi_unisce(recensioni, gruppo, a, b) for a, b in PERIODI[:4]],
    }
    return mappa, periodi
