"""Aggiunge al database sentiment e aspetti di ogni recensione, con modelli locali.

1. Un modello BERT italiano assegna positive, neutral o negative.
2. Llama 3.2 (tramite Ollama) indica gli aspetti citati: personale, prezzo, pulizia...

Uso:
    ollama pull llama3.2
    python -m bolzano.sentiment --db dati/tripadvisor.db

Il modello BERT conosce solo l'italiano. Sulle recensioni tedesche sbaglia quasi sempre,
quindi le altre lingue si saltano, a meno di usare --tutte-le-lingue.
Legge i primi 128 token: nelle recensioni lunghe la parte finale non conta.

Se si interrompe, basta rilanciare il comando: riprende da dove era arrivato.
"""
import argparse
import json
import re
import sqlite3
from pathlib import Path

MODELLO_BERT = "neuraly/bert-base-italian-cased-sentiment"
MODELLO_LLM = "llama3.2"
ASPETTI = ["esperienza", "personale", "accessibilita", "prezzo", "pulizia"]
GIUDIZI = {"positivo", "negativo", "neutro", "non_menzionato"}
MAX_CARATTERI_LLM = 512

PROMPT = """Sei un analista turistico. Analizza la recensione e rispondi solo con un oggetto JSON:
{{"aspetti": {{{aspetti}}}, "problema_principale": "frase breve o null", "punto_forza": "frase breve o null"}}

Recensione: "{testo}"
"""


def leggi_risposta(grezza):
    """Estrae dalla risposta del modello solo i valori previsti; il resto diventa None."""
    vuota = dict.fromkeys([f"asp_{a}" for a in ASPETTI] + ["problema_principale", "punto_forza"])
    blocco = re.search(r"\{.*\}", grezza, re.DOTALL)
    if not blocco:
        return vuota
    try:
        dati = json.loads(blocco.group())
    except json.JSONDecodeError:
        return vuota
    aspetti = dati.get("aspetti")
    aspetti = aspetti if isinstance(aspetti, dict) else {}
    for a in ASPETTI:
        if aspetti.get(a) in GIUDIZI:
            vuota[f"asp_{a}"] = aspetti[a]
    for campo in ("problema_principale", "punto_forza"):
        valore = dati.get(campo)
        if isinstance(valore, str) and valore.strip().lower() not in ("", "null"):
            vuota[campo] = valore.strip()
    return vuota


def classifica(testi, blocco=32):
    """Sentiment e punteggio per ogni testo; usa la GPU se disponibile."""
    import torch
    from transformers import pipeline

    modello = pipeline("text-classification", model=MODELLO_BERT, truncation=True, max_length=128,
                       device=0 if torch.cuda.is_available() else -1)
    return [(e["label"], round(e["score"], 4)) for e in modello(testi, batch_size=blocco)]


def analizza_aspetti(testo):
    import ollama

    schema = ", ".join(f'"{a}": "positivo|negativo|neutro|non_menzionato"' for a in ASPETTI)
    risposta = ollama.generate(
        model=MODELLO_LLM,
        prompt=PROMPT.format(aspetti=schema, testo=testo[:MAX_CARATTERI_LLM]),
        format="json",
        options={"temperature": 0, "num_predict": 400},
    )
    return leggi_risposta(risposta["response"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=Path("dati/tripadvisor.db"))
    parser.add_argument("--tutte-le-lingue", action="store_true")
    parser.add_argument("--senza-aspetti", action="store_true", help="salta Llama, che è la parte lenta")
    args = parser.parse_args()
    if not args.db.exists():
        parser.error(f"database non trovato: {args.db}")

    conn = sqlite3.connect(args.db)
    try:
        n = aggiungi_sentiment(conn, args.tutte_le_lingue)
        print(f"Sentiment aggiunto a {n} recensioni")
        if not args.senza_aspetti:
            n = aggiungi_aspetti(conn, args.tutte_le_lingue)
            print(f"Aspetti cercati in {n} recensioni")
    finally:
        conn.close()


def da_analizzare(conn, mancante, tutte_le_lingue):
    lingua = "" if tutte_le_lingue else "AND lingua LIKE 'it%'"
    return conn.execute(
        f"""SELECT id, testo_recensione FROM recensioni
            WHERE {mancante} AND testo_recensione NOT IN ('', 'N/D') {lingua} ORDER BY id"""
    ).fetchall()


def aggiungi_sentiment(conn, tutte_le_lingue=False):
    righe = da_analizzare(conn, "sentiment IS NULL", tutte_le_lingue)
    if righe:
        esiti = classifica([testo for _, testo in righe])
        with conn:
            conn.executemany(
                "UPDATE recensioni SET sentiment = ?, sentiment_score = ? WHERE id = ?",
                [(*esito, id_) for (id_, _), esito in zip(righe, esiti, strict=True)])
    return len(righe)


def aggiungi_aspetti(conn, tutte_le_lingue=False):
    """Salva dopo ogni recensione, perché questa fase può durare ore."""
    mancanti = " AND ".join(f"asp_{a} IS NULL" for a in ASPETTI)
    righe = da_analizzare(conn, mancanti, tutte_le_lingue)
    for id_, testo in righe:
        esito = analizza_aspetti(testo)
        assegnazioni = ", ".join(f"{campo} = ?" for campo in esito)
        with conn:
            conn.execute(f"UPDATE recensioni SET {assegnazioni} WHERE id = ?", (*esito.values(), id_))
    return len(righe)


if __name__ == "__main__":
    main()
