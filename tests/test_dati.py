from dataclasses import replace

import pytest

from bolzano.dati import Recensione, mese_visita, numero, pulisci, togli_condivise, togli_ripetute

TESTO = "Un testo inventato abbastanza lungo da non essere una coincidenza."
BASE = Recensione(1, 10, "utente", None, TESTO, 2023, 7, 5, "positive", None, "it")


def senza_mese(**campi):
    return replace(BASE, anno=None, mese=None, **campi)


@pytest.mark.parametrize("valore, atteso", [
    ("2.296", 2296), ("1.234.567", 1234567), ("4,5", 4.5), ("4.5", 4.5), ("5", 5), ("N/D", None), (None, None),
])
def test_numero(valore, atteso):
    assert numero(valore) == atteso


def test_mese_visita():
    assert mese_visita("ago 2019") == (2019, 8)
    assert mese_visita("N/D") == (None, None)


def test_pulisci():
    assert pulisci(" N/D ") is None
    assert pulisci(" Piazza ") == "Piazza"


def test_ripetuta_nella_stessa_attivita():
    altra_attivita = replace(BASE, id=3, attivita=11)
    assert togli_ripetute([BASE, replace(BASE, id=2), altra_attivita]) == [BASE, altra_attivita]


def test_condivisa_resta_quella_con_il_mese():
    assert togli_condivise([senza_mese(id=1, attivita=11), replace(BASE, id=2)]) == [replace(BASE, id=2)]


def test_condivisa_senza_mese_resta_sulla_pagina_piu_recensita():
    piccola, grande = senza_mese(id=1, attivita=11), senza_mese(id=2, attivita=12)
    altra = replace(BASE, id=3, attivita=12, testo="Un'altra recensione inventata, diversa dalle precedenti.")
    assert togli_condivise([piccola, grande, altra]) == [grande, altra]


def test_localita_diversa_non_nasconde_la_copia():
    copia = senza_mese(id=2, attivita=11, localita="Città Inventata")
    assert togli_condivise([BASE, copia]) == [BASE]


def test_stesso_testo_per_due_visite_vere():
    altra = replace(BASE, id=2, attivita=11, mese=8)
    assert togli_condivise([BASE, altra]) == [BASE, altra]


def test_testo_breve_non_e_una_copia():
    brevi = [replace(BASE, testo="Bellissimo!"), senza_mese(id=2, attivita=11, testo="Bellissimo!")]
    assert togli_condivise(brevi) == brevi
