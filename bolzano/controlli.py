"""Controlli di qualità citati nel README.

1. Il sentiment è coerente con il voto, lingua per lingua?
2. I gruppi della rete sono più netti di quelli che si otterrebbero per caso?

Uso:
    python -m bolzano.controlli --db dati/tripadvisor.db
"""
import argparse
import random
from collections import defaultdict
from pathlib import Path

import networkx as nx

from . import dati, rete

RADICE = Path(__file__).resolve().parent.parent


def sentiment_per_lingua(recensioni, minimo=100):
    """Per ogni lingua: numero, % di voti 4-5 giudicati positivi, % di voti 1-2 giudicati negativi."""
    per_lingua = defaultdict(list)
    for r in recensioni:
        per_lingua[r.lingua].append(r)

    def quota(righe, atteso):
        return 100 * sum(r.sentiment == atteso for r in righe) / len(righe) if righe else None

    return {
        lingua: (len(righe), quota([r for r in righe if r.voto >= 4], "positive"),
                 quota([r for r in righe if r.voto <= 2], "negative"))
        for lingua, righe in sorted(per_lingua.items(), key=lambda x: -len(x[1])) if len(righe) >= minimo
    }


def mescola(visite, casuale, scambi=40_000):
    """Scambia strutture tra persone: restano uguali le visite di ognuno e la popolarità dei luoghi."""
    visite = [set(v) for v in visite]
    for _ in range(scambi):
        prima, seconda = casuale.sample(visite, 2)
        a, b = casuale.choice(sorted(prima)), casuale.choice(sorted(seconda))
        if b not in prima and a not in seconda:
            prima.symmetric_difference_update((a, b))
            seconda.symmetric_difference_update((a, b))
    return [sorted(v) for v in visite]


def modularita(visite, tentativi=5):
    grafo = rete.rete_pesata(visite)
    grafo = grafo.subgraph(max(nx.connected_components(grafo), key=len))
    return max(
        nx.community.modularity(grafo, nx.community.louvain_communities(grafo, weight="weight", seed=s),
                                weight="weight")
        for s in range(tentativi))


def gruppi_contro_caso(recensioni, prove=20):
    """Modularità osservata e massimo ottenuto con visite abbinate a caso."""
    visite = rete.strutture_per_visitatore(recensioni, dati.PRIMO_ANNO, dati.ULTIMO_ANNO).values()
    visite = [sorted(v) for v in visite if len(v) > 1]
    casuale = random.Random(1)
    return modularita(visite), max(modularita(mescola(visite, casuale)) for _ in range(prove))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=RADICE / "dati" / "tripadvisor.db")
    parser.add_argument("--config", type=Path, default=RADICE / "config")
    args = parser.parse_args()
    if not args.db.exists():
        parser.error(f"database non trovato: {args.db}")
    tipi, _ = dati.leggi_config(args.config)
    _, recensioni = dati.leggi_db(args.db, tipi)
    recensioni = dati.togli_condivise(dati.togli_ripetute(recensioni))

    print("lingua  recensioni  voto 4-5 positive  voto 1-2 negative")
    for lingua, (n, alte, basse) in sentiment_per_lingua(recensioni).items():
        celle = ["-" if x is None else f"{x:.1f}%" for x in (alte, basse)]
        print(f"{lingua or '-':6}  {n:10}  {celle[0]:>17}  {celle[1]:>17}")
    osservata, a_caso = gruppi_contro_caso(recensioni)
    print(f"\nModularità dei gruppi: {osservata:.3f} (massimo in 20 abbinamenti casuali: {a_caso:.3f})")


if __name__ == "__main__":
    main()
