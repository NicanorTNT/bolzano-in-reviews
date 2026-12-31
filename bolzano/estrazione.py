"""Estrae attività e recensioni da pagine TripAdvisor salvate dal browser (.mhtml o .html).

Uso:
    python -m bolzano.estrazione CARTELLA_PAGINE --db dati/tripadvisor.db

Lo script legge solo file già presenti sul disco: non scarica nulla.
I selettori seguono la struttura delle pagine del 2026 e possono smettere di funzionare.
"""
import argparse
import email
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

ESTENSIONI = {".mhtml", ".html", ".htm"}
MANCANTE = "N/D"

SCHEMA = """
CREATE TABLE IF NOT EXISTS attivita (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_attivita TEXT UNIQUE, categoria TEXT, media_voti TEXT, numero_recensioni TEXT,
    posizione_ranking TEXT, url TEXT, file_sorgente TEXT, data_import TEXT
);
CREATE TABLE IF NOT EXISTS recensioni (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attivita_id INTEGER REFERENCES attivita(id), attivita TEXT,
    utente_nome TEXT, utente_localita TEXT, valore_recensione TEXT, titolo_recensione TEXT,
    mese_visita TEXT, tipologia_viaggio TEXT, testo_recensione TEXT, data_pubblicazione TEXT,
    lingua TEXT, file_sorgente TEXT, data_import TEXT,
    sentiment TEXT, sentiment_score REAL,
    asp_esperienza TEXT, asp_personale TEXT, asp_accessibilita TEXT, asp_prezzo TEXT,
    asp_pulizia TEXT, problema_principale TEXT, punto_forza TEXT,
    UNIQUE (attivita, utente_nome, titolo_recensione, data_pubblicazione)
);
"""


def leggi_pagina(percorso):
    """Restituisce l'HTML di una pagina; nei file .mhtml è una parte del messaggio MIME."""
    grezzo = Path(percorso).read_bytes()
    if Path(percorso).suffix.lower() == ".mhtml":
        for parte in email.message_from_bytes(grezzo).walk():
            if parte.get_content_type() == "text/html":
                codifica = parte.get_content_charset() or "utf-8"
                return parte.get_payload(decode=True).decode(codifica, errors="replace")
    return grezzo.decode("utf-8", errors="replace")


def _testo(elemento):
    return elemento.get_text(strip=True) if elemento else MANCANTE


def estrai_lista(soup):
    """Pagine 'cosa fare a Bolzano': solo i dati delle attività."""
    attivita = []
    for scheda in soup.find_all("div", {"data-automation": "cardWrapper"}):
        nome = _testo(scheda.select_one("h3.biGQs") or scheda.select_one("div.ATCbm span"))
        nome = re.sub(r"^\d+\.", "", nome).strip()
        if not nome or nome == MANCANTE:
            continue
        categoria = MANCANTE
        for div in scheda.select("div.biGQs.VImYz"):
            testo = div.get_text(strip=True)
            if testo and not re.fullmatch(r"[\d,.()]+", testo):
                categoria = testo
                break
        link = scheda.select_one('a[href*="Attraction_Review"]')
        attivita.append({
            "nome_attivita": nome,
            "categoria": categoria,
            "media_voti": _testo(scheda.find("div", {"data-automation": "bubbleRatingValue"})),
            "numero_recensioni": re.sub(
                r"[()]", "", _testo(scheda.find("div", {"data-automation": "bubbleReviewCount"}))),
            "posizione_ranking": _testo(scheda.select_one("span.vAUKO")).rstrip("."),
            "url": link["href"] if link else "",
        })
    return attivita


def estrai_attivita(soup):
    """Pagina di una singola attività."""
    recensioni = _testo(soup.find("div", {"data-automation": "bubbleReviewCount"}))
    cifre = re.search(r"\d[\d\s.]*", recensioni)
    categoria = (soup.select_one('div[data-automation="breadcrumbs"] a:last-of-type')
                 or soup.select_one("div.tbUiL a"))
    return {
        "nome_attivita": _testo(soup.find("h1")),
        "categoria": _testo(categoria),
        "media_voti": _testo(soup.find("div", {"data-automation": "bubbleRatingValue"})),
        "numero_recensioni": cifre.group().strip() if cifre else MANCANTE,
        "posizione_ranking": "",
        "url": "",
    }


