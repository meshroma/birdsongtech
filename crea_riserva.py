"""
birdsongtech - crea le pagine del sito per una nuova riserva.

Uso:  python crea_riserva.py <sigla>        es.  python crea_riserva.py cn
      python crea_riserva.py <sigla> --sovrascrivi   (rifa' anche le pagine gia' presenti)

1. aggiungi la riserva in riserve.json (sigla, cartella, nomi, coordinate, ente, ...);
2. lancia questo script: copia le pagine di torre-flavia/ nella cartella della nuova riserva
   e sostituisce nomi, ente e collegamenti con quelli della nuova riserva;
3. nella home della riserva (<cartella>/index.html) scrivi a mano la descrizione del territorio
   e i ringraziamenti: lo script lascia un testo da completare (cerca "DA SCRIVERE");
4. aggiungi le stazioni in raspberry/stazioni.csv con la colonna riserva = sigla.

Le pagine di ogni riserva poi sono indipendenti: una modifica a torre-flavia/ non passa alle altre.
CSS, script, foto e visualizzatore 3D sono invece comuni (cartella assets/).
"""
import json
import os
import re
import sys

CARTELLA = os.path.dirname(os.path.abspath(__file__))
MODELLO = "tf"                 # riserva da cui si copiano le pagine
PAGINE = ["index", "archivio", "player", "schema", "statistiche", "trasmissione", "apri_3d", "ricerca"]


def carica_riserve():
    with open(os.path.join(CARTELLA, "riserve.json"), encoding="utf-8") as f:
        return {r["sigla"]: r for r in json.load(f)}


def sostituzioni(m, n):
    """Coppie (testo della riserva modello, testo della nuova riserva), nell'ordine in cui applicarle."""
    link_m = f'<a href="{m["ente_url"]}" target="_blank" rel="noopener">{m["ente"]}</a>'
    link_n = f'<a href="{n["ente_url"]}" target="_blank" rel="noopener">{n["ente"]}</a>'
    return [
        # ente gestore, con e senza collegamento
        (f'{m["gestita"]} {link_m}', f'{n["gestita"]} {link_n}'),
        (f'{m["nome"]}, area protetta {m["gestita"]} {m["ente"]}.', f'{n["nome"]}, area protetta {n["gestita"]} {n["ente"]}.'),
        (f'{m["gestita"]} <strong>{m["ente"]}</strong>', f'{n["gestita"]} <strong>{n["ente"]}</strong>'),
        # nome dell'area protetta con le preposizioni
        (m["di_nome"], n["di_nome"]),
        (m["in_nome"], n["in_nome"]),
        (m["in_nome_breve"], n["in_nome_breve"]),
        (f'presso il {m["nome"]}', f'presso la {n["nome"]}' if n["in_nome"].startswith("nella") else f'presso il {n["nome"]}'),
        (f'{m["nome"]}, {m["luogo"]}.', f'{n["nome"]}, {n["luogo"]}.'),
        ("(" + m["luogo"].replace(" (", ", ").rstrip(")") + ")", "(" + n["luogo"].replace(" (", ", ").rstrip(")") + ")"),
        (f"'{m['nome']}'", f"'{n['nome']}'"),
        (m["nome"], n["nome"]),
        (f'Le voci della {m["nome_breve"]}', f'Le voci della {n["nome_breve"]}'),
        (f'A {m["nome_mappa"]} è', f'A {n["nome_mappa"]} è'),
        (f'>{m["nome"]}</a></div>', f'>{n["nome"]}</a></div>'),   # barra della riserva
        # parole legate all'ambiente della palude
        ("vegetazione della palude", "vegetazione della riserva"),
        ("ascolta la palude", "ascolta la riserva"),
        ("dalla stazione nella palude", "dalla stazione nella riserva"),
        ("I primi canti della palude", "I primi canti della riserva"),
        ("la vita della palude", "la vita della riserva"),
    ]


def sezione_da_scrivere(testo, id_titolo, titolo, corpo):
    """Sostituisce il contenuto di una <section> della home (riconosciuta dall'id del titolo)."""
    schema = re.compile(r'(<section class="sezione[^"]*" aria-labelledby="' + id_titolo + r'">).*?(</section>)', re.S)
    return schema.sub(lambda x: x.group(1) + f'\n    <h2 id="{id_titolo}">{titolo}</h2>\n{corpo}\n  ' + x.group(2), testo, count=1)


def crea(sigla, sovrascrivi=False):
    riserve = carica_riserve()
    if sigla not in riserve:
        sys.exit(f"Riserva '{sigla}' non trovata in riserve.json")
    m, n = riserve[MODELLO], riserve[sigla]
    origine = os.path.join(CARTELLA, m["cartella"])
    destinazione = os.path.join(CARTELLA, n["cartella"])
    os.makedirs(os.path.join(destinazione, "data"), exist_ok=True)
    for p in PAGINE:
        dest = os.path.join(destinazione, f"{p}.html")
        if os.path.exists(dest) and not sovrascrivi:
            print(f"  = {p}.html esiste gia' (non toccato)")
            continue
        with open(os.path.join(origine, f"{p}.html"), encoding="utf-8") as f:
            t = f.read()
        for a, b in sostituzioni(m, n):
            t = t.replace(a, b)
        if p == "index":
            t = sezione_da_scrivere(t, "t-territorio", n["nome"],
                                    '    <div class="prosa">\n      <p>DA SCRIVERE: descrizione del territorio.</p>\n    </div>')
            t = re.sub(r'(<section class="sezione ringraziamenti"[^>]*>\s*<h2[^>]*>[^<]*</h2>\s*)<p class="prosa">.*?</p>',
                       lambda x: x.group(1) + f'<p class="prosa">DA SCRIVERE: ringraziamenti per {n["ente"]}.</p>',
                       t, count=1, flags=re.S)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(t)
        restano = sorted(set(re.findall(r"[^.>]{0,40}(?:Torre Flavia|Ladispoli|[Pp]alude)[^.<]{0,40}", t)))
        print(f"  + {p}.html" + (f"  [controlla: {len(restano)} frasi con il nome della riserva modello]" if restano else ""))
        for r in restano:
            print(f"      ... {r.strip()} ...")
    print(f"Fatto. Ora completa i testi 'DA SCRIVERE' in {n['cartella']}/index.html e lancia pubblica.py.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    crea(sys.argv[1], "--sovrascrivi" in sys.argv)
