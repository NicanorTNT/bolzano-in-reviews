import json
import re
import shutil
import sqlite3

import genera_dati
import pytest

from bolzano import dati, rete, testi
from bolzano.dashboard import AVVISO_ESEMPIO, RADICE, crea, riempi


@pytest.fixture(scope="module")
def database(tmp_path_factory):
    cartella = tmp_path_factory.mktemp("esempio")
    genera_dati.genera(cartella / "esempio.db")
    genera_dati.scrivi_config(cartella)
    return cartella


@pytest.fixture(scope="module")
def pagina(database):
    return crea(database / "esempio.db", database, esempio=True)


@pytest.fixture(scope="module")
def contenuto(pagina):
    return json.loads(re.search(r'type="application/json">(.*?)</script>', pagina, re.DOTALL).group(1))


def test_doppioni_noti(database):
    tipi, _ = dati.leggi_config(database)
    _, lette = dati.leggi_db(database / "esempio.db", tipi)
    senza_ripetute = dati.togli_ripetute(lette)
    recensioni = dati.togli_condivise(senza_ripetute)
    assert len(lette) - len(senza_ripetute) == genera_dati.RIPETUTE
    assert len(senza_ripetute) - len(recensioni) == genera_dati.CONDIVISE


def test_nessun_dato_personale(pagina):
    for vietato in ("utente_", "Città Inventata", "Testo inventato", "Titolo inventato", "Recensione condivisa"):
        assert vietato not in pagina


def test_ogni_riga_ha_solo_i_campi_previsti(contenuto):
    assert all(len(riga) == 7 and all(isinstance(v, int) for v in riga) for riga in contenuto["R"])


def test_pagina_completa_e_senza_risorse_esterne(pagina):
    assert not re.search(r"__[A-Z]+__", pagina)
    assert not re.search(r'(?:src|href)="https?:', pagina)


def test_i_gruppi_ritrovano_quelli_inventati(contenuto):
    mappa = contenuto["G"]
    gruppo = {contenuto["A"][n][0]: g for n, g in zip(mappa["n"], mappa["g"], strict=True)}
    assert all(gruppo[nome] == 0 for nome, _ in genera_dati.CENTRO)
    assert all(gruppo[nome] == 1 for nome, _ in genera_dati.MUSEI)


def test_rete_conta_le_persone_in_comune():
    def da(utente, attivita):
        return dati.Recensione(1, attivita, utente, None, "", 2019, 5, 5, "positive", None, "it")

    periodo = rete.rete_periodo([da("a", 10), da("a", 11), da("b", 10), da("b", 11), da("c", 10)], 2019, 2019)
    assert periodo["archi"] == {(10, 11): 2}
    assert (periodo["persone"], periodo["persone_con_piu"]) == (3, 2)


@pytest.fixture
def modifica(database, tmp_path):
    """Copia il database di esempio ed esegue una modifica SQL sulla copia."""
    def esegui(sql):
        copia = shutil.copy(database / "esempio.db", tmp_path / "copia.db")
        conn = sqlite3.connect(copia)
        with conn:
            conn.execute(sql)
        conn.close()
        return copia
    return esegui


def test_recensione_senza_voto_scartata_con_avviso(database, modifica):
    tipi, _ = dati.leggi_config(database)
    _, tutte = dati.leggi_db(database / "esempio.db", tipi)
    copia = modifica("UPDATE recensioni SET valore_recensione = 'N/D' WHERE id = 5")
    with pytest.warns(UserWarning, match="1 recensioni senza voto"):
        _, lette = dati.leggi_db(copia, tipi)
    assert len(lette) == len(tutte) - 1


def test_attivita_senza_tipo_segnalata(database, modifica):
    tipi, _ = dati.leggi_config(database)
    copia = modifica("INSERT INTO attivita (nome_attivita) VALUES ('Attività Mai Vista')")
    with pytest.warns(UserWarning, match="Attività Mai Vista"):
        attivita, _ = dati.leggi_db(copia, tipi)
    assert {a.nome: a.tipo for a in attivita}["Attività Mai Vista"] == "Altro"


def test_sentiment_mancante_non_conta_come_non_positivo(database, modifica):
    tipi, _ = dati.leggi_config(database)
    _, recensioni = dati.leggi_db(modifica(
        "UPDATE recensioni SET sentiment = NULL WHERE sentiment != 'positive'"), tipi)
    assert testi.positive(recensioni) == 100


@pytest.mark.parametrize("gruppi, messaggio", [
    ([{"nome": "Solo", "nucleo": []}], "due gruppi"),
    ([{"nome": "A", "nucleo": ["Luogo Assente"]}, {"nome": "B", "nucleo": []}], "Luogo Assente"),
])
def test_gruppi_non_validi(gruppi, messaggio):
    with pytest.raises(ValueError, match=messaggio):
        rete.analizza([dati.Recensione(1, 1, "a", None, "", 2019, 5, 5, None, None, "it"),
                       dati.Recensione(2, 2, "a", None, "", 2019, 5, 5, None, None, "it"),
                       dati.Recensione(3, 1, "b", None, "", 2019, 5, 5, None, None, "it"),
                       dati.Recensione(4, 2, "b", None, "", 2019, 5, 5, None, None, "it")], [], gruppi)


def test_riempi_non_tocca_i_testi_inseriti():
    assert riempi("__A__ __B__", {"__A__": "scrivo __B__", "__B__": "fine"}) == "scrivo __B__ fine"
    with pytest.raises(ValueError, match="__B__"):
        riempi("__A__ __B__", {"__A__": ""})


def test_una_conclusione_smentita_ferma_il_programma():
    with pytest.raises(ValueError, match="i musei crescono"):
        testi.verifica(False, "i musei crescono")


def test_la_pagina_pubblicata_usa_i_dati_inventati(pagina):
    pubblicata = (RADICE / "docs" / "index.html").read_text(encoding="utf-8")
    assert AVVISO_ESEMPIO in pubblicata
    assert pubblicata == pagina, "rigenera la pagina con: python -m bolzano.dashboard --esempio"
