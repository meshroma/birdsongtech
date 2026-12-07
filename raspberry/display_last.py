import os
import subprocess
import csv
import time
from datetime import datetime, timedelta

# Display LCD della stazione base: mostra a colpo d'occhio se la radio riceve.
# Legge il registro grezzo scritto da gateway.py (stesso file e stesso formato di prima).
# Cambia solo il testo stampato: driver, framebuffer e servizio restano invariati.
# Solo caratteri semplici: la console del display non mostra icone ed emoji.

CSV_FILENAME = "/home/pi/log sistema di ascolto Birdsong Palude Torre Flavia.csv"
RADIO_FILENAME = "/home/pi/radio.csv"     # qualita' del segnale, scritto da gateway.py
SOGLIA = 80              # un file e' "valido" da questa affidabilita' (%) in su
FINESTRA_MINUTI = 15     # i messaggi arrivati entro 15 minuti fanno parte della stessa ricezione
LINEA = "=" * 36

# Una schermata per stazione, alternate ogni ALTERNANZA_S secondi.
# Per aggiungere una riserva basta una riga: (sigla della stazione, nome sul display, max 30 caratteri).
STAZIONI = [
    ("TF01", "Palude di Torre Flavia"),
    ("CM01", "Canale Monterano"),
]
ALTERNANZA_S = 20


def leggi_righe():
    if not os.path.exists(CSV_FILENAME):
        return []
    try:
        with open(CSV_FILENAME, mode='r', newline='', encoding='utf-8') as file:
            righe = list(csv.reader(file))
        return [r for r in righe[1:] if len(r) >= 3]    # salta l'intestazione e le righe incomplete
    except Exception:
        return []


def temperatura_cpu():
    """Temperatura del processore del Raspberry, es. '48.3 C'."""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return f"{int(f.read().strip()) / 1000:.1f} C"
    except Exception:
        return "---"


def memoria_sd(usati_mb, totali_mb):
    """Spazio usato sulla microSD della stazione (dal BS1 H, firmware 0.6), es. '6,13/59,62 GB (10%)'."""
    if not usati_mb or not totali_mb:
        return "---"
    gb = lambda mb: f"{mb / 1024:.2f}".replace(".", ",")
    return f"{gb(usati_mb)}/{gb(totali_mb)} GB ({round(100 * usati_mb / totali_mb)}%)"


def indirizzo_ip():
    """Indirizzo del Raspberry sulla rete di casa (per ssh e scp); '---' se non e' collegato."""
    try:
        uscita = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=3).stdout.split()
        ipv4 = [x for x in uscita if x.count(".") == 3]
        return ipv4[0] if ipv4 else "---"
    except Exception:
        return "---"


def segnale(nodi):
    """SNR, RSSI e salti dell'ultimo messaggio BS1 ricevuto dai nodi radio della stazione (da radio.csv)."""
    if not nodi or not os.path.exists(RADIO_FILENAME):
        return None
    try:
        with open(RADIO_FILENAME, mode='r', newline='', encoding='utf-8') as file:
            righe = [r for r in csv.DictReader(file) if r.get("tipo") in ("H", "D") and r.get("nodo") in nodi]
    except Exception:
        return None
    if not righe:
        return None
    r = righe[-1]
    parti = []
    if r.get("snr"):
        try:
            parti.append(f"SNR {float(r['snr']):.1f} dB")
        except ValueError:
            pass
    if r.get("rssi"):
        parti.append(f"RSSI {r['rssi']}")
    if r.get("hop") != "":
        parti.append(f"HOP {r['hop']}")
    return "  ".join(parti)[:34] or None