def estrai_recensione(scheda):
    localita = MANCANTE
    dati_utente = scheda.select_one("div.biGQs.navcl")
    if dati_utente:
        parti = dati_utente.find_all("span", recursive=False)
        # Senza località, al suo posto compare il numero di contributi.
        if parti and "contribut" not in parti[0].get_text().lower():
            localita = parti[0].get_text(strip=True)

    voto = _testo(scheda.select_one('svg[data-automation="bubbleRatingImage"] title'))
    trovato = re.search(r"([\d.,]+)\s*su\s*5", voto)

    # "ago 2019 • In coppia"
    visita = [p.strip() for p in _testo(scheda.select_one("div.jXCrq")).split("•")]
    data = _testo(scheda.select_one("div.biGQs.VImYz.ncFvv.navcl"))
    lingua = scheda.select_one("[lang]")
    return {
        "utente_nome": _testo(scheda.select_one("span.biGQs a") or scheda.select_one("a.BMQDV.ukgoS")),
        "utente_localita": localita,
        "valore_recensione": trovato.group(1) if trovato else voto,
        "titolo_recensione": _testo(scheda.select_one("h3 span.yCeTE") or scheda.select_one("h3")),
        "mese_visita": visita[0],
        "tipologia_viaggio": visita[1] if len(visita) > 1 else MANCANTE,
        "testo_recensione": _testo(
            scheda.select_one("div.biGQs._P.VImYz.AWdfh span.yCeTE")
            or scheda.select_one("div._T.FKffI span.yCeTE")),
        "data_pubblicazione": re.sub(r"^Scritta\s+in\s+data\s*", "", data, flags=re.I).strip(),
        "lingua": lingua["lang"] if lingua else MANCANTE,
    }


def estrai(html):
    """Restituisce (attività, recensioni) da una pagina di lista o di dettaglio.

    Una pagina senza nome dell'attività, per esempio un avviso di errore, non produce nulla.
    """
    soup = BeautifulSoup(html, "html.parser")
    lista = estrai_lista(soup)
    if lista:
        return lista, []
    attivita = estrai_attivita(soup)
    if attivita["nome_attivita"] == MANCANTE:
        return [], []
    recensioni = [estrai_recensione(s)
                  for s in soup.find_all("div", {"data-automation": "reviewCard"})]
    for r in recensioni:
        r["attivita"] = attivita["nome_attivita"]
    return [attivita], recensioni


def _inserisci(conn, tabella, riga):
    colonne = ", ".join(riga)
    segnaposto = ", ".join("?" * len(riga))
    sql = f"INSERT OR IGNORE INTO {tabella} ({colonne}) VALUES ({segnaposto})"
    return conn.execute(sql, list(riga.values())).rowcount


def salva(conn, attivita, recensioni, file_sorgente):
    """Inserisce i dati nuovi, ignora quelli già presenti e restituisce quanti ne ha aggiunti."""
    comuni = {"file_sorgente": file_sorgente,
              "data_import": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    nuove_attivita = sum(_inserisci(conn, "attivita", a | comuni) for a in attivita)
    ids = dict(conn.execute("SELECT nome_attivita, id FROM attivita"))
    nuove_recensioni = sum(
        _inserisci(conn, "recensioni", r | comuni | {"attivita_id": ids[r["attivita"]]})
        for r in recensioni)
    return nuove_attivita, nuove_recensioni


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cartella", type=Path, help="cartella con le pagine salvate")
    parser.add_argument("--db", type=Path, default=Path("dati/tripadvisor.db"))
    args = parser.parse_args()

    pagine = sorted(p for p in args.cartella.rglob("*") if p.suffix.lower() in ESTENSIONI)
    if not pagine:
        parser.error(f"nessuna pagina .mhtml o .html in {args.cartella}")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(args.db)
    try:
        conn.executescript(SCHEMA)
        scartate = importa(conn, pagine)
    finally:
        conn.close()
    if scartate:
        print(f"{len(scartate)} pagine non importate:", *scartate, sep="\n  ", file=sys.stderr)
        sys.exit(1)


def importa(conn, pagine):
    """Salva una pagina alla volta: un file rovinato non fa perdere il lavoro già fatto.

    Restituisce l'elenco delle pagine non importate, con il motivo.
    """
    totale_attivita = totale_recensioni = 0
    scartate = []
    for pagina in pagine:
        try:
            attivita, recensioni = estrai(leggi_pagina(pagina))
            if not attivita:
                scartate.append(f"{pagina.name}: nessuna attività trovata")
                continue
            with conn:
                nuove = salva(conn, attivita, recensioni, pagina.name)
        except Exception as errore:  # qualunque sia il difetto del file, si passa al successivo
            scartate.append(f"{pagina.name}: {type(errore).__name__}: {errore}")
            continue
        totale_attivita += nuove[0]
        totale_recensioni += nuove[1]
    print(f"{len(pagine) - len(scartate)} pagine importate: "
          f"{totale_attivita} attività e {totale_recensioni} recensioni nuove")
    return scartate


if __name__ == "__main__":
    main()
