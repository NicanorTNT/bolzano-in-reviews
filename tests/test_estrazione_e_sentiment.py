import sqlite3

import pytest

from bolzano import sentiment
from bolzano.estrazione import SCHEMA, estrai, importa, salva
from bolzano.sentiment import leggi_risposta

PAGINA = """
<h1>Museo delle Ipotesi</h1>
<div data-automation="bubbleRatingValue">4,5</div>
<div data-automation="bubbleReviewCount">(1.234 recensioni)</div>
<div data-automation="reviewCard">
  <span class="biGQs"><a>utente_inventato</a></span>
  <div class="biGQs _P navcl"><span>Città Inventata</span><span>12 contributi</span></div>
  <svg data-automation="bubbleRatingImage"><title>4,0 su 5 bolle</title></svg>
  <h3><span class="yCeTE">Titolo inventato</span></h3>
  <div class="jXCrq">ago 2019 • In coppia</div>
  <div class="biGQs _P VImYz AWdfh"><span class="yCeTE" lang="it">Testo inventato.</span></div>
  <div class="biGQs VImYz ncFvv navcl">Scritta in data 27 agosto 2019</div>
</div>
"""


def test_estrai_recensione():
    attivita, recensioni = estrai(PAGINA)
    assert attivita[0]["nome_attivita"] == "Museo delle Ipotesi"
    assert attivita[0]["numero_recensioni"] == "1.234"
    assert recensioni == [{
        "utente_nome": "utente_inventato", "utente_localita": "Città Inventata", "valore_recensione": "4,0",
        "titolo_recensione": "Titolo inventato", "mese_visita": "ago 2019", "tipologia_viaggio": "In coppia",
        "testo_recensione": "Testo inventato.", "data_pubblicazione": "27 agosto 2019", "lingua": "it",
        "attivita": "Museo delle Ipotesi",
    }]


def test_senza_localita_non_si_confonde_con_i_contributi():
    pagina = PAGINA.replace("<span>Città Inventata</span>", "")
    assert estrai(pagina)[1][0]["utente_localita"] == "N/D"


def test_salva_non_duplica():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    assert salva(conn, *estrai(PAGINA), "pagina.mhtml") == (1, 1)
    assert salva(conn, *estrai(PAGINA), "pagina.mhtml") == (0, 0)


def test_risposta_del_modello_con_apostrofi():
    esito = leggi_risposta('Ecco: {"aspetti": {"prezzo": "negativo"}, "problema_principale": "l\'attesa", '
                           '"punto_forza": null}')
    assert esito["asp_prezzo"] == "negativo"
    assert esito["problema_principale"] == "l'attesa"
    assert esito["punto_forza"] is None


def test_risposta_non_valida():
    for grezza in ("non lo so", '{"aspetti": ', '{"aspetti": {"prezzo": "boh"}}', '{"aspetti": null}'):
        assert set(leggi_risposta(grezza).values()) == {None}


def test_pagina_senza_attivita_non_produce_nulla():
    assert estrai("<html><body>Pagina non disponibile</body></html>") == ([], [])


def test_un_file_rovinato_non_ferma_gli_altri(tmp_path):
    rovinata, buona = tmp_path / "1.mhtml", tmp_path / "2.html"
    rovinata.write_bytes(b"Content-Type: text/html; charset=inesistente\n\n<h1>x</h1>")
    buona.write_text(PAGINA, encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    scartate = importa(conn, [rovinata, buona])
    assert len(scartate) == 1 and scartate[0].startswith("1.mhtml")
    assert conn.execute("SELECT COUNT(*) FROM recensioni").fetchone() == (1,)


@pytest.fixture
def tre_recensioni():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO recensioni (attivita, utente_nome, testo_recensione, lingua) VALUES ('Museo', ?, 'Testo', ?)",
        [("a", "it"), ("b", "it"), ("c", "de")])
    return conn


def test_sentiment_solo_in_italiano(tre_recensioni, monkeypatch):
    monkeypatch.setattr(sentiment, "classifica", lambda testi: [("positive", 0.9)] * len(testi))
    assert sentiment.aggiungi_sentiment(tre_recensioni) == 2
    assert tre_recensioni.execute("SELECT lingua FROM recensioni WHERE sentiment IS NULL").fetchall() == [("de",)]


def test_aspetti_riprendono_dopo_una_interruzione(tre_recensioni, monkeypatch):
    chiamate = []

    def finto(testo):
        chiamate.append(testo)
        if len(chiamate) == 2:
            raise KeyboardInterrupt
        return leggi_risposta('{"aspetti": {"prezzo": "neutro"}}')

    monkeypatch.setattr(sentiment, "analizza_aspetti", finto)
    with pytest.raises(KeyboardInterrupt):
        sentiment.aggiungi_aspetti(tre_recensioni)
    assert sentiment.aggiungi_aspetti(tre_recensioni) == 1
    assert tre_recensioni.execute("SELECT COUNT(asp_prezzo) FROM recensioni").fetchone() == (2,)
