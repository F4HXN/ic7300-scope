#!/usr/bin/env python3
"""Serveur CAT : met le port CI-V de l'IC-7300 à disposition sur le réseau.

Tourne sur le PC relié à la radio. L'appli d'un autre PC s'y connecte avec
--remote (ou --port socket://<ce PC>:7300). Jusqu'à six PC à la fois : le
plus ancien est le pilote, les autres règlent fréquence et mode mais ne
peuvent ni faire émettre ni éteindre la radio. Un PC qui commence par
« SECOND\n » (SDR Modulaire) reste toujours en second, même arrivé le premier. Le port série n'est
ouvert que pendant la connexion, l'appli locale peut s'en servir le reste du
temps.

Sécurité : à la déconnexion, même brutale (câble, Wi-Fi, PC planté), la radio
est remise en réception. Une connexion morte est détectée en ~10 s. Si le
pilote part, le plus ancien PC en second devient pilote.

Surveillance : le trafic CI-V est recopié sur un socket local
($XDG_RUNTIME_DIR/ic7300-cat-monitor.sock), une ligne JSON par trame, pour la
fenêtre de serveur_gui.py.

Commandes : une fenêtre de surveillance peut écrire sur ce socket une ligne
JSON {"id": …, "cmd": "marche" | "arret" | "deconnecter"} ; la réponse
{"ev": "reponse", "id": …, "ok": …, "msg": …} ne part qu'à elle. Le PC
déconnecté est refusé pendant KICK_S secondes (son appli se reconnecte seule).
"""
import argparse
import collections
import glob
import ipaddress
import json
import os
import select
import socket
import sys
import time

import subprocess

import serial

LOCAL_NETWORKS = "127.0.0.0/8,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
PTT_OFF = bytes([0xFE, 0xFE, 0x94, 0xE0, 0x1C, 0x00, 0x00, 0xFD])
POWER_ON = bytes([0xFE] * 175 + [0xFE, 0xFE, 0x94, 0xE0, 0x18, 0x01, 0xFD])   # réveil + marche
POWER_OFF = bytes([0xFE, 0xFE, 0x94, 0xE0, 0x18, 0x00, 0xFD])
KICK_S = 600
PROBE_S = 10                    # radio libre : marche / arrêt relu toutes les 10 s
READ_FREQ = bytes([0xFE, 0xFE, 0x94, 0xE0, 0x03, 0xFD])
BANS_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ic7300-cat-refus.json")
MONITOR_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"),
                            "ic7300-cat-monitor.sock")


class Monitor:
    """Socket local où les fenêtres de surveillance lisent le trafic.

    Une fenêtre trop lente est déconnectée plutôt que de ralentir la radio.
    """

    def __init__(self, path):
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(path)
        self.sock.listen(4)
        self.sock.setblocking(False)
        self.watchers = []
        self.inbox = {}             # fenêtre → début de ligne de commande reçu
        self.client = None
        self.pending = {"tx": b"", "rx": b""}

    def accept(self):
        conn, _ = self.sock.accept()
        conn.setblocking(False)
        self.watchers.append(conn)
        self.inbox[conn] = b""
        self._send(conn, {"ev": "client", "host": self.client})

    def commands(self, ready):
        """Commandes JSON lues sur les fenêtres prêtes : [(fenêtre, dict)]."""
        found = []
        for conn in [c for c in self.watchers if c in ready]:
            try:
                data = conn.recv(4096)
            except OSError:
                data = b""
            if not data:
                self._drop(conn)
                continue
            *lines, self.inbox[conn] = (self.inbox[conn] + data).split(b"\n")
            self.inbox[conn] = self.inbox[conn][-4096:]
            for line in lines:
                try:
                    command = json.loads(line)
                    if isinstance(command, dict):
                        found.append((conn, command))
                except ValueError:
                    pass
        return found

    def reply(self, conn, command, ok, msg):
        if conn in self.watchers:
            self._send(conn, {"ev": "reponse", "id": command.get("id"), "ok": ok,
                              "msg": msg, "t": time.time()})

    def emit(self, **event):
        event["t"] = time.time()
        for conn in list(self.watchers):
            self._send(conn, event)

    def _send(self, conn, event):
        line = json.dumps(event).encode() + b"\n"
        try:
            if conn.send(line) == len(line):
                return
        except OSError:
            pass
        self._drop(conn)

    def _drop(self, conn):
        if conn in self.watchers:
            self.watchers.remove(conn)
        self.inbox.pop(conn, None)
        conn.close()

    def set_client(self, host):
        self.client = host
        self.pending = {"tx": b"", "rx": b""}
        self.emit(ev="client", host=host)

    def traffic(self, direction, data):
        """direction : "tx" vers la radio, "rx" venant de la radio."""
        if not self.watchers:
            return
        *frames, rest = (self.pending[direction] + data).split(b"\xfd")
        self.pending[direction] = rest[-512:]
        for frame in frames:
            start = frame.find(b"\xfe\xfe")
            if start >= 0:          # le préambule de réveil (FE x 175) est raccourci
                body = frame[start:].lstrip(b"\xfe")
                self.emit(ev="frame", dir=direction,
                          hex=(b"\xfe\xfe" + body + b"\xfd").hex(" "))


