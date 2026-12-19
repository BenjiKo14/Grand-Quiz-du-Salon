"""Le Grand Quiz du Salon — serveur du jeu.

Lancement :  python server.py
Aucune installation : uniquement la bibliothèque standard de Python 3.

- L'écran télé s'ouvre sur http://localhost:8000/
- Les téléphones (même wifi) scannent le QR code affiché, ou ouvrent l'adresse indiquée.

Une partie = 4 manches : le QCM Éclair, deux manches choisies au vote par les joueurs,
puis la finale « La Pesée » à points doublés.
"""
import hashlib
import json
import os
import random
import re
import secrets
import socket
import sys
import threading
import time
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# ───────────── Réglages (modifiables) ─────────────
PORT = int(os.environ.get("QUIZ_PORT", "8000"))
MAX_JOUEURS = 6          # un avatar par joueur

# Les types de manche. n = nombre de questions, t = secondes pour répondre.
MANCHES = {
    "qcm": dict(nom="Le QCM Éclair", n=6, t=20, t_reveal=7,
                regle="Quatre réponses, une seule bonne. Plus vous êtes rapide, plus ça rapporte."),
    "vf": dict(nom="Vrai ou Faux Express", n=6, t=10, t_reveal=6,
               regle="Vrai ou faux ? Dix secondes, pas une de plus."),
    "intrus": dict(nom="L'Intrus", n=4, t=20, t_reveal=7,
                   regle="Trois vont ensemble, un s'est incrusté. Trouvez-le, et vite."),
    "menteur": dict(nom="Le Menteur", n=3, t=25, t_ecrire=45, t_reveal=11,
                    regle="Inventez une fausse réponse crédible. Des points si vous trouvez la vraie, "
                          "et pour chaque joueur piégé par votre mensonge."),
    "qui": dict(nom="Qui dans le salon ?", n=4, t=15, t_reveal=8,
                regle="Votez pour un joueur. Ceux qui votent comme la majorité marquent des points."),
    "carte": dict(nom="Le QCM à la carte", n=6, t=20, t_reveal=7, banque="qcm",
                  regle="Le dernier du classement choisit le thème. Ensuite, c'est du QCM : rapide et juste."),
    "pesee": dict(nom="La Pesée", n=4, t=30, t_reveal=14,
                  regle="Estimez un nombre. Le plus proche gagne gros, le plus loin perd des points."),
}
# Déroulé d'une partie : "vote" = les joueurs choisissent parmi 3 manches tirées au sort.
# Le nombre de manches et de questions se règle sur l'écran d'accueil (voir CONFIG_DEFAUT plus bas).
VOTABLES = ["vf", "intrus", "menteur", "qui", "carte"]
MULT_FINALE = 2          # la dernière manche compte double

T_VOTE = 15
T_THEME = 15             # le dernier choisit le thème du QCM à la carte
MIN_PAR_THEME = 8        # un thème n'est proposé que s'il a au moins autant de questions
T_TIRAGE = 6             # égalité au vote : tirage au sort animé entre les manches à égalité
T_INTRO = 7              # carton de présentation d'une manche
T_SCORES = 8             # classement entre deux manches
T_VERITE = 3             # Pesée : la jauge part vers la bonne réponse
T_VERDICT = 7            # Pesée : annonce du plus proche / du plus loin
_ACC = float(os.environ.get("QUIZ_ACCELERE", "1"))   # > 1 pour accélérer (tests)

BASE = Path(__file__).resolve().parent
WEB = BASE / "web"
DOSSIER_QUESTIONS = BASE / "questions"
FICHIER_DEJA = BASE / "deja_posees.json"
# Un avatar = une couleur (même ordre que dans web/avatars.js).
COULEURS = ["#ff3d8b", "#18c8b0", "#ffd23f", "#5b8cff", "#ff7a3d", "#a56bff"]
# Réglages de la partie, modifiables sur l'écran d'accueil et gardés dans config.json.
# manches : de 3 à 6 (QCM d'ouverture, manches votées, finale). rythme : multiplie le nombre de questions.
CONFIG_DEFAUT = {"manches": 6, "rythme": 1.0}        # « Normale » : 6 questions en manche 1, une vingtaine de minutes
FICHIER_CONFIG = BASE / "config.json"
N_MAX = int(os.environ.get("QUIZ_N_MAX", "0"))       # > 0 : limite le nombre de questions par manche (démo)


def duree_ouverture(n):
    """Durée du générique, calée sur les voix : entrée du présentateur (30,6 s), 6 s par candidat,
    puis le programme et le lancement (voir majOuverture dans web/ecran.html)."""
    return 30.6 + 6.0 * n + 9.9


