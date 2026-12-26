"""La boîte à idées de l'accueil en ligne : un commentaire par appareil, lu seulement par le propriétaire (page /stats).

Base SQLite à part (`avis.sqlite`, à côté de la base QUIZ_STATS, sur le volume) : les statistiques, elles, restent sans aucun
texte écrit par les joueurs. Sans QUIZ_STATS (ou avec --sans-stats) : pas de boîte, l'accueil ne la montre pas.

Contre le spam : un seul message par appareil (identifiant tiré au hasard par le navigateur, gardé dans la base), PAR_IP par
connexion et par 24 h (tout un salon partage la même ; en mémoire seulement, l'adresse n'est JAMAIS écrite), PAR_JOUR pour tout
le site, TOTAL en tout ; liens et doublons refusés ; un champ invisible que seuls les robots remplissent.
"""
import os
import re
import threading
import time
from contextlib import closing

try:
    import sqlite3
except ImportError:
    sqlite3 = None

GENRES = {"avis": "Commentaire", "idee": "Idée d'ajout"}
MINI, MAXI = 5, 500                    # caractères
JOUR = 24 * 3600
PAR_IP, PAR_JOUR, TOTAL = 3, 100, 5000
LIEN = re.compile(r"https?:|www\.|\w\.(com|net|org|fr|ru|cn|xyz|info|io|shop|site|top|online|link|biz)\b", re.I)
_verrou = threading.Lock()
_ips = {}                              # adresse -> heures des derniers messages acceptés
_chemin = [None]


def configurer(base_stats):
    """base_stats : le chemin de la base des statistiques, ou None (boîte fermée)."""
    _chemin[0] = os.path.join(os.path.dirname(os.path.abspath(base_stats)), "avis.sqlite") if base_stats and sqlite3 else None
    return _chemin[0]


def ouverte():
    return bool(_chemin[0])


def _ouvrir():
    conn = sqlite3.connect(_chemin[0], timeout=5)
    conn.execute("CREATE TABLE IF NOT EXISTS avis (id INTEGER PRIMARY KEY, le REAL NOT NULL, genre TEXT NOT NULL, "
                 "texte TEXT NOT NULL UNIQUE, appareil TEXT NOT NULL UNIQUE)")
    return conn


def _propre(texte):
    lignes = [" ".join("".join(c if c.isprintable() else " " for c in l).split()) for l in str(texte).splitlines()]
    return "\n".join(l for l in lignes if l)


def ajouter(d, ip):
    """Rend (code HTTP, réponse). « deja » : cet appareil a déjà écrit, la page remercie et ferme le formulaire."""
    if not ouverte():
        return 404, {"erreur": "Inconnu."}
    if d.get("site"):                                  # le champ invisible : on fait croire au robot que c'est passé
        return 200, {"ok": True}
    appareil, genre = d.get("appareil"), d.get("genre")
    if not isinstance(appareil, str) or not re.match(r"[0-9a-f]{32}\Z", appareil) or genre not in GENRES or not isinstance(d.get("texte"), str):
        return 400, {"erreur": "Message illisible."}
    texte = _propre(d["texte"])
    if len(texte) < MINI:
        return 400, {"erreur": "Écrivez au moins quelques mots."}
    if len(texte) > MAXI:
        return 400, {"erreur": "Message trop long (%d caractères au plus)." % MAXI}
    if LIEN.search(texte):
        return 400, {"erreur": "Les liens ne sont pas acceptés."}
    t = time.time()
    try:
        with _verrou, closing(_ouvrir()) as conn:
            if conn.execute("SELECT 1 FROM avis WHERE appareil = ?", (appareil,)).fetchone():
                return 409, {"erreur": "Vous avez déjà laissé un message. Merci !", "deja": True}
            for i in [i for i, h in _ips.items() if all(t - x >= JOUR for x in h)]:
                del _ips[i]
            recents = [x for x in _ips.get(ip, []) if t - x < JOUR]
            if len(recents) >= PAR_IP:
                return 429, {"erreur": "Déjà plusieurs messages depuis cette connexion. Réessayez demain."}
            total, jour = conn.execute("SELECT COUNT(*), COALESCE(SUM(le > ?), 0) FROM avis", (t - JOUR,)).fetchone()
            if jour >= PAR_JOUR or total >= TOTAL:
                return 429, {"erreur": "La boîte à idées est pleine. Réessayez demain."}
            try:
                with conn:
                    conn.execute("INSERT INTO avis (le, genre, texte, appareil) VALUES (?, ?, ?, ?)", (t, genre, texte, appareil))
            except sqlite3.IntegrityError:
                return 409, {"erreur": "Ce message a déjà été envoyé."}
            _ips[ip] = recents + [t]
    except (sqlite3.Error, OSError) as e:
        print("[avis] %r" % e, flush=True)
        return 503, {"erreur": "Impossible d'enregistrer le message. Réessayez plus tard."}
    return 200, {"ok": True}


def liste():
    """[(date, genre, texte)], du plus récent au plus ancien, pour la page /stats."""
    if not ouverte():
        return []
    with _verrou, closing(_ouvrir()) as conn:
        return [(time.strftime("%d/%m/%Y", time.localtime(le)), GENRES.get(g, g), x)
                for le, g, x in conn.execute("SELECT le, genre, texte FROM avis ORDER BY id DESC")]