monitor = None
banned = {}                     # hôte → fin du refus (heure murale) après « deconnecter »


def load_bans():
    """Refus en cours, gardés si le service redémarre."""
    try:
        with open(BANS_PATH) as f:
            banned.update({h: t for h, t in json.load(f).items() if t > time.time()})
    except (OSError, ValueError, AttributeError):
        pass


def ban(host):
    banned[host] = time.time() + KICK_S
    try:
        with open(BANS_PATH + ".tmp", "w") as f:
            json.dump({h: t for h, t in banned.items() if t > time.time()}, f)
        os.replace(BANS_PATH + ".tmp", BANS_PATH)
    except OSError as e:
        log(f"refus non enregistré : {e}")
busy_logged = set()             # postes refusés pendant la liaison en cours


def radio_port():
    """Port CI-V de l'IC-7300 branchée, quel que soit son numéro de série."""
    if sys.platform == "win32":
        from serial.tools import list_ports
        ports = [p.device for p in list_ports.comports()
                 if "IC-7300" in (p.description or "").upper()]
        return ports[0] if len(ports) == 1 else ""
    ports = sorted(glob.glob("/dev/serial/by-id/*IC-7300*-if00-port0"))
    return ports[0] if ports else "/dev/ttyUSB0"


def log(message):
    print(time.strftime("%H:%M:%S"), message, flush=True)
    if monitor:
        monitor.emit(ev="log", msg=message)


def keepalive(conn):
    conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 4)
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 2)
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


def open_radio(args):
    ser = serial.Serial(None, args.baud, timeout=0, exclusive=True)
    ser.port = args.serial or radio_port()   # radio branchée après le démarrage
    ser.dtr = False             # au repos : USB Keying (CW) sur DTR manipulerait la radio
    ser.open()
    return ser


def power(ser, on):
    """Marche / arrêt (CI-V 18) ; vrai si la radio répond OK (FB)."""
    for _ in range(3 if on else 1):
        ser.reset_input_buffer()
        ser.write(POWER_ON if on else POWER_OFF)
        ser.flush()
        monitor.traffic("tx", POWER_ON[-7:] if on else POWER_OFF)
        buffer, deadline = b"", time.monotonic() + (1.0 if on else 0.5)
        while time.monotonic() < deadline:
            buffer += ser.read(64)
            # écho de la commande puis réponse de la radio vers le PC (E0 94)
            if b"\xfe\xfe\xe0\x94\xfb\xfd" in buffer:
                monitor.traffic("rx", b"\xfe\xfe\xe0\x94\xfb\xfd")
                return True
            time.sleep(0.02)
        time.sleep(0.5)
    return False


def probe(args):
    """Radio libre : la radio est-elle en marche ? (marche, fréquence en Hz).

    Arrêtée, l'IC-7300 répond encore NG (FA) ; sans réponse, câble ou radio
    hors tension. None si le port est pris (appli IC-7300 Scope ouverte ici)."""
    try:
        ser = open_radio(args)
    except serial.SerialException:
        return None, None
    try:
        ser.reset_input_buffer()
        ser.write(READ_FREQ)
        ser.flush()
        buffer, deadline = b"", time.monotonic() + 0.4
        while time.monotonic() < deadline:
            buffer += ser.read(64)
            for frame in buffer.split(b"\xfd"):
                body = frame.lstrip(b"\xfe")
                if body[:3] == b"\xe0\x94\x03" and len(body) == 8:
                    digits = "".join(f"{b >> 4}{b & 15}" for b in reversed(body[3:8]))
                    return True, int(digits)
                if body[:3] == b"\xe0\x94\xfa":
                    return False, None
            time.sleep(0.02)
        return False, None
    except (serial.SerialException, OSError):
        return None, None
    finally:
        ser.close()