# ───────────── Banques de questions ─────────────
def _texte(x, maxi=200):
    return isinstance(x, str) and 0 < len(x.strip()) <= maxi


def _valide(type_, q):
    if type_ == "qui":
        return _texte(q) or (isinstance(q, dict) and _texte(q.get("q")))
    if not isinstance(q, dict) or not _texte(q.get("q"), 300):
        return False
    if type_ in ("qcm", "intrus"):
        f = q.get("fausses")
        # Un QCM a de 2 à 5 propositions (1 à 4 fausses) ; L'Intrus en a toujours 4.
        n_ok = isinstance(f, list) and (len(f) == 3 if type_ == "intrus" else 1 <= len(f) <= 4)
        # Image facultative : un fichier de web/images/ (rien ne vient d'internet pendant la partie).
        img = q.get("image")
        if img is not None and not (_texte(img, 80) and (WEB / "images" / img).is_file() and "/" not in img and "\\" not in img):
            return False
        return (_texte(q.get("bonne")) and n_ok and all(_texte(x) for x in f)
                and len({normaliser(x) for x in f + [q["bonne"]]}) == len(f) + 1)
    if type_ == "vf":
        return isinstance(q.get("vrai"), bool)
    if type_ == "pesee":
        return isinstance(q.get("answer"), (int, float)) and not isinstance(q.get("answer"), bool)
    if type_ == "menteur":
        l = q.get("leurres")
        return _texte(q.get("vrai")) and isinstance(l, list) and len(l) >= 2 and all(_texte(x) for x in l)
    return False


def charger_banques():
    banques = {}
    for type_ in MANCHES:
        if "banque" in MANCHES[type_]:                 # manche qui réutilise une autre banque
            continue
        # Tous les fichiers « type.json » et « type_quelquechose.json » sont réunis (ex. qcm.json + qcm_bible.json).
        ok, vus = [], set()
        for chemin in sorted(DOSSIER_QUESTIONS.glob(type_ + "*.json")):
            if chemin.stem != type_ and not chemin.stem.startswith(type_ + "_"):
                continue
            try:
                with open(chemin, encoding="utf-8") as f:
                    brut = json.load(f)
                if not isinstance(brut, list):
                    raise ValueError("ce n'est pas une liste")
            except (OSError, ValueError) as e:
                print("  ! %s illisible (%s) : fichier ignoré." % (chemin.name, e))
                continue
            bons = [({"q": q} if isinstance(q, str) else q) for q in brut if _valide(type_, q)]
            if len(bons) < len(brut):
                print("  ! %s : %d question(s) mal formée(s) ignorée(s)." % (chemin.name, len(brut) - len(bons)))
            for q in bons:
                if q["q"] not in vus:
                    vus.add(q["q"])
                    ok.append(q)
        if len(ok) >= MANCHES[type_]["n"]:
            banques[type_] = ok
            print("  %-22s %4d questions" % (MANCHES[type_]["nom"], len(ok)))
        else:
            print("  ! Manche « %s » désactivée : pas assez de questions." % MANCHES[type_]["nom"])
    for type_, m in MANCHES.items():
        if m.get("banque") in banques:
            banques[type_] = banques[m["banque"]]
    if not banques:
        raise SystemExit("Aucune banque de questions utilisable dans le dossier « questions ».")
    return banques


def empreinte(q):
    return hashlib.md5(q["q"].encode("utf-8")).hexdigest()[:10]


