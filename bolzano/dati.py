"""Legge il database SQLite, converte i campi e toglie le recensioni doppie."""
import csv
import json
import re
import sqlite3
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

TIPI = [
    "Musei", "Piazze e vie", "Luoghi di culto", "Patrimonio storico",
    "Funivie e trasporti", "Natura e montagna", "Enogastronomia e locali",
    "Eventi e cultura", "Tour ed esperienze", "Shopping",
    "Sport e benessere", "Altro",
]
SENZA_NOME = "(senza nome)"
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
PRIMO_ANNO, ULTIMO_ANNO = 2012, 2025
# Sotto questa lunghezza due testi uguali possono essere una coincidenza ("Bellissimo!").
MIN_TESTO_COPIA = 40


@dataclass(frozen=True)
class Attivita:
    id: int
    nome: str
    categoria: str
    tipo: str
    voto: float | None
    recensioni_dichiarate: int | None


@dataclass(frozen=True)
class Recensione:
    id: int
    attivita: int
    utente: str
    localita: str | None
    testo: str
    anno: int | None
    mese: int | None
    voto: int
    sentiment: str | None
    viaggio: str | None
    lingua: str | None

    @property
    def visitatore(self):
        """Chi ha scritto: il solo nome non basta, perché esistono omonimi."""
        return self.utente, self.localita

    @property
    def nel_periodo(self):
        return self.anno is not None and PRIMO_ANNO <= self.anno <= ULTIMO_ANNO


def pulisci(valore):
    """I campi mancanti sono salvati come 'N/D' o stringa vuota."""
    testo = "" if valore is None else str(valore).strip()
    return None if testo in ("", "N/D", "None") else testo


def numero(valore):
    """'2.296' -> 2296, '4,5' -> 4.5. Il punto separa le migliaia solo se lo seguono tre cifre."""
    testo = pulisci(valore)
    if testo is None:
        return None
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", testo):
        return int(testo.replace(".", ""))
    testo = testo.replace(",", ".")
    return float(testo) if "." in testo else int(testo)


def mese_visita(valore):
    """'ago 2019' -> (2019, 8). Restituisce (None, None) se il mese manca."""
    testo = pulisci(valore)
    if testo is None:
        return None, None
    mese, anno = testo.lower().split()
    return int(anno), MESI.index(mese[:3]) + 1


def leggi_config(cartella):
    cartella = Path(cartella)
    with open(cartella / "tipi_visita.csv", encoding="utf-8", newline="") as f:
        tipi = {r["attivita"]: r["tipo"] for r in csv.DictReader(f)}
    sconosciuti = set(tipi.values()) - set(TIPI)
    if sconosciuti:
        raise ValueError(f"Tipi di visita non previsti: {sorted(sconosciuti)}")
    gruppi = json.loads((cartella / "gruppi.json").read_text(encoding="utf-8"))
    return tipi, gruppi


def leggi_db(percorso, tipi):
    """Apre il database in sola lettura e restituisce attività e recensioni.

    Le attività assenti da `tipi` diventano "Altro" e le recensioni senza voto si scartano:
    in entrambi i casi un avviso dice quante sono.
    """
    percorso = Path(percorso).resolve()
    opzioni = "?mode=ro"
    if not percorso.with_name(percorso.name + "-wal").exists():
        opzioni += "&immutable=1"  # così SQLite non crea file di servizio accanto al database
    conn = sqlite3.connect(percorso.as_uri() + opzioni, uri=True)
    try:
        righe_attivita = conn.execute(
            "SELECT id, nome_attivita, categoria, media_voti, numero_recensioni FROM attivita"
        ).fetchall()
        righe_recensioni = conn.execute(
            """SELECT id, attivita_id, utente_nome, utente_localita, testo_recensione,
                      mese_visita, valore_recensione, sentiment, tipologia_viaggio, lingua
               FROM recensioni ORDER BY id"""
        ).fetchall()
    finally:
        conn.close()

    attivita = [_attivita(riga, tipi) for riga in righe_attivita]
    attivita.sort(key=lambda a: (a.nome == SENZA_NOME, a.nome.casefold()))
    senza_tipo = [a.nome for a in attivita if a.nome not in tipi]
    if senza_tipo:
        warnings.warn(f"{len(senza_tipo)} attività senza tipo di visita, contate in Altro: {senza_tipo[:5]}",
                      stacklevel=2)

    recensioni = [r for r in map(_recensione, righe_recensioni) if r is not None]
    senza_voto = len(righe_recensioni) - len(recensioni)
    if senza_voto:
        warnings.warn(f"{senza_voto} recensioni senza voto scartate", stacklevel=2)
    return attivita, recensioni


def _attivita(riga, tipi):
    id_, nome, categoria, voto, dichiarate = riga
    nome = pulisci(nome) or SENZA_NOME
    voto = numero(voto)
    return Attivita(id_, nome, pulisci(categoria) or "", tipi.get(nome, "Altro"),
                    None if voto is None else float(voto), numero(dichiarate))


def _recensione(riga):
    id_, attivita, utente, localita, testo, visita, voto, sentiment, viaggio, lingua = riga
    voto = numero(voto)
    if voto is None:
        return None
    anno, mese = mese_visita(visita)
    return Recensione(id_, attivita, utente, pulisci(localita), pulisci(testo) or "", anno, mese,
                      int(voto), pulisci(sentiment), pulisci(viaggio), pulisci(lingua))


def togli_ripetute(recensioni):
    """Stesso utente, stessa attività, stesso testo: di solito cambia solo la data di un giorno."""
    viste, uniche = set(), []
    for r in recensioni:
        chiave = (r.attivita, r.utente, r.testo)
        if chiave not in viste:
            viste.add(chiave)
            uniche.append(r)
    return uniche


def togli_condivise(recensioni):
    """TripAdvisor mostra la stessa recensione sulla pagina dell'operatore e su quella del tour.

    Le copie senza mese di visita si scartano se ne esiste una con il mese. Se nessuna lo ha,
    resta quella della pagina con più recensioni. Se più copie hanno un proprio mese, l'utente
    ha riusato il testo per visite diverse: si tengono tutte.
    """
    per_attivita = Counter(r.attivita for r in recensioni)
    gruppi = defaultdict(list)
    for r in recensioni:
        if len(r.testo) >= MIN_TESTO_COPIA:
            gruppi[r.utente, r.testo].append(r)
    scartate = set()
    for copie in gruppi.values():
        if len(copie) < 2:
            continue
        tenute = [r for r in copie if r.mese] or [
            max(copie, key=lambda r: (per_attivita[r.attivita], -r.id))
        ]
        scartate |= {r.id for r in copie} - {r.id for r in tenute}
    return [r for r in recensioni if r.id not in scartate]