def data_ora(testo):
    try:
        return datetime.strptime(testo, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def riepilogo(sigla_stazione):
    righe = leggi_righe()
    bs1 = [r for r in righe if (r[2].startswith("BS1 H") or r[2].startswith("BS1 D"))
           and r[2].split()[2:3] == [sigla_stazione]]
    if not bs1:
        return None
    ultima = bs1[-1]
    quando = data_ora(ultima[0])

    # nodo: sigla della stazione (es. TF01) e identificativo radio
    parti = ultima[2].split()
    sigla = parti[2] if len(parti) > 2 and ultima[2].startswith("BS1") else ""
    nodo = f"{sigla} ({ultima[1]})" if sigla else ultima[1] or "---"
    if len(nodo) > 34:
        nodo = nodo[:31] + "..."

    # file validi nell'ultima ricezione: tutti i messaggi D arrivati a breve distanza dall'ultimo
    validi = None
    messaggi_d = [r for r in bs1 if r[2].startswith("BS1 D")]
    if messaggi_d:
        fine = data_ora(messaggi_d[-1][0])
        validi = 0
        for r in reversed(messaggi_d):
            t = data_ora(r[0])
            if fine and t and fine - t > timedelta(minutes=FINESTRA_MINUTI):
                break
            p = r[2].split(" ", 5)
            record = p[5] if len(p) > 5 else ""
            for rec in filter(None, record.split(";")):
                campi = rec.split(",")
                if len(campi) > 2 and campi[2].strip().isdigit() and int(campi[2]) >= SOGLIA:
                    validi += 1

    # microSD della stazione: dall'ultimo messaggio H che la riporta (campi 14 e 15, firmware 0.6)
    sd_usati = sd_totali = None
    for r in reversed(bs1):
        p = r[2].split()
        if r[2].startswith("BS1 H") and len(p) > 14 and p[13].isdigit() and p[14].isdigit():
            sd_usati, sd_totali = int(p[13]), int(p[14])
            break

    # batteria: dall'ultimo messaggio H (4o campo) o D (5o campo)
    batteria = None
    for r in reversed(bs1):
        p = r[2].split()
        campo = 3 if r[2].startswith("BS1 H") else 4
        if len(p) > campo and p[campo].isdigit():
            batteria = int(p[campo])
            break

    return {
        "quando": quando.strftime("%d/%m/%Y %H:%M") if quando else ultima[0],
        "nodo": nodo,
        "validi": validi,
        "batteria": batteria,
        "sd": memoria_sd(sd_usati, sd_totali),
        "nodi": {r[1] for r in bs1},     # identificativi radio usati dalla stazione
    }


def schermata(i):
    sigla, nome = STAZIONI[i]
    r = riepilogo(sigla)
    radio = segnale(r["nodi"]) if r else None
    pagina = f"{i + 1}/{len(STAZIONI)}"
    titolo = f" {nome}"[:35 - len(pagina)].ljust(35 - len(pagina)) + pagina
    righe = [LINEA, titolo, LINEA,
             f" IP RASPBERRY: {indirizzo_ip()}", f" TEMP CPU RASPBERRY: {temperatura_cpu()}"]
    if r is None:
        righe += [" ULTIMA RICEZIONE: in attesa di dati", "",
                  " NODO MITTENTE:", f" {sigla}: nessun messaggio",
                  f" FILE VALIDI ({SOGLIA}% O PIU'):", " ---",
                  " BATTERIA STAZIONE: ---", " SD STAZIONE: ---"]
    else:
        if r["validi"] is None:
            validi = " Nessun canto ricevuto"
        else:
            validi = f" {r['validi']} nell'ultima ricezione"
        righe += [f" ULTIMA RICEZIONE: {r['quando']}", "",
                  " NODO MITTENTE:", f" {r['nodo']}",
                  f" FILE VALIDI ({SOGLIA}% O PIU'):", validi,
                  f" BATTERIA STAZIONE: {r['batteria']}%" if r["batteria"] is not None else " BATTERIA STAZIONE: ---",
                  f" SD STAZIONE: {r['sd']}"]
    righe += [" SEGNALE RADIO ULTIMO MESSAGGIO:", f" {radio}" if radio else " ---"]
    righe += [LINEA]
    return "\n".join(righe)


ultimo_stato = ""
while True:
    testo = schermata(int(time.time() // ALTERNANZA_S) % len(STAZIONI))
    if testo != ultimo_stato:
        os.system('clear')  # Pulisce lo schermo LCD
        print(testo, end="", flush=True)   # senza a capo finale: 16 righe esatte, niente scorrimento
        ultimo_stato = testo
    time.sleep(2)