def normaliser(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    return "".join(c for c in s if c.isalnum())


def ip_locale():
    """Adresse de cet ordinateur sur le réseau local (pour les téléphones)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))      # aucun paquet n'est réellement envoyé
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ───────────── Le jeu ─────────────
class Jeu:
    def __init__(self, banques, memoire=True):
        self.verrou = threading.Lock()
        self.banques = banques
        self.memoire = memoire
        self.deja = {}                 # type -> empreintes des questions déjà posées (gardé d'une partie à l'autre)
        if memoire:
            try:
                self.deja = json.loads(FICHIER_DEJA.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.deja = {}
        self.config = dict(CONFIG_DEFAUT)
        if memoire:
            try:
                self.regler(json.loads(FICHIER_CONFIG.read_text(encoding="utf-8")), sauver=False)
            except (OSError, ValueError, AttributeError):
                pass
        self.plan = self._plan()
        self.joueurs = {}              # id -> dict
        self.jetons = {}               # jeton secret -> id
        self.prochain_id = 1
        self._remise_a_zero()

    def _remise_a_zero(self):
        self.n_ouverture = 0
        self.phase = "lobby"           # lobby | ouverture | vote | intro | theme | ecrire | question | reveal | scores | final
        self.themes_vus = set()        # thèmes déjà sortis dans la manche en cours
        self.theme = None              # thème choisi pour le QCM à la carte
        self.themes = None
        self.debut = self.fin = 0.0
        self.i_manche = -1
        self.type = None
        self.jouees = []
        self.i_q = 0
        self.q = None                  # question en cours (vue interne)
        self.saisie = None             # ce que les téléphones doivent saisir
        self.resultat = None
        self.vote = None
        self.points_debut_manche = {}
        for j in self.joueurs.values():
            j.update(points=0, reponse=None, t_reponse=None, mensonge=None, gain=0)

    # ── réglages de la partie ──
    def _plan(self):
        return ["qcm"] + ["vote"] * (self.config["manches"] - 2) + ["pesee"]

    def regler(self, d, sauver=True):
        if self.phase_courante() != "lobby":
            return "On ne change pas les règles en pleine émission !"
        try:
            m = int(d.get("manches", self.config["manches"]))
            r = float(d.get("rythme", self.config["rythme"]))
        except (TypeError, ValueError):
            return "Réglage illisible."
        self.config = {"manches": max(3, min(6, m)), "rythme": max(0.5, min(3.0, round(r * 2) / 2))}
        self.plan = self._plan()
        if sauver and self.memoire:
            try:
                FICHIER_CONFIG.write_text(json.dumps(self.config), encoding="utf-8")
            except OSError:
                pass
        return None

    def phase_courante(self):
        return getattr(self, "phase", "lobby")

    def _n(self, type_):
        n = max(2, int(round(MANCHES[type_]["n"] * self.config["rythme"])))
        n = min(n, len(self.banques.get(type_, [])) or n)
        return min(n, N_MAX) if N_MAX > 0 else n

    def _secondes_manche(self, type_):
        """Durée d'une manche si chaque chrono va au bout : présentation, questions, révélations, classement."""
        m = MANCHES[type_]
        # + 0,6 s par question et 1 s par manche : le délai des écrans, qui sondent le serveur toutes les 400 ms.
        s = T_INTRO + T_SCORES + 1 + self._n(type_) * (m["t"] + m.get("t_ecrire", 0) + m["t_reveal"] + 0.6)
        return s + (T_THEME if type_ == "carte" else 0)

    def minutes_estimees(self):
        """(mini, maxi) en minutes, chronos complets : selon que le salon vote pour les manches courtes ou longues."""
        votables = sorted(self._secondes_manche(t) for t in VOTABLES if t in self.banques) or [self._secondes_manche("qcm")]
        nv = self.config["manches"] - 2
        fixe = duree_ouverture(max(2, len(self.joueurs))) + self._secondes_manche("qcm") + self._secondes_manche("pesee")
        fixe += nv * (T_VOTE + 3)                       # le vote, puis son résultat avant la présentation
        court = sum(votables[i % len(votables)] for i in range(nv))
        long_ = sum(votables[-1 - i % len(votables)] for i in range(nv)) + nv * T_TIRAGE   # au pire, égalité à chaque vote
        return int(round((fixe + court) / 60.0)), int(round((fixe + long_) / 60.0))

    # ── joueurs ──
    def _avatar_libre(self, voulu, jid=None):
        pris = {j["avatar"] for j in self.joueurs.values() if j["id"] != jid}
        try:
            voulu = int(voulu)
        except (TypeError, ValueError):
            voulu = None
        if voulu in range(len(COULEURS)) and voulu not in pris:
            return voulu, True
        return next((a for a in range(len(COULEURS)) if a not in pris), 0), voulu is None

    def rejoindre(self, nom, jeton, avatar=None):
        if jeton in self.jetons:                       # retour d'un joueur connu
            j = self.joueurs[self.jetons[jeton]]
            if str(nom).strip():
                j["nom"] = self._nom_unique(nom, j["id"])
            if avatar is not None and avatar != j["avatar"]:
                if self.phase != "lobby":
                    return None, "On ne change pas de tête en pleine émission !"
                a, ok = self._avatar_libre(avatar, j["id"])
                if not ok:
                    return None, "Cet avatar est déjà pris."
                j["avatar"], j["couleur"] = a, COULEURS[a]
            return jeton, None
        if not str(nom).strip():
            return None, "Donnez un prénom."
        if len(self.joueurs) >= MAX_JOUEURS:
            return None, "La partie est complète (%d joueurs)." % MAX_JOUEURS
        jid = self.prochain_id
        self.prochain_id += 1
        a, _ = self._avatar_libre(avatar)
        self.joueurs[jid] = {"id": jid, "nom": self._nom_unique(nom, jid), "couleur": COULEURS[a], "avatar": a, "points": 0,
                             "reponse": None, "t_reponse": None, "mensonge": None, "gain": 0}
        jeton = secrets.token_urlsafe(12)
        self.jetons[jeton] = jid
        return jeton, None

    def _nom_unique(self, nom, jid):
        nom = " ".join(str(nom).split())[:14] or "Joueur"
        autres = {j["nom"].lower() for j in self.joueurs.values() if j["id"] != jid}
        base, n = nom, 2
        while nom.lower() in autres:
            nom = "%s %d" % (base[:12], n)
            n += 1
        return nom

    def retirer(self, jid):
        if self.phase != "lobby" or jid not in self.joueurs:
            return
        del self.joueurs[jid]
        self.jetons = {t: i for t, i in self.jetons.items() if i != jid}

    def classement(self):
        return [j["id"] for j in sorted(self.joueurs.values(), key=lambda j: (-j["points"], j["id"]))]

    # ── déroulé ──
    def _phase(self, nom, duree):
        self.phase = nom
        self.debut = time.time()
        self.fin = self.debut + duree / _ACC

    def lancer(self):
        if self.phase not in ("lobby", "final"):
            return "La partie est déjà en cours."
        if len(self.joueurs) < 2:
            return "Il faut au moins 2 joueurs."
        self._remise_a_zero()
        self.n_ouverture = len(self.joueurs)
        self._phase("ouverture", duree_ouverture(self.n_ouverture))
        return None

    def passer(self):
        """Bouton « Passer » de l'écran télé : abrège le générique ou la présentation d'une manche."""
        if self.phase in ("ouverture", "intro"):
            self.fin = time.time()

    def finir_manche(self):
        """Menu de l'écran télé : arrête la manche en cours (la question affichée ne compte pas) et montre le classement."""
        if self.phase in ("theme", "ecrire", "question", "reveal"):
            self._phase("scores", T_SCORES)

    def retour_lobby(self):
        self._remise_a_zero()

    def _manche_suivante(self):
        self.i_manche += 1
        if self.i_manche >= len(self.plan):
            return self._phase("final", 0)
        case = self.plan[self.i_manche]
        if case != "vote":
            if case not in self.banques:               # banque absente : on passe à la suite
                return self._manche_suivante()
            return self._intro(case)
        dispo = [t for t in VOTABLES if t in self.banques and t not in self.jouees]
        if not dispo:
            return self._manche_suivante()
        if len(dispo) == 1:
            return self._intro(dispo[0])
        candidats = random.sample(dispo, min(3, len(dispo)))
        self.vote = {"candidats": candidats, "voix": {}, "choisi": None, "comptes": None}
        self.saisie = {"type": "choix", "options": [{"id": t, "texte": MANCHES[t]["nom"]} for t in candidats]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("vote", T_VOTE)

    def _fin_vote(self):
        v = self.vote
        dernier = self.classement()[-1] if self.joueurs else None
        comptes = {t: 0 for t in v["candidats"]}
        for jid, t in v["voix"].items():
            comptes[t] += 2 if jid == dernier else 1   # la voix du dernier compte double
        maxi = max(comptes.values())
        v["comptes"] = comptes
        ex_aequo = [t for t, n in comptes.items() if n == maxi]
        v["egalite"] = ex_aequo if len(ex_aequo) > 1 else None   # l'écran télé anime alors un tirage au sort
        v["choisi"] = random.choice(ex_aequo)
        v["dernier"] = dernier
        self._intro(v["choisi"])

    def _intro(self, type_):
        self.type = type_
        self.jouees.append(type_)
        self.i_q = 0
        self.q = self.saisie = self.resultat = None
        self.theme = self.themes = None
        self.themes_vus = set()
        self.points_debut_manche = {j["id"]: j["points"] for j in self.joueurs.values()}
        # Après un vote, l'écran montre d'abord le résultat (et le tirage au sort s'il y a égalité).
        vote = self.vote if self.vote and self.vote.get("choisi") == type_ else None
        tirage = T_TIRAGE if vote and vote.get("egalite") else 0
        self._phase("intro", T_INTRO + (3 + tirage if vote else 0))
        if vote:
            vote["t_intro"] = self.debut + (3.3 + tirage) / _ACC   # heure à laquelle la manche est présentée

    def n_questions(self):
        return self._n(self.type)

    def mult(self):
        return MULT_FINALE if self.i_manche == len(self.plan) - 1 else 1

    def _par_theme(self):
        groupes = {}
        for q in self.banques.get("qcm", []):
            t = " ".join(str(q.get("theme", "")).split())
            t = t[:1].upper() + t[1:]
            if t:
                groupes.setdefault(t, []).append(q)
        return {t: qs for t, qs in groupes.items() if len(qs) >= MIN_PAR_THEME}

    def _choix_theme(self):
        """QCM à la carte : le dernier du classement choisit parmi 6 thèmes tirés au sort."""
        groupes = self._par_theme()
        if len(groupes) < 2:
            return self._question()
        self.themes = random.sample(sorted(groupes), min(6, len(groupes)))
        self.decideur = self.classement()[-1]
        self.saisie = {"type": "choix", "pour": self.decideur,
                       "options": [{"id": k, "texte": t} for k, t in enumerate(self.themes)]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("theme", T_THEME)

    def _tirer(self, type_):
        cle = MANCHES[type_].get("banque", type_)      # les manches qui partagent une banque partagent la mémoire
        banque = self.banques[type_]
        if self.theme:
            banque = self._par_theme().get(self.theme, banque)
        vues = set(self.deja.get(cle, []))
        restantes = [q for q in banque if empreinte(q) not in vues]
        if not restantes:                              # tout a été posé : on repart de zéro
            if not self.theme:
                self.deja[cle] = []
            restantes = banque
        if not self.theme:                             # pas deux fois le même thème dans une manche
            varies = [q for q in restantes if q.get("theme") not in self.themes_vus]
            restantes = varies or restantes
        q = random.choice(restantes)
        if isinstance(q, dict) and q.get("theme"):
            self.themes_vus.add(q["theme"])
        self.deja.setdefault(cle, []).append(empreinte(q))
        if self.memoire:
            try:
                FICHIER_DEJA.write_text(json.dumps(self.deja), encoding="utf-8")
            except OSError:
                pass
        return q

    def _question(self):
        brut = self._tirer(self.type)
        self.resultat = None
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None, mensonge=None, gain=0)
        q = {"texte": brut["q"], "unite": "", "brut": brut, "image": brut.get("image") if isinstance(brut, dict) else None}
        m = MANCHES[self.type]
        if self.type in ("qcm", "intrus", "carte"):
            textes = [brut["bonne"]] + list(brut["fausses"])
            ordre = list(range(len(textes)))
            random.shuffle(ordre)
            self.saisie = {"type": "choix", "options": [{"id": k, "texte": textes[i]} for k, i in enumerate(ordre)]}
            q["bonne"] = ordre.index(0)
        elif self.type == "vf":
            self.saisie = {"type": "choix", "options": [{"id": 1, "texte": "Vrai"}, {"id": 0, "texte": "Faux"}]}
            q["bonne"] = 1 if brut["vrai"] else 0
            q["info"] = brut.get("info", "")
        elif self.type == "pesee":
            q["unite"] = brut.get("unit", "") or ""
            self.saisie = {"type": "nombre", "unite": q["unite"]}
        elif self.type == "qui":
            self.saisie = {"type": "choix", "joueurs": True,
                           "options": [{"id": j["id"], "texte": j["nom"], "couleur": j["couleur"]}
                                       for j in self.joueurs.values()]}
        elif self.type == "menteur":
            self.saisie = {"type": "texte"}
            self.q = q
            return self._phase("ecrire", m["t_ecrire"])
        self.q = q
        self._phase("question", m["t"])

    def _menteur_options(self):
        """Mélange la vraie réponse et les mensonges des joueurs (complétés par des leurres)."""
        brut = self.q["brut"]
        opts = [{"texte": brut["vrai"], "auteurs": [], "vrai": True}]
        for j in self.joueurs.values():
            if not j["mensonge"]:
                continue
            meme = next((o for o in opts if not o["vrai"] and normaliser(o["texte"]) == normaliser(j["mensonge"])), None)
            if meme:
                meme["auteurs"].append(j["id"])
            else:
                opts.append({"texte": j["mensonge"], "auteurs": [j["id"]], "vrai": False})
        for leurre in brut["leurres"]:
            if len(opts) >= 4:
                break
            if all(normaliser(o["texte"]) != normaliser(leurre) for o in opts):
                opts.append({"texte": leurre, "auteurs": [], "vrai": False})
        random.shuffle(opts)
        for k, o in enumerate(opts):
            o["id"] = k
        self.q["options"] = opts
        self.q["bonne"] = next(o["id"] for o in opts if o["vrai"])
        self.saisie = {"type": "choix", "options": [{"id": o["id"], "texte": o["texte"]} for o in opts]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("question", MANCHES["menteur"]["t"])

    def repondre(self, jeton, valeur):
        j = self.joueurs.get(self.jetons.get(jeton))
        if not j:
            return "Joueur inconnu : rechargez la page."
        if self.phase == "vote":
            if valeur not in self.vote["candidats"]:
                return "Choix inconnu."
            self.vote["voix"][j["id"]] = valeur
            j["reponse"] = valeur
            return None
        if self.phase == "theme":
            if j["id"] != self.decideur:
                return "Ce n'est pas à vous de choisir."
            try:
                self.theme = self.themes[int(valeur)]
            except (TypeError, ValueError, IndexError):
                return "Choix inconnu."
            j["reponse"] = self.theme
            self.fin = min(self.fin, time.time() + 2.5 / _ACC)   # le temps d'annoncer le thème
            return None
        if self.phase == "ecrire":
            texte = " ".join(str(valeur).split())[:40]
            if not texte:
                return "Écrivez quelque chose !"
            if normaliser(texte) == normaliser(self.q["brut"]["vrai"]):
                return "Trop proche de la vérité… inventez autre chose !"
            j["mensonge"] = texte[0].upper() + texte[1:]
            j["reponse"] = j["mensonge"]
            return None
        if self.phase != "question":
            return "Trop tard !"
        if self.saisie["type"] == "nombre":
            try:
                v = float(str(valeur).replace(" ", "").replace("\u202f", "").replace(",", "."))
            except ValueError:
                return "Entrez un nombre."
            if v != v or abs(v) > 1e15:
                return "Entrez un nombre raisonnable."
            j["reponse"] = int(v) if v == int(v) else v
        else:
            if j["reponse"] is not None:
                return "Réponse déjà validée."
            try:
                v = int(valeur)
            except (TypeError, ValueError):
                return "Choix inconnu."
            if v not in [o["id"] for o in self.saisie["options"]]:
                return "Choix inconnu."
            if self.type == "menteur" and j["id"] in self.q["options"][v]["auteurs"]:
                return "C'est votre propre mensonge !"
            j["reponse"] = v
        j["t_reponse"] = time.time()
        return None

    def avancer(self):
        """Fait progresser la partie selon l'heure ; appelé à chaque requête."""
        t = time.time()
        if self.phase == "theme":
            if t >= self.fin:
                if not self.theme:                     # pas de choix à temps : tirage au sort
                    self.theme = random.choice(self.themes)
                self._question()
            return
        if self.phase in ("vote", "ecrire", "question"):
            if self.joueurs and all(j["reponse"] is not None for j in self.joueurs.values()):
                self.fin = min(self.fin, t + 1.5 / _ACC)      # tout le monde a répondu : on abrège
            if t < self.fin:
                return
            if self.phase == "vote":
                self._fin_vote()
            elif self.phase == "ecrire":
                self._menteur_options()
            else:
                self._reveler()
        elif self.phase == "ouverture" and t >= self.fin:
            self._manche_suivante()
        elif self.phase == "intro" and t >= self.fin:
            if self.type == "carte":
                self._choix_theme()
            else:
                self._question()
        elif self.phase == "reveal" and t >= self.fin:
            self.i_q += 1
            if self.i_q < self.n_questions():
                self._question()
            else:
                self._phase("scores", T_SCORES)
        elif self.phase == "scores" and t >= self.fin:
            self._manche_suivante()

    # ── calcul des points ──
    def _reveler(self):
        m, mult, js = MANCHES[self.type], self.mult(), list(self.joueurs.values())
        gains = {j["id"]: 0 for j in js}
        duree = max(0.001, self.fin - self.debut) if all(j["reponse"] is None for j in js) else m["t"] / _ACC
        res = {}

        def rapidite(j):                               # 1 = réponse immédiate, 0 = à la dernière seconde
            return max(0.0, min(1.0, 1 - (j["t_reponse"] - self.debut) / duree))

        if self.type in ("qcm", "intrus", "carte", "vf"):
            bonus = 50 if self.type == "vf" else 100
            for j in js:
                if j["reponse"] == self.q["bonne"]:
                    gains[j["id"]] = int(round((100 + bonus * rapidite(j)) / 10.0)) * 10
            res = {"bonne": self.q["bonne"], "choix": {j["id"]: j["reponse"] for j in js}, "info": self.q.get("info", "")}

        elif self.type == "pesee":
            verite = self.q["brut"]["answer"]
            lignes = [{"id": j["id"], "reponse": j["reponse"],
                       "ecart": None if j["reponse"] is None else abs(j["reponse"] - verite),
                       "proche": False, "perd": False} for j in js]
            avec = [l for l in lignes if l["ecart"] is not None]
            sans = [l for l in lignes if l["ecart"] is None]
            if avec:
                mini, maxi = min(l["ecart"] for l in avec), max(l["ecart"] for l in avec)
                for l in avec:
                    l["proche"] = l["ecart"] == mini
                    l["perd"] = not sans and maxi > mini and l["ecart"] == maxi
            for l in sans:                             # ne pas répondre, c'est être le plus loin
                l["perd"] = True
            for l in lignes:
                gains[l["id"]] = (300 if l["ecart"] == 0 else 200) if l["proche"] else (-100 if l["perd"] else 0)
            res = {"verite": verite, "lignes": lignes,
                   "t_verite": time.time() + T_VERITE / _ACC, "t_verdict": time.time() + T_VERDICT / _ACC}

        elif self.type == "menteur":
            opts = self.q["options"]
            for o in opts:
                o["votants"] = [j["id"] for j in js if j["reponse"] == o["id"]]
                if o["vrai"]:
                    for jid in o["votants"]:
                        gains[jid] += 200
                else:
                    for a in o["auteurs"]:
                        gains[a] += 100 * len(o["votants"])
            res = {"bonne": self.q["bonne"], "options": opts}

        elif self.type == "qui":
            comptes = {j["id"]: 0 for j in js}
            for j in js:
                if j["reponse"] in comptes:
                    comptes[j["reponse"]] += 1
            maxi = max(comptes.values()) if comptes else 0
            elus = [jid for jid, n in comptes.items() if n == maxi and n > 0]
            for j in js:
                if j["reponse"] in elus:
                    gains[j["id"]] = 100
            res = {"comptes": comptes, "elus": elus, "choix": {j["id"]: j["reponse"] for j in js}}

        for j in js:
            g = gains[j["id"]] * mult
            avant = j["points"]
            j["points"] = max(0, avant + g)            # jamais en dessous de zéro
            j["gain"] = j["points"] - avant
        res["gains"] = {j["id"]: j["gain"] for j in js}
        self.resultat = res
        self._phase("reveal", m["t_reveal"])

    # ── ce que voient les écrans ──
    def etat(self, jeton, adresse):
        en_jeu = self.phase not in ("lobby", "ouverture", "final")
        e = {
            "maintenant": time.time(), "phase": self.phase, "debut": self.debut, "fin": self.fin, "adresse": adresse,
            "acc": _ACC, "config": dict(self.config, minutes=self.minutes_estimees()[1], minutes_min=self.minutes_estimees()[0], n_qcm=self._n("qcm")), "n_ouverture": self.n_ouverture, "max_joueurs": MAX_JOUEURS,
            "joueurs": [{"id": j["id"], "nom": j["nom"], "couleur": j["couleur"], "avatar": j["avatar"], "points": j["points"],
                         "a_repondu": j["reponse"] is not None} for j in self.joueurs.values()],
            "classement": self.classement(),
            "manche": None, "question": None, "saisie": None, "resultat": None, "vote": None, "moi": None,
            "manches_prevues": len(self.plan),
        }
        if self.type and self.phase != "lobby":
            m = MANCHES[self.type]
            e["manche"] = {"numero": self.i_manche + 1, "total": len(self.plan), "type": self.type, "nom": m["nom"],
                           "regle": m["regle"], "mult": self.mult(), "i_q": self.i_q + 1, "n_q": self.n_questions(),
                           "finale": self.i_manche == len(self.plan) - 1, "theme": self.theme}
        if self.phase == "vote" or (self.phase == "intro" and self.vote and self.vote.get("choisi") == self.type):
            v = self.vote
            e["vote"] = {"candidats": [{"id": t, "nom": MANCHES[t]["nom"], "regle": MANCHES[t]["regle"]}
                                       for t in v["candidats"]],
                         "comptes": v["comptes"], "choisi": v["choisi"], "dernier": v.get("dernier"),
                         "egalite": v.get("egalite"), "t_intro": v.get("t_intro"),
                         "numero": self.i_manche + 1}
        if self.q and self.phase in ("ecrire", "question", "reveal"):
            e["question"] = {"texte": self.q["texte"], "unite": self.q["unite"], "image": self.q.get("image")}
        if self.phase == "theme":
            e["theme"] = {"decideur": self.decideur, "themes": self.themes, "choisi": self.theme}
        if self.saisie and self.phase in ("vote", "theme", "ecrire", "question", "reveal"):
            e["saisie"] = self.saisie
        if self.resultat and self.phase == "reveal":
            e["resultat"] = self.resultat
        if self.phase in ("scores", "final"):
            e["gains_manche"] = {j["id"]: j["points"] - self.points_debut_manche.get(j["id"], 0)
                                 for j in self.joueurs.values()}
        jid = self.jetons.get(jeton)
        if jid in self.joueurs:
            j = self.joueurs[jid]
            e["moi"] = {"id": jid, "reponse": j["reponse"] if en_jeu else None,
                        "gain": j["gain"] if self.phase == "reveal" else 0, "interdit": None}
            if self.type == "menteur" and self.phase == "question":
                e["moi"]["interdit"] = next((o["id"] for o in self.q["options"] if jid in o["auteurs"]), None)
        return e


JEU = None
ADRESSE = ""
TYPES_MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
              ".css": "text/css; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg",
              ".mp4": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml"}


class Requete(BaseHTTPRequestHandler):
    def log_message(self, *a):          # pas de journal dans la console
        pass

    def _json(self, obj, code=200):
        corps = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def _fichier(self, nom):
        chemin = (WEB / nom).resolve()
        if WEB not in chemin.parents or not chemin.is_file():
            self.send_error(404)
            return
        corps = chemin.read_bytes()
        # Requête partielle (Range) : le navigateur en a besoin pour boucler ou se placer dans une musique.
        total, m = len(corps), re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", ""))
        if m and (m.group(1) or m.group(2)) and total:
            debut = int(m.group(1)) if m.group(1) else max(0, total - int(m.group(2)))
            fin = min(int(m.group(2)), total - 1) if m.group(1) and m.group(2) else total - 1
            if debut >= total:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % total)
                self.end_headers()
                return
            if debut > fin:          # plage à l'envers : on l'ignore et on envoie tout
                debut, fin = 0, total - 1
            corps = corps[debut:fin + 1]
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (debut, fin, total))
        else:
            self.send_response(200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", TYPES_MIME.get(chemin.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(corps)
        except ConnectionError:      # le navigateur abandonne souvent une lecture audio en route
            pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self._fichier("ecran.html")
        if u.path in ("/jouer", "/jouer/"):
            return self._fichier("telephone.html")
        if u.path == "/demo":
            return self._fichier("demo.html")
        if u.path == "/api/etat":
            jeton = (parse_qs(u.query).get("jeton") or [""])[0]
            with JEU.verrou:
                JEU.avancer()
                return self._json(JEU.etat(jeton, ADRESSE))
        if u.path.startswith("/web/"):
            return self._fichier(u.path[5:])
        self.send_error(404)

    def do_POST(self):
        u = urlparse(self.path)
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 10000)
            d = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(d, dict):
                raise ValueError
        except (ValueError, UnicodeDecodeError):
            return self._json({"erreur": "Requête illisible."}, 400)
        with JEU.verrou:
            JEU.avancer()
            err, extra = None, {}
            if u.path == "/api/rejoindre":
                jeton, err = JEU.rejoindre(d.get("nom", ""), d.get("jeton", ""), d.get("avatar"))
                extra = {"jeton": jeton}
            elif u.path == "/api/repondre":
                err = JEU.repondre(d.get("jeton", ""), d.get("valeur", ""))
            elif u.path == "/api/lancer":
                err = JEU.lancer()
            elif u.path == "/api/config":
                err = JEU.regler(d)
            elif u.path == "/api/passer":
                JEU.passer()
            elif u.path == "/api/finir_manche":
                JEU.finir_manche()
            elif u.path == "/api/lobby":
                JEU.retour_lobby()
            elif u.path == "/api/retirer":
                JEU.retirer(d.get("id"))
            else:
                return self._json({"erreur": "Inconnu."}, 404)
        if err:
            return self._json({"erreur": err}, 400)
        self._json(dict({"ok": True}, **extra))


def main():
    global JEU, ADRESSE
    print("=" * 56)
    print("  LE GRAND QUIZ DU SALON")
    JEU = Jeu(charger_banques(), memoire="--sans-memoire" not in sys.argv)
    ADRESSE = "http://%s:%d/jouer" % (ip_locale(), PORT)
    try:
        serveur = ThreadingHTTPServer(("0.0.0.0", PORT), Requete)
    except OSError as e:
        raise SystemExit("Impossible d'ouvrir le port %d (%s). Le jeu tourne peut-être déjà." % (PORT, e))
    serveur.daemon_threads = True
    print("  Écran télé  : http://localhost:%d/" % PORT)
    print("  Téléphones  : %s" % ADRESSE)
    print("  (Ctrl+C pour arrêter)")
    print("=" * 56)
    if "--sans-navigateur" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open("http://localhost:%d/" % PORT)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nÀ bientôt !")


if __name__ == "__main__":
    main()