def command_idle(conn, command, args):
    """Commande reçue sans PC distant : le port série est ouvert le temps de l'envoyer."""
    cmd = command.get("cmd")
    if cmd == "deconnecter":
        return monitor.reply(conn, command, False, "aucun PC distant connecté")
    if cmd not in ("marche", "arret"):
        return monitor.reply(conn, command, False, f"commande inconnue : {cmd}")
    try:
        ser = open_radio(args)
    except serial.SerialException as e:
        return monitor.reply(conn, command, False,
                             f"port série indisponible ({e}) : l'appli tourne-t-elle sur ce PC ?")
    try:
        ok = power(ser, cmd == "marche")
    finally:
        ser.close()
    if ok:
        monitor.emit(ev="alimentation", marche=cmd == "marche")
    action = "mise en marche" if cmd == "marche" else "arrêt"
    log(f"{action} demandée par la surveillance : {'OK' if ok else 'pas de réponse'}")
    monitor.reply(conn, command, ok, f"{action} : " + (
        "OK" if ok else "la radio ne répond pas (CI-V USB Baud Rate sur 115200, pas Auto ?)"))


def cut_audio(host):
    """Coupe les liaisons son (PipeWire TCP 4713) ouvertes par ce poste ; nombre coupé.

    Le tunnel son de l'appli distante ne se recrée pas seul : il faudra la relancer."""
    try:
        out = subprocess.run(["pactl", "list", "clients"], capture_output=True,
                             text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    # pactl n'a pas de kill-client : on détruit l'objet PipeWire du client
    cut = 0
    for block in out.split("\nClient ")[0:]:
        fields = dict(line.strip().split(" = ", 1) for line in block.splitlines() if " = " in line)
        peer = fields.get("pulse.server.peer", "").strip('"')
        ident = fields.get("object.id", "").strip('"')
        if ident.isdigit() and peer.rsplit(":", 1)[0].strip("[]") == host:
            if subprocess.run(["pw-cli", "destroy", ident], capture_output=True,
                              timeout=5).returncode == 0:
                cut += 1
    return cut


CLIENTS_MAX = 6                 # le pilote + cinq PC en second (Morse, SSTV, SDR Modulaire…)
# Trames interdites aux PC en second : seul le pilote peut faire émettre ou éteindre la radio.
SECOND_INTERDIT = {0x17: "texte CW", 0x18: "marche / arrêt", 0x28: "message vocal"}


def interdit_second(frame):
    """Raison du refus d'une trame CI-V (FE FE 94 E0 cmd … FD) d'un PC en second, ou ""."""
    body = frame.lstrip(b"\xfe")
    if len(body) < 3:
        return ""
    cmd, data = body[2], body[3:].rstrip(b"\xfd")
    if cmd == 0x1C and data[:1] == b"\x00" and len(data) > 1:
        return "PTT"                # 1C 00 seul = lecture de l'état d'émission, permise
    return SECOND_INTERDIT.get(cmd, "")


ATTENTE_RADIO = 0.25           # s : délai maximal de réponse de la radio avant la question suivante

TRACE = open(os.environ["CAT_TRACE"], "a") if os.environ.get("CAT_TRACE") else None   # diagnostic


class Aiguilleur:
    """Rend chaque réponse de la radio au PC qui a posé la question.

    Sans lui, toutes les réponses partent à tous les PC : un logiciel comme Hamlib (WSJT-X)
    prend alors la mesure demandée par un autre PC pour la réponse à sa propre question et
    abandonne (« wrong frame »). Règles :
      - trame de la radio pour tous (destinataire 00 : fréquence ou mode changés en façade),
        ou réponse que personne n'attend : à tous les PC ;
      - données du spectre (27 00) : seulement aux PC qui ont envoyé une commande 27 ;
      - réponse de données : au plus ancien PC dont la question commence pareil
        (même commande, même sous-commande) ;
      - accord FB / refus FA : au plus ancien PC encore en attente (la radio répond dans l'ordre) ;
      - écho d'une trame d'un PC (destinataire 94) : à ce PC seulement."""

    DELAI = 1.0                 # s : une question sans réponse est oubliée
    DELAI_PERDUES = 2.0         # s : une réponse en retard retrouve encore son PC

    def __init__(self):
        self.attente = []       # [(heure, client, octets de la question après l'en-tête)]
        self.perdues = []       # questions passées sans réponse à temps : leur réponse peut arriver en retard
        self.tampon = b""
        self.spectre = set()    # clients qui ont envoyé une commande 27 (scope)

    @staticmethod
    def corps(trame):
        t = trame.lstrip(b"\xfe")
        return t[:2], t[2:].rstrip(b"\xfd")       # (destinataire, source), commande et données

    def question(self, client, trame):
        _, q = self.corps(trame)
        if q[:1] == b"\x27":
            self.spectre.add(client)               # ce client affiche le spectre
        if q:
            maintenant = time.monotonic()
            self.attente = [a for a in self.attente if maintenant - a[0] < self.DELAI]
            self.attente.append((maintenant, client, q))

    def abandonner(self):
        """Pas de réponse à temps : la question suivante part, mais une réponse en retard
        doit encore retrouver son PC (sinon elle part à tous et Hamlib la prend pour la sienne)."""
        maintenant = time.monotonic()
        self.perdues = [a for a in self.perdues if maintenant - a[0] < self.DELAI_PERDUES] + self.attente
        self.attente = []

    def oublier(self, client):
        self.attente = [a for a in self.attente if a[1] is not client]
        self.perdues = [a for a in self.perdues if a[1] is not client]
        self.spectre.discard(client)

    @staticmethod
    def lecture(q):
        """Question qui attend des données (sinon c'est un réglage, qui attend FB ou FA)."""
        cmd = q[0]
        if len(q) == 1:
            return cmd in (0x02, 0x03, 0x04, 0x0F, 0x11, 0x19, 0x1E)
        if cmd == 0x1A and len(q) >= 2 and q[1] == 0x05:
            return len(q) == 4
        if cmd == 0x27:
            return len(q) <= 3
        return len(q) == 2 and cmd in (0x14, 0x15, 0x16, 0x1A, 0x1B, 0x1C, 0x21, 0x25, 0x26)

    def destinataires(self, trame, clients, occupes=()):
        """Clients à qui envoyer une trame reçue de la radio. occupes : PC dont une question
        attend encore son tour dans la file (ils attendent une réponse, eux aussi)."""
        adresses, r = self.corps(trame)
        if len(adresses) < 2 or not r:
            return clients
        maintenant = time.monotonic()
        self.attente = [a for a in self.attente if maintenant - a[0] < self.DELAI and a[1] in clients]
        if r[:2] == b"\x27\x00":
            # données du spectre (flot continu) : seulement aux clients qui l'ont demandé ;
            # Hamlib (WSJT-X…) les prend sinon pour des réponses et décroche
            return [c for c in clients if c in self.spectre]
        if adresses[0] == 0x94:                     # écho d'une question : à son auteur
            for a in self.attente:
                if a[2] == r:
                    return [a[1]]
            return []
        if adresses[0] == 0x00:
            return clients
        if r[:1] in (b"\xfb", b"\xfa"):
            # accord ou refus : le plus ancien réglage en attente (une lecture refusée reçoit aussi FA)
            choix = next((a for a in self.attente if not self.lecture(a[2])), None)
            if choix is None and r[:1] == b"\xfa":
                choix = self.attente[0] if self.attente else None
        else:
            # données : la question entière (« 1A 05 00 65 »), sinon commande + sous-commande
            choix = next((a for a in self.attente if self.lecture(a[2]) and r.startswith(a[2])), None) \
                or next((a for a in self.attente if r.startswith(a[2][:2])), None)
        if TRACE:
            TRACE.write(f"{maintenant:.3f} {r.hex(' ')} -> {choix[1].host if choix else 'tous'}"
                        f" | attente {[(a[1].host[-2:], a[2].hex(' ')) for a in self.attente]}\n")
            TRACE.flush()
        if choix is None:
            return self.retard(r, clients, occupes)
        # la radio répond dans l'ordre : les lectures plus anciennes restées sans réponse sont perdues
        i = self.attente.index(choix)
        self.attente = [a for j, a in enumerate(self.attente) if j > i or (j < i and not self.lecture(a[2]))]
        return [choix[1]]

    def retard(self, r, clients, occupes=()):
        """Réponse sans question en attente : réponse en retard à une question abandonnée,
        rendue à son PC ; sinon à tous, sauf aux PC qui attendent leur propre réponse
        (Hamlib la prendrait pour la sienne et décrocherait)."""
        maintenant = time.monotonic()
        self.perdues = [a for a in self.perdues if maintenant - a[0] < self.DELAI_PERDUES and a[1] in clients]
        if r[:1] in (b"\xfb", b"\xfa"):
            perdue = next((a for a in self.perdues if not self.lecture(a[2])), None)
        else:
            perdue = next((a for a in self.perdues if self.lecture(a[2]) and r.startswith(a[2])), None) \
                or next((a for a in self.perdues if r.startswith(a[2][:2])), None)
        if perdue:
            self.perdues.remove(perdue)
            return [perdue[1]]
        en_attente = {a[1] for a in self.attente} | set(occupes)
        return [c for c in clients if c not in en_attente]

    def trames(self, data):
        """Découpe le flux de la radio en trames complètes."""
        *completes, self.tampon = (self.tampon + data).split(b"\xfd")
        self.tampon = self.tampon[-4096:]
        return [t + b"\xfd" for t in completes if t.strip(b"\xfe")]


MAGIE_SECOND = b"SECOND\n"      # envoyé en premier par un PC qui ne veut jamais piloter (SDR Modulaire)


class Client:
    def __init__(self, conn, host):
        self.conn, self.host, self.buffer = conn, host, b""
        self.refus = set()          # refus déjà notés dans le journal
        self.annonce = None         # True : s'est annoncé « en second » ; None : pas encore lu
        self.debut = b""


def pilote(clients):
    """Le pilote : le plus ancien PC qui ne s'est pas annoncé en second (ou None)."""
    return next((c for c in clients if not c.annonce), None)


def lire_annonce(client, data):
    """Retire l'annonce « en second » du début du flux ; rend les octets CI-V qui suivent."""
    if client.annonce is not None:
        return data
    client.debut += data
    if MAGIE_SECOND.startswith(client.debut):
        if len(client.debut) < len(MAGIE_SECOND):
            return b""              # annonce encore incomplète
    if client.debut.startswith(MAGIE_SECOND):
        client.annonce, data = True, client.debut[len(MAGIE_SECOND):]
    else:
        client.annonce, data = False, client.debut
    client.debut = b""
    return data


def frames(client, data):
    """Trames CI-V complètes (jusqu'à FD) : celles de deux PC ne se mélangent pas sur le port."""
    *complete, client.buffer = (client.buffer + data).split(b"\xfd")
    client.buffer = client.buffer[-4096:]
    return [f + b"\xfd" for f in complete]


def accept_second(server, clients, allowed):
    """Un autre poste se présente pendant une liaison : accepté en second s'il reste de la place."""
    try:
        conn, (host, _) = server.accept()
    except OSError:
        return
    if banned.get(host, 0) > time.time():
        conn.close()
        return
    if not any(ipaddress.ip_address(host) in net for net in allowed) or len(clients) >= CLIENTS_MAX:
        conn.close()
        if host not in busy_logged:
            busy_logged.add(host)   # son appli réessaie toutes les 2 s
            log(f"refusé : {host}" + (f", déjà {CLIENTS_MAX} PC connectés"
                                       if len(clients) >= CLIENTS_MAX else ""))
        return
    keepalive(conn)
    conn.settimeout(2)              # un PC en second trop lent ne doit pas freiner la radio
    clients.append(Client(conn, host))
    log(f"connecté : {host} ({len(clients)} PC)")
    monitor.set_client(describe(clients))


def describe(clients):
    if not clients:
        return None
    p = pilote(clients)
    return " + ".join(c.host + (" (pilote)" if c is p and len(clients) > 1 else "") for c in clients)


def ptt_off(ser):
    try:
        ser.write(PTT_OFF)          # jamais d'émission sans pilote
        ser.flush()
        monitor.traffic("tx", PTT_OFF)
        time.sleep(0.1)
    except (serial.SerialException, OSError):
        pass


def serve(conn, args, host, server, allowed):
    """Sert le pilote (conn) et les PC en second jusqu'au départ du dernier.

    Si le pilote part, la radio repasse en réception et le plus ancien PC en
    second devient pilote."""
    try:
        ser = open_radio(args)
    except serial.SerialException as e:
        log(f"port série indisponible ({e}) : l'appli tourne-t-elle sur ce PC ?")
        return
    clients = [Client(conn, host)]
    aiguilleur = Aiguilleur()
    files = {}                  # client -> trames en attente d'envoi à la radio
    en_vol = [0.0]              # heure d'envoi de la question en cours (0 : aucune)
    tour = [0]

    def envoyer_suivant():
        """Une seule question à la fois vers la radio : la suivante part quand la réponse
        est arrivée (ou après ATTENTE_RADIO). Sans cela, les questions de plusieurs PC se
        croisent sur le CI-V, la radio en perd et les réponses partent au mauvais PC.
        Le pilote passe en premier, les PC en second chacun leur tour."""
        if en_vol[0] and time.monotonic() - en_vol[0] < ATTENTE_RADIO:
            return
        if en_vol[0]:
            aiguilleur.abandonner()         # pas de réponse à temps : la suivante part, la réponse retrouvera son PC
        en_vol[0] = 0.0
        p = pilote(clients)
        ordre = [c for c in clients if c is not p]
        if ordre:
            k = tour[0] % len(ordre)
            ordre = ordre[k:] + ordre[:k]
        for c in ([p] if p else []) + ordre:
            f = files.get(c)
            if f:
                frame = f.popleft()
                if c is not p:
                    tour[0] += 1
                ser.write(frame)
                aiguilleur.question(c, frame)
                monitor.traffic("tx", frame)
                en_vol[0] = time.monotonic()
                return

    def drop(client, reason):
        etait_pilote = client is pilote(clients)
        clients.remove(client)
        aiguilleur.oublier(client)
        files.pop(client, None)
        try:
            client.conn.close()
        except OSError:
            pass
        log(f"déconnecté : {client.host}" + (f" ({reason})" if reason else ""))
        if etait_pilote:
            ptt_off(ser)
            nouveau = pilote(clients)
            if nouveau:
                nouveau.conn.settimeout(None)
                log(f"{nouveau.host} devient pilote (émission permise)")
        monitor.set_client(describe(clients))

    try:
        while clients:
            socks = [c.conn for c in clients]
            delai = 0.02 if any(files.values()) else 1.0
            ready, _, _ = select.select([*socks, ser, server, monitor.sock, *monitor.watchers], [], [], delai)
            if monitor.sock in ready:
                monitor.accept()
            if server in ready:
                accept_second(server, clients, allowed)
            for watcher, command in monitor.commands(ready):
                cmd = command.get("cmd")
                if cmd == "deconnecter":
                    p = pilote(clients) or clients[0]
                    cible = p.host
                    ban(cible)
                    sound = cut_audio(cible)
                    for c in [c for c in clients if c.host == cible]:
                        drop(c, "déconnexion demandée")
                    log(f"déconnexion demandée : {cible} refusé pendant {KICK_S // 60} min, "
                        f"{sound} liaison(s) son coupée(s)")
                    monitor.reply(watcher, command, True, f"{cible} déconnecté (CAT"
                                  + (f" et {sound} liaison(s) son)" if sound else ")"))
                elif cmd in ("marche", "arret"):
                    # les PC connectés reçoivent aussi la réponse de la radio : sans gravité
                    ser.write(POWER_ON if cmd == "marche" else POWER_OFF)
                    monitor.traffic("tx", POWER_ON[-7:] if cmd == "marche" else POWER_OFF)
                    log(f"{'mise en marche' if cmd == 'marche' else 'arrêt'} envoyé(e), {describe(clients)} connecté(s)")
                    monitor.reply(watcher, command, True,
                                  ("mise en marche" if cmd == "marche" else "arrêt") + f" envoyé ({describe(clients)})")
                else:
                    monitor.reply(watcher, command, False, f"commande inconnue : {cmd}")
            for client in [c for c in clients if c.conn in ready]:
                try:
                    data = client.conn.recv(4096)
                except OSError as e:
                    drop(client, str(e))
                    continue
                if not data:
                    drop(client, "")
                    continue
                connu = client.annonce is not None
                data = lire_annonce(client, data)
                if client.annonce is None:
                    continue
                if not connu:
                    log(f"{client.host} : " + ("en second (fréquence, mode, lecture ; pas d'émission)"
                                               if client.annonce else
                                               "pilote" if client is pilote(clients) else
                                               "en second, pilote à son départ"))
                    monitor.set_client(describe(clients))
                p = pilote(clients)
                second = client is not p
                if second and client.conn.gettimeout() is None:
                    client.conn.settimeout(2)       # pilote arrivé en second, ou PC annoncé en second
                elif not second and client.conn.gettimeout() is not None:
                    client.conn.settimeout(None)
                for frame in frames(client, data):
                    raison = interdit_second(frame) if second else ""
                    if raison:
                        if raison not in client.refus:
                            client.refus.add(raison)
                            log(f"{client.host} (en second) : {raison} refusé, réservé au pilote "
                                + (p.host if p else "(aucun)"))
                        # répondre tout de suite, sinon Hamlib attend, décroche et croit la radio éteinte :
                        # « PTT arrêt » (envoyé par Hamlib à l'ouverture) n'a rien à faire → accord FB,
                        # le reste → refus FA. La radio n'en voit rien.
                        corps = frame.lstrip(b"\xfe").rstrip(b"\xfd")
                        accord = corps[2:] == b"\x1c\x00\x00"
                        try:
                            client.conn.sendall(bytes([0xFE, 0xFE, corps[1] if len(corps) > 1 else 0xE0,
                                                       0x94, 0xFB if accord else 0xFA, 0xFD]))
                        except OSError:
                            pass
                        continue
                    files.setdefault(client, collections.deque()).append(frame)
            if ser in ready:
                data = ser.read(4096)
                if data:
                    monitor.traffic("rx", data)
                    envois = {}
                    for trame in aiguilleur.trames(data):
                        dest = aiguilleur.destinataires(trame, clients, [c for c, f in files.items() if f])
                        if en_vol[0] and not aiguilleur.attente:
                            en_vol[0] = 0.0             # réponse reçue : la question suivante peut partir
                        for client in dest:
                            envois.setdefault(client, []).append(trame)
                    for client, lot in envois.items():
                        if client not in clients:
                            continue
                        try:
                            client.conn.sendall(b"".join(lot))
                        except OSError as e:
                            drop(client, f"connexion perdue : {e}")
            envoyer_suivant()
    except (serial.SerialException, OSError) as e:
        log(f"liaison radio perdue : {e}")
    finally:
        ptt_off(ser)
        ser.close()
        for c in clients:
            try:
                c.conn.close()
            except OSError:
                pass


def main():
    global monitor
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--serial", help="port CI-V de la radio (par défaut : "
                        "l'IC-7300 trouvée dans /dev/serial/by-id)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--listen", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=7300)
    parser.add_argument("--allow", default=LOCAL_NETWORKS,
                        help="réseaux autorisés, séparés par des virgules "
                             "(par défaut : les réseaux locaux privés)")
    args = parser.parse_args()
    allowed = [ipaddress.ip_network(n.strip()) for n in args.allow.split(",")]

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((args.listen, args.port))
    server.listen(8)
    monitor = Monitor(MONITOR_PATH)
    load_bans()
    log(f"en écoute sur {args.listen}:{args.port}, réseaux autorisés : {args.allow}")
    while True:
        ready, _, _ = select.select([server, monitor.sock, *monitor.watchers], [], [], PROBE_S)
        if not ready:
            on, hz = probe(args)
            monitor.emit(ev="alimentation", marche=on, frequence=hz)
            continue
        if monitor.sock in ready:
            monitor.accept()
        for watcher, command in monitor.commands(ready):
            command_idle(watcher, command, args)
        if server not in ready:
            continue
        conn, (host, _) = server.accept()
        if banned.get(host, 0) > time.time():
            conn.close()            # silencieux : son appli réessaie toutes les 2 s
            continue
        if not any(ipaddress.ip_address(host) in net for net in allowed):
            log(f"refusé : {host}")
            conn.close()
            continue
        log(f"connecté : {host}")
        monitor.set_client(host)
        keepalive(conn)
        busy_logged.clear()
        serve(conn, args, host, server, allowed)
        monitor.set_client(None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
