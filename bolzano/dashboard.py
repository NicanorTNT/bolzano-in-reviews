"""Crea la dashboard in un unico file HTML, senza testi delle recensioni né dati degli utenti.

Uso:
    python -m bolzano.dashboard --esempio    dati inventati, in docs/index.html
    python -m bolzano.dashboard              dati reali, in dati/dashboard.html (cartella esclusa da Git)

La pagina contiene una riga per recensione: quella con i dati reali non va pubblicata.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from . import dati, rete, testi

RADICE = Path(__file__).resolve().parent.parent
SENTIMENT = {"negative": 0, "neutral": 1, "positive": 2}
VIAGGI = {"In coppia": 1, "Con amici": 2, "Da solo": 3, "Per affari": 4}
LINGUE = {"it": 0, "de": 1, "en": 2, "it-x-mtfrom-en": 2, None: 4}
ALTRA_LINGUA = 3
AVVISO_ESEMPIO = ('<p class="k"><strong>Dati inventati.</strong> Attività, utenti e recensioni di questa pagina '
                  "non esistono: mostrano come funziona la dashboard. I risultati reali sono nel README.</p>")
SENZA_OSSERVAZIONI = "Con i dati reali qui compaiono le osservazioni sulla rete."


def righe_pubbliche(recensioni, attivita):
    """Solo i campi necessari ai grafici, ordinati in modo da non rivelare l'ordine di raccolta."""
    indice = {a.id: i for i, a in enumerate(attivita)}
    return sorted(
        [indice[r.attivita], r.anno or 0, r.mese or 0, r.voto, SENTIMENT.get(r.sentiment, -1),
         VIAGGI.get(r.viaggio, 0), LINGUE.get(r.lingua, ALTRA_LINGUA)]
        for r in recensioni)


def crea(db, cartella_config, esempio=False):
    """Restituisce l'HTML completo della dashboard."""
    tipi, config_gruppi = dati.leggi_config(cartella_config)
    attivita, lette = dati.leggi_db(db, tipi)
    senza_ripetute = dati.togli_ripetute(lette)
    recensioni = dati.togli_condivise(senza_ripetute)
    mappa, periodi = rete.analizza(recensioni, attivita, config_gruppi)

    raccolte = Counter(r.attivita for r in lette)
    contenuto = {
        "T": dati.TIPI,
        "A": [[a.nome, dati.TIPI.index(a.tipo), a.categoria, a.voto, a.recensioni_dichiarate, raccolte[a.id]]
              for a in attivita],
        "R": righe_pubbliche(recensioni, attivita),
        "G": mappa,
    }
    sommario = testi.Riepilogo(recensioni, attivita, periodi)
    risultati = testi.risultati_generici(sommario) if esempio else testi.risultati_bolzano(sommario)
    voci_rete = [SENZA_OSSERVAZIONI] if esempio else testi.rete_bolzano(sommario)
    azzerate = len({r.attivita for r in lette}) - len({r.attivita for r in recensioni})
    senza_gruppo = sum(g < 0 for g in mappa["g"])

    web = RADICE / "web"
    parti = {
        "__CSS__": (web / "stile.css").read_text(encoding="utf-8"),
        "__AVVISO__": AVVISO_ESEMPIO if esempio else "",
        "__RIS__": testi.elenco_risultati(risultati),
        "__RETE__": testi.elenco(voci_rete) + f'<p class="m">{testi.NOTA_RETE}</p>',
        "__GRU__": f"Le altre {senza_gruppo} strutture non hanno un gruppo: i dati sono pochi, oppure la "
                   "struttura si lega a entrambi.",
        "__ATT__": f"{azzerate} attività hanno recensioni raccolte ma zero visite recensite: le loro recensioni "
                   "sono le stesse di un'altra pagina e sono contate lì.",
        "__LIM__": testi.elenco(testi.limiti(
            sommario, len(lette), len(lette) - len(senza_ripetute), len(senza_ripetute) - len(recensioni))),
        "__JS__": (web / "app.js").read_text(encoding="utf-8"),
        # "<" va protetto, altrimenti un nome con "</script>" chiuderebbe il blocco dati.
        "__DATA__": json.dumps(contenuto, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
    }
    return riempi((web / "template.html").read_text(encoding="utf-8"), parti)


def riempi(modello, parti):
    """Sostituisce i segnaposto in un solo passaggio, senza toccare i testi appena inseriti."""
    presenti = set(re.findall(r"__[A-Z]+__", modello))
    if presenti != parti.keys():
        raise ValueError(f"segnaposto non corrispondenti: {sorted(presenti ^ parti.keys())}")
    return re.sub(r"__[A-Z]+__", lambda m: parti[m.group()], modello)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=RADICE / "dati" / "tripadvisor.db")
    parser.add_argument("--config", type=Path, default=RADICE / "config")
    parser.add_argument("--out", type=Path, help="file da creare")
    parser.add_argument("--esempio", action="store_true", help="usa i dati inventati della cartella esempio")
    args = parser.parse_args()
    if args.esempio:
        args.db, args.config = RADICE / "esempio" / "esempio.db", RADICE / "esempio"
    if args.out is None:
        args.out = RADICE / ("docs/index.html" if args.esempio else "dati/dashboard.html")
    if not args.db.exists():
        parser.error(f"database non trovato: {args.db}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(crea(args.db, args.config, args.esempio), encoding="utf-8", newline="\n")
    print(f"Creata {args.out} ({args.out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
