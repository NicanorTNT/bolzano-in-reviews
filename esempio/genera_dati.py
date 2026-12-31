"""Crea un piccolo database di attività, utenti e recensioni inventati.

Uso:
    python esempio/genera_dati.py

Serve a provare il codice senza distribuire recensioni reali. Contiene apposta i due tipi di
doppioni trovati nei dati veri, in numero noto, così i test possono controllarli.
"""
import csv
import json
import random
import sqlite3
import sys
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARTELLA.parent))

from bolzano.dati import MESI  # noqa: E402
from bolzano.estrazione import SCHEMA  # noqa: E402

CENTRO = [("Piazza Esempio", "Piazze e vie"), ("Via dei Prototipi", "Piazze e vie"),
          ("Chiesa di San Campione", "Luoghi di culto"), ("Fontana di Prova", "Patrimonio storico"),
          ("Piazza del Collaudo", "Piazze e vie"), ("Mercatino Immaginario", "Shopping")]
MUSEI = [("Museo delle Ipotesi", "Musei"), ("Museo del Dato Mancante", "Musei"),
         ("Castel Finto", "Patrimonio storico"), ("Funivia Fittizia", "Funivie e trasporti"),
         ("Galleria delle Bozze", "Musei"), ("Parco Segnaposto", "Natura e montagna")]
ALTRE = [("Operatore Tour Inventato", "Tour ed esperienze"), ("Tour Inventato in Auto", "Tour ed esperienze"),
         ("Osteria del Test", "Enogastronomia e locali"), ("Teatro Simulato", "Eventi e cultura"),
         ("Piscina Dimostrativa", "Sport e benessere"), ("Attività Senza Recensioni", "Altro")]
OPERATORE, TOUR, VUOTA = ALTRE[0][0], ALTRE[1][0], ALTRE[-1][0]

VISITATORI = 700
RIPETUTE = 12
CONDIVISE = 20
MESI_ESTESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
               "settembre", "ottobre", "novembre", "dicembre"]
PESO_MESI = [5, 3, 3, 5, 6, 7, 11, 15, 9, 6, 6, 18]


def genera(percorso):
    caso = random.Random(42)
    percorso = Path(percorso)
    percorso.unlink(missing_ok=True)
    conn = sqlite3.connect(percorso)
    conn.executescript(SCHEMA)
    tutte = CENTRO + MUSEI + ALTRE
    conn.executemany(
        "INSERT INTO attivita (nome_attivita, categoria, media_voti, numero_recensioni) VALUES (?, ?, ?, ?)",
        [(nome, tipo, f"{caso.uniform(3.5, 5):.1f}".replace(".", ","), "1.000") for nome, tipo in tutte])
    ids = dict(conn.execute("SELECT nome_attivita, id FROM attivita"))

    def recensione(utente, nome, anno, mese, testo, con_mese=True, giorno=None):
        voto = caso.choices([1, 2, 3, 4, 5], [2, 3, 10, 30, 55])[0]
        riga = {
            "attivita_id": ids[nome], "attivita": nome, "utente_nome": utente, "utente_localita": "Città Inventata",
            "valore_recensione": str(voto), "titolo_recensione": f"Titolo inventato, voto {voto}",
            "mese_visita": f"{MESI[mese - 1]} {anno}" if con_mese else "N/D",
            "tipologia_viaggio": caso.choice(["In coppia", "Con amici", "Da solo", "N/D"]),
            "testo_recensione": testo,
            "data_pubblicazione": f"{giorno or caso.randint(1, 27)} {MESI_ESTESI[mese - 1]} {anno}",
            "lingua": caso.choices(["it", "de", "en"], [8, 1, 1])[0],
            "sentiment": "positive" if voto > 3 else "neutral" if voto == 3 else "negative",
        }
        conn.execute(f"INSERT INTO recensioni ({', '.join(riga)}) VALUES ({', '.join('?' * len(riga))})",
                     list(riga.values()))

    n = 0
    for v in range(VISITATORI):
        utente = f"utente_inventato_{v:04d}"
        anno = caso.choices(range(2012, 2026), [2, 4, 7, 12, 17, 13, 12, 11, 4, 3, 4, 4, 4, 3])[0]
        mese = caso.choices(range(1, 13), PESO_MESI)[0]
        preferite, meno = caso.choice([(CENTRO, MUSEI), (MUSEI, CENTRO)])
        scelte = caso.sample(preferite, caso.choice([1, 2, 3]))
        if caso.random() < 0.25:
            scelte.append(caso.choice(meno))
        if caso.random() < 0.2:
            scelte.append(caso.choice(ALTRE[2:-1]))
        for nome, _ in scelte:
            n += 1
            recensione(utente, nome, anno, mese, f"Testo inventato numero {n}: serve solo a provare il programma.")

    # Stessa recensione letta due volte, con la data spostata di un giorno.
    for v in range(RIPETUTE):
        for giorno in (10, 11):
            recensione(f"utente_ripetuto_{v:02d}", "Osteria del Test", 2018, 5,
                       f"Recensione ripetuta numero {v}: la data cambia di un giorno.", giorno=giorno)
    # Stessa recensione sulla pagina dell'operatore e su quella del tour, dove manca il mese.
    for v in range(CONDIVISE):
        for nome, con_mese in ((OPERATORE, True), (TOUR, False)):
            recensione(f"utente_condiviso_{v:02d}", nome, 2023, 7,
                       f"Recensione condivisa numero {v}: compare su due pagine diverse.", con_mese)
    conn.commit()
    conn.close()


def scrivi_config(cartella):
    with open(cartella / "tipi_visita.csv", "w", encoding="utf-8", newline="") as f:
        scrittore = csv.writer(f, lineterminator="\n")
        scrittore.writerow(["attivita", "categoria_tripadvisor", "tipo"])
        scrittore.writerows((nome, tipo, tipo) for nome, tipo in CENTRO + MUSEI + ALTRE)
    gruppi = [{"nome": "Centro inventato", "nucleo": [n for n, _ in CENTRO]},
              {"nome": "Musei inventati", "nucleo": [n for n, _ in MUSEI]}]
    (cartella / "gruppi.json").write_text(json.dumps(gruppi, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    genera(CARTELLA / "esempio.db")
    scrivi_config(CARTELLA)
    print(f"Creato {CARTELLA / 'esempio.db'}")
