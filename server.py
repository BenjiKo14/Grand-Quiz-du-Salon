"""Le Grand Quiz du Salon — serveur du jeu.

Lancement :  python server.py
Aucune installation : uniquement la bibliothèque standard de Python 3.

- L'écran télé s'ouvre sur http://localhost:8000/
- Les téléphones (même wifi) scannent le QR code affiché, ou ouvrent l'adresse indiquée.

Une partie : le QCM Éclair, des manches choisies au vote par les joueurs ou imposées par le présentateur,
puis la finale « La Pesée ». Les points montent de manche en manche, jusqu'à doubler en finale.
"""
import hashlib
import functools
import itertools
import json
import math
import os
import random
import re
import secrets
import select
import socket
import sys
import threading
import time
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import avis
import stats   # statistiques anonymes des parties (stats.py) : jamais bloquant, jamais d'exception

# ───────────── Réglages (modifiables) ─────────────
PORT = int(os.environ.get("QUIZ_PORT", "8000"))
MAX_JOUEURS = 20         # robots compris
MAX_ROBOTS = 4
# Deux paliers (docs/idees/grand-groupe.md) : de 2 à PALIER_SALON joueurs, le jeu « salon » (tout le monde sur scène) ;
# au-delà, la « soirée » : chacun pour soi, les SUR_SCENE premiers du classement aux pupitres, les autres en tribune.
PALIER_SALON = 8
SUR_SCENE = 6
SEUIL_REVELATION = 8     # au-delà : la révélation résume (joueurs par réponse, les 3 plus rapides) au lieu de « qui a dit quoi »
SEUIL_MENTEUR = 6        # Le Menteur, au-delà : MENSONGES_MAX mensonges tirés au sort (plus la vérité)
MENSONGES_MAX = 5
TIERS = 3                # Tous contre le roi et Le Hold-up : max(1, n // TIERS) défis en parallèle (voir n_defis)
SEUIL_COLONNES = 12      # classement télé : une colonne jusqu'à PALIER_SALON, deux jusqu'ici, puis un résumé
TROPHEES_MAX_GRAND = 6   # soirée : seulement les prix spéciaux mérités, au plus autant (sinon 8 s par joueur)
T_LISTE_PRIX = 0.6       # remise des prix : chaque nom de la liste rapide (places 4 et suivantes) au-delà du 3e

# Les types de manche. t = secondes pour répondre.
# NOUVELLE MANCHE : les robots (ROBOTS, Jeu._plan_robot) savent jouer toute saisie de type "choix", "ordre", "nombre" ;
# une saisie nouvelle ou une règle spéciale demande un cas dans _plan_robot. outils/test_robots.py échoue sinon. Le nombre de questions par manche se règle sur l'écran d'accueil
# (n ne sert plus qu'à vérifier qu'une banque a assez de questions pour être utilisable).
MANCHES = {
    "qcm": dict(nom="Le QCM Éclair", n=6, t=20, t_reveal=8.5,
                regle="Plusieurs réponses, une seule bonne. Plus vous êtes rapide, plus ça rapporte."),
    "vf": dict(nom="Vrai ou Faux Express", n=6, t=10, t_reveal=8.1,
               regle="Vrai ou faux ? Dix secondes, pas une de plus."),
    # L'Intrus : quatre propositions sans question ; l'explication (« raison ») s'affiche à la révélation, Jean-Mi ne la lit pas.
    "intrus": dict(nom="L'Intrus", n=4, t=20, t_reveal=10,
                   regle="Quatre propositions, pas de question : trois ont un point commun, à vous de trouver l'intrus."),
    "menteur": dict(nom="Le Menteur", n=3, t=25, t_ecrire=45, t_reveal=16,
                    regle="Inventez une fausse réponse, puis retrouvez la vraie. Des points pour la vérité "
                          "et pour chaque personne piégée."),
    # min_humains : on vote pour une vraie personne du salon ; les robots ne comptent pas (2 humains + des robots : non).
    # max_joueurs : tous les noms sont toujours proposés ; au-delà de 8, la manche ne se joue pas (demande du propriétaire).
    "qui": dict(nom="Qui dans le salon ?", n=4, t=15, t_reveal=11, min_joueurs=3, max_joueurs=8, min_humains=3,
                regle="Votez pour un joueur. Ceux qui votent comme la majorité marquent des points."),
    # Lettre par lettre : QCM dont le texte se dévoile une lettre à la fois (tous les E, puis tous les L…). Chaque question tire
    # au sort ce qui se dévoile : la question, les réponses, ou les deux (DEVOILE_MODES). Tout est lisible vers T_DEVOILE s.
    "lettres": dict(nom="Lettre par lettre", n=6, t=25, t_reveal=8.5, banque="qcm", t_regle=12,
                    regle="La question ou les réponses apparaissent lettre par lettre. Répondez avant que tout soit dévoilé : "
                          "plus c'est tôt, plus ça rapporte."),
    "carte": dict(nom="Le QCM à la carte", n=6, t=20, t_reveal=8.5, banque="qcm",
                  regle="Le dernier du classement choisit le thème. Ensuite, c'est du QCM : rapide et juste."),
    # Tous contre le roi : la première place contre tous les autres réunis en une équipe (QCM, une réponse par camp).
    # min_manche : jamais proposée avant la manche 4 ; t_regle : durée de la règle tant que sa voix n'est pas enregistrée.
    "roi": dict(nom="Tous contre le roi", n=6, t=20, t_reveal=8.5, banque="qcm", min_joueurs=3, min_manche=4, t_regle=18,
                regle="La première place contre tout le salon. Une réponse par camp : le premier camp qui trouve gagne.",
                # à 6 joueurs et plus : un tiers des joueurs (les premières places) dans le camp des rois (n_defis)
                regle_grand="Les premières places contre tout le salon. Une réponse par camp : le premier camp qui trouve gagne."),
    # Plus ou moins : deux propositions face à face, laquelle l'emporte ? Cousine du Vrai ou Faux : deux boutons, très rapide.
    "plusmoins": dict(nom="Plus ou moins", n=6, t=8, t_reveal=8.1, t_regle=7,
                      regle="Deux propositions face à face : touchez celle qui l'emporte. Huit secondes, pas une de plus."),
    # Chronologie express : remettre 4 éléments dans l'ordre (banque questions/chrono.json). t_regle : voir « roi ».
    "chrono": dict(nom="Chronologie express", n=4, t=30, t_reveal=10, t_regle=12,
                   regle="Remettez quatre éléments dans l'ordre. Tout juste : gros points, et la rapidité paie. "
                         "Sinon, des points pour chaque élément bien placé."),
    # Le Tiroir à indices : 4 indices qui sortent un par un (T_INDICE), une seule tentative tapée au téléphone.
    # t = 3 × 9 s entre les indices + 10 s après le dernier : la plus longue des manches par question.
    "tiroir": dict(nom="Le Tiroir à indices", n=4, t=37, t_reveal=14, t_regle=13,
                   regle="Quatre indices sortent un par un. Une seule tentative chacun : "
                         "plus tôt vous trouvez, plus ça rapporte."),
    # En duo : le classement figé au début de la manche forme les paires (1er avec dernier, 2e avec avant-dernier…).
    # pair : jamais proposée avec un nombre impair de joueurs (robots compris). Voir le bloc « En duo » de la classe Jeu.
    "duo": dict(nom="En duo", n=6, t=20, t_reveal=10, banque="qcm", min_joueurs=4, pair=True, t_regle=15,
                regle="La première place fait équipe avec la dernière, la deuxième avec l'avant-dernière… "
                      "Même bonne réponse que votre duo, sans vous concerter : des points pour les deux. Même erreur : un petit lot."),
    # Un, deux, trois… Paillettes ! : pas de question, une course (voir le bloc « Paillettes » de la classe Jeu). Les « questions »
    # de questions/paillettes.json sont les noms des traversées. PAS une manche que l'on vote : une surprise entre deux manches, une
    # seule traversée, pas à toutes les parties (P_SURPRISE, _tirer_surprise ; demande du propriétaire).
    "paillettes": dict(nom="Un, deux, trois… Paillettes !", n=1, n_max=1, t=48, t_reveal=10, t_regle=15,
                       regle="Gardez le doigt appuyé pour avancer pendant que Jean-Mi compte, le dos tourné. "
                             "À « Paillettes ! », il se retourne : ceux qui bougent encore reculent de trois pas."),
    # L'Image floue : l'autre surprise entre deux manches (1er janvier 2027 : « un happening pour l'image qui devient nette »). UNE photo
    # de web/images/flou_*.jpg, méconnaissable, qui devient nette en T_FLOU secondes sur la télé ; quatre propositions. Voir SURPRISES.
    "flou": dict(nom="L'Image floue", n=1, n_max=1, t=22, t_reveal=9, t_regle=9,
                 regle="Une image toute floue devient nette petit à petit. Reconnaissez-la avant les autres : plus c'est tôt, plus ça rapporte."),
    # Ou l'autre ? : une seule proposition visible, l'autre reste cachée jusqu'à ce que tout le monde ait voté. Banque du QCM : la
    # bonne réponse et une fausse tirée au sort, et le côté caché tiré au sort aussi (la même question ne se pose pas deux fois
    # pareil). tri : la fonction qui écarte les questions qui n'ont pas de sens ainsi.
    "autre": dict(nom="Ou l'autre ?", n=6, t=12, t_reveal=12, banque="qcm", tri="va_avec_autre", t_regle=10,
                  regle="Une réponse visible, l'autre cachée. C'est celle que vous voyez… ou c'est l'autre ?"),
    # Chacun son thème : chacun choisit le sien (de la dernière place à la première), puis joue SES questions, en même temps que les autres.
    # max_joueurs : au-delà de 8, choisir chacun son tour serait trop long (demande du propriétaire). Voir le bloc « Chacun son thème » de Jeu.
    "solo": dict(nom="Chacun son thème", n=6, t=20, t_reveal=8.5, banque="qcm", max_joueurs=8, t_regle=10,
                 regle="Chacun choisit son thème, de la dernière place à la première. Puis chacun pour soi : "
                       "vos propres questions, sur votre téléphone."),
    "pesee": dict(nom="La Pesée", n=4, t=30, t_reveal=16.5,
                  regle="Estimez un nombre. Le plus proche gagne gros, les plus loin perdent des points, les autres marquent selon leur précision."),
}
# Déroulé d'une partie : "vote" = les joueurs choisissent parmi 3 manches tirées au sort ;
# "impose" = le présentateur choisit lui-même (tiré au sort au lancement, pour varier les parties).
# Le nombre de manches et de questions se règle sur l'écran d'accueil (voir CONFIG_DEFAUT plus bas).
VOTABLES = ["vf", "intrus", "menteur", "qui", "roi",
            "plusmoins"]
VOTABLES += ["chrono"]   # Chronologie express
VOTABLES.append("lettres")         # Lettre par lettre
VOTABLES.append("tiroir")          # Le Tiroir à indices : dès 2 joueurs, jamais en finale
VOTABLES.append("duo")             # En duo : nombre PAIR de joueurs, 4 au moins
VOTABLES.append("autre")           # Ou l'autre ? : dès 2 joueurs
VOTABLES.append("solo")            # Chacun son thème : jusqu'à 8 joueurs
# Jamais proposé au vote (personne ne le choisissait : demande du propriétaire, 1er janvier 2027), mais Jean-Mi peut toujours l'imposer.
IMPOSABLES = VOTABLES + ["carte"]
MULT_FINALE = 2          # la dernière manche compte double ; les autres montent régulièrement de ×1 à ×2
P_IMPOSE = 0.35          # chance qu'une manche du milieu soit imposée par le présentateur plutôt que votée
RECENTS = 4              # une famille de thèmes ne revient pas avant 4 questions, même d'une manche à l'autre (Jeu._varier)
# Les surprises : ni votées ni imposées, entre deux manches, chacune une fois par partie au plus et jamais deux au même endroit.
SURPRISES = ("paillettes", "flou")
P_SURPRISE = 0.4         # chance qu'une partie ait sa course surprise (Un, deux, trois… Paillettes !)
P_FLOU = 0.4             # … et son image floue (tirées séparément)
T_FLOU = 17.0            # l'image est tout à fait nette au bout de ce temps (le chrono dure encore 5 s)
# Les farces faites à une première place trop confortable (demande du propriétaire, 29 décembre 2026) : l'embêter, jamais la tromper. Une ou
# deux questions par manche, dès la 3e, quand elle a FARCE_AVANCE de plus que la deuxième. Jamais en duo, contre le roi ni en finale ;
# seulement dans les manches ci-dessous (à choix, et assez longues). Tout se passe sur son téléphone (telephone.html, « Les farces »).
# Pas n'importe où : « balade » demande du temps et des réponses courtes à lire en mouvement ; au Vrai ou Faux (dix secondes, une chance
# sur deux), rien qui fasse perdre plus d'un instant ; « ordre » n'a pas de sens à deux réponses.
# « certain » : « Êtes-vous sûr de vous ? » après avoir touché une réponse, et une fois sur deux un second, oui et non échangés.
FARCES = {"qcm": ("question", "ordre", "chat", "pub", "buee", "balade", "certain"), "carte": ("question", "ordre", "chat", "pub", "buee", "balade", "certain"),
          "intrus": ("ordre", "chat", "pub", "buee", "balade", "certain"), "autre": ("question", "chat", "pub", "certain"), "vf": ("question", "chat", "certain")}
FARCE_MANCHE, FARCE_AVANCE = 3, 0.25
FARCE_COURTE = 18        # « balade » : les cases rebondissent dans tout l'écran, seulement si toutes les réponses tiennent en 18 caractères
# Le pouvoir de farceur (30 décembre 2026) : quand la dernière place ne reçoit pas d'image, une chance sur trois que quelqu'un de la moitié
# du bas (tiré au sort) choisisse en secret une victime, pendant que les autres font un pronostic (BONUS_PRONO). La victime a des farces toute la manche suivante (chaque question : FARCEUR_CHANCE, une au moins). Jean-Mi n'en fait alors aucune.
P_FARCEUR, FARCEUR_CHANCE, FARCEUR_MAX = 1 / 3.0, 0.6, 2
BONUS_PRONO = 100        # « Qui marquera le plus de points à la prochaine manche ? » (on peut parier sur soi-même)
P_INTERMEDE = 0.6        # chance d'un intermède (blague, licorne…) après un classement

T_VOTE = 25
T_RESULTAT_VOTE = 4.8    # résultat du vote affiché avant la présentation de la manche (vote.clos : 4,3 s au plus)
# Chacun son thème : secondes pour choisir (la dernière place découvre la liste, elle a un peu plus), puis le temps de voir le choix sur la
# télé ; THEMES_EN_PLUS : thèmes de plus que de joueurs (au moins THEMES_SOLO_MIN en tout), pour que la première place choisisse aussi.
T_THEME_SOLO, T_THEME_SOLO_PREMIER, T_SOLO_POSE, THEMES_EN_PLUS, THEMES_SOLO_MIN = 10, 15, 1.3, 2, 6
T_THEME = 20             # le dernier choisit le thème du QCM à la carte (le roi, dans « Tous contre le roi »)
CHRONO_PLACE = 25        # Chronologie express : par élément à sa place quand l'ordre n'est pas entièrement juste
# Rapidité : points d'une bonne réponse, de la dernière seconde (min) à tout de suite (max). La courbe est au carré :
# les premières secondes valent beaucoup plus que les suivantes (demande du propriétaire : bien récompenser la vitesse).
# La Pesée, règles du propriétaire (22 décembre 2026), AVANT le ×2 de la finale : le plus proche 150 (250 s'il tombe pile : 500 affichés, demande du 29 décembre) ;
# un tiers des joueurs, les plus loin, perd des points (pertes_pesee) ; les autres gagnent leur précision (precision_pesee) × 100.
# Simulé de 3 à 20 joueurs : une finale rapporte en moyenne autant qu'une manche de QCM.
PESEE_PROCHE, PESEE_PILE, PESEE_PRECISION = 150, 250, 100
PESEE_TARIFS = (25, 75)              # du moins loin des perdants au dernier ; un seul perdant : le tarif du dernier
PESEE_PAS = 5                        # arrondi des pertes, et écart minimum entre deux places (10 une fois doublé)
POINTS_RAPIDE = {"vf": (20, 180), "plusmoins": (20, 180), "autre": (20, 180)}
POINTS_RAPIDE_DEFAUT = (20, 250)     # QCM, intrus, à la carte, lettre par lettre
TEXTE_INTRUS = "Trois vont ensemble. Lequel est l'intrus\u00a0?"   # L'Intrus n'a pas de question : ce texte la remplace
DEVOILE_MODES = ["question", "reponses", "tout"]
T_DEVOILE = 14.0         # Lettre par lettre : tout est lisible au bout de ce temps (secondes)
# Temps de lecture (demande du propriétaire, 20 décembre 2026 : « on perdrait des points en lisant ») : la question s'affiche
# SEULE pendant T_LECTURE, puis les propositions apparaissent ; le chrono, les points de rapidité et les robots partent de
# là (Jeu.t_choix). Durée selon la longueur du texte : T_LECTURE_MIN jusqu'à LECTURE_BASE caractères, puis un supplément
# de 1 s par LECTURE_VITESSE caractères, au plus T_LECTURE_MAX. La question dure T_LECTURE de plus (le temps pour
# répondre ne diminue pas). Réponse envoyée pendant la lecture : refusée (MSG_LECTURE).
T_LECTURE_MIN, T_LECTURE_MAX = 2.0, 3.5
LECTURE_BASE, LECTURE_VITESSE = 30, 40      # QCM : médiane 53 caractères -> 2,6 s ; 90 caractères et plus -> 3,5 s
MSG_LECTURE = "Patience : lisez la question, les propositions arrivent !"
# Manches concernées : un texte de question ET une liste de propositions à lire. Le Hold-up (questions de duel) aussi,
# à part (_avancer_holdup). PAS concernées : lettres (son propre dévoilement), vf et plusmoins (rythme rapide, deux
# boutons), intrus (pas de question), pesee (saisie numérique), tiroir (indices), menteur (21 décembre 2026 : la question
# est connue puisqu'on vient d'écrire son mensonge, les propositions arrivent tout de suite).
LECTURE = ("qcm", "carte", "roi", "duo", "qui", "chrono", "autre", "solo")
CHRONO_MIN, CHRONO_MAX = 80, 250   # Chronologie express : ordre entièrement juste, de la dernière seconde à tout de suite
GAIN_ROI = 200           # Tous contre le roi : la question gagnée (avant le multiplicateur), pour le roi ou pour CHAQUE membre de l'équipe
# Le Hold-up (rebondissement entre deux manches, au plus une fois par partie) : la dernière place braque un autre joueur
# en duel sur une question de QCM. Voir le bloc « Le Hold-up » de la classe Jeu.
T_HOLDUP_CIBLE = 20      # la dernière place choisit sa cible ; sans choix, c'est la première place
T_HOLDUP_CHOISI = 5      # la cible est annoncée avant le duel
T_HOLDUP_DUEL = 20       # le duel : seuls la dernière place et la cible peuvent répondre
T_HOLDUP_SUSPENSE = 3    # verdict : la bonne réponse et les deux réponses d'abord, le transfert de points ensuite
PART_HOLDUP = 0.2        # le butin : 20 % des points de la cible, arrondis à la dizaine…
MIN_HOLDUP = 100         # … au moins 100, sans jamais dépasser ce que la cible possède
T_HOLDUP_ESTIME = 60     # durée ajoutée à l'estimation quand le Hold-up peut avoir lieu (3 joueurs et 4 manches au moins)
PHASES_HOLDUP = ("holdup", "holdup_cible", "holdup_duel", "holdup_verdict")
T_REPONSE_MIN = 0.3      # réponse mesurée par le téléphone : personne ne lit et ne touche en moins de 0,3 s
RATTRAPAGE_MAX = 1.5     # … et on ne lui rend jamais plus de 1,5 s par rapport à l'arrivée (réseau 4G + sondage de 500 ms)
# Rythmé par Jean-Mi (21 décembre 2026, « dès qu'il a fini sa phrase, bim, on switche ») : la télé prévient quand la
# réplique d'un écran est finie (/api/voix_finie) et on enchaîne aussitôt (T_REVEAL_APRES), avec un minimum d'affichage par
# phase (MINI_VOIX ; révélation : T_REVEAL_MIN, plus là où il y a beaucoup à lire). Sans son : les durées prévues.
T_REVEAL_MIN = 4.0
MINI_VOIX = {"vedette": 2.5, "intermede": 2.0, "intro": 1.5, "scores": 4.5, "annonce": 0.8, "holdup": 3.0, "theme": 0.0}   # scores : le décompte animé dure 4,1 s
# Menteur et Qui dans le salon ? : allongés à la demande du propriétaire (22 décembre 2026, « plus de temps pour lire »).
# Tiroir : 10 s depuis que la révélation remontre les quatre indices (23 décembre 2026).
T_REVEAL_MIN_LIRE = {"menteur": 4.0, "qui": 8.0, "chrono": 6.0, "tiroir": 10.0, "duo": 5.0, "intrus": 5.0}
T_LIRE_MENSONGE = 1.5    # Le Menteur : en plus, par proposition affichée (4 : 10 s en tout ; 6 : 13 s)
APRES_VOIX = 0.2         # le blanc laissé après la fin d'une réplique avant d'enchaîner (propriétaire, 21 décembre 2026)
T_REVEAL_APRES = APRES_VOIX
T_COMPLET = 1.8          # tout le monde a répondu : on laisse ce délai avant d'enchaîner (2,5 avant le 21 décembre)
DEJA_MAX = 10000         # questions posées retenues par banque (bien plus que la plus grande banque)
MIN_PAR_THEME = 8        # un thème n'est proposé que s'il a au moins autant de questions
T_TIRAGE = 1.2           # égalité au vote : en plus, pour le tirage au sort animé (fini à 5,8 s ; vote.egalite : 5,9 s)
T_SCORES = 10            # classement entre deux manches (12 avant le 21 décembre : « on attend un peu trop »)
# Prix spéciaux de fin de partie : (clé, titre). Un par joueur, tirés des statistiques de la partie ; les quatre
# derniers servent à ceux qui n'ont rien décroché. Chaque clé a sa réplique « trophee.<clé> » dans web/repliques.js.
TROPHEES = [("eclair", "Prix de l'éclair"), ("tortue", "Prix de la tortue"), ("cerveau", "Prix du cerveau"),
            ("boulette", "Prix de la boulette"), ("pifometre", "Prix du pifomètre déréglé"), ("lynx", "Prix de l'œil de lynx"),
            ("baratin", "Prix du baratin"), ("poire", "Prix de la bonne poire"), ("distrait", "Prix de la tête en l'air"),
            ("sprint", "Prix de la plus belle manche")]
CONSOLATIONS = [("humeur", "Prix de la bonne humeur"), ("fairplay", "Prix du fair-play"), ("sourire", "Prix du plus beau sourire"),
                ("mystere", "Prix mystère"), ("canape", "Prix du canapé"), ("courage", "Prix du courage"),
                ("grignotage", "Prix du grignotage"), ("coiffure", "Prix de la deuxième plus belle coiffure"),
                ("discretion", "Prix de la discrétion"), ("elegance", "Prix de l'élégance")]   # plus que PALIER_SALON : personne sans prix
T_INDICE = 9             # Tiroir à indices : un nouvel indice toutes les 9 s (le premier dès le début de la question)
POINTS_TIROIR = [250, 200, 150, 100]   # Tiroir : points (avant le multiplicateur) selon le nombre d'indices affichés à la validation
TROPHEES.append(("casse", "Prix du casse du siècle"))   # Le Hold-up : un braquage réussi (stats « braquage » = le butin)
# En duo : même bonne réponse = points de rapidité habituels (POINTS_RAPIDE_DEFAUT) calculés sur le plus LENT des deux ;
# même MAUVAISE réponse = un petit lot de consolation (« au moins, vous êtes d'accord »), avant le multiplicateur ;
# réponses différentes, ou une seule réponse : 0. Une bonne réponse commune paie toujours au moins DUO_ACCORD_FAUX + 10.
DUO_ACCORD_FAUX = 30
# Un, deux, trois… Paillettes ! (bloc « Paillettes » de la classe Jeu). Distances de 0 (départ) à 1 (Jean-Mi) ; durées en secondes de jeu.
T_COURSE = 17.0          # doigt appuyé sans jamais lâcher, il faudrait ce temps pour toute la traversée
RECUL_COURSE = 0.15      # pris en train de bouger : « trois pas en arrière »
T_PLACE_COURSE = 3.0     # avant le premier compte : le temps de se placer, le pouce sur le bouton
T_TOURNE = 0.7           # du début du mot « Paillettes ! » au moment où Jean-Mi commence à se retourner
MARGE_COURSE = (0.55, 0.45, 0.35)   # … puis la tolérance avant qu'il ne voie ceux qui bougent (de traversée en traversée)
T_RESEAU_COURSE = 0.25   # le verdict attend ce temps : un doigt levé à l'heure mais arrivé en retard (4G) est pardonné
T_REGARD = (1.7, 3.2)    # combien de temps il regarde
T_FIN_REGARD = 0.35      # un doigt posé juste avant qu'il se retourne n'est pas puni
T_VUE_COURSE = 0.15      # les positions partent vers la télé au plus toutes les 0,15 s (elle prolonge le mouvement seule)
POINTS_ARRIVEE = [300, 250, 220]     # les trois premiers arrivés ; les suivants POINTS_ARRIVE ; les autres selon la distance
POINTS_ARRIVE, POINTS_DISTANCE = 200, 150
# Ce que Jean-Mi peut dire en comptant : [(mot, secondes avant le mot suivant)…]. Le dernier mot est TOUJOURS « paillettes » et il
# ne se retourne QUE sur celui-là : tout le reste est une feinte. Chaque mot est une réplique paillettes.mot.<mot> (repliques.js).
COMPTES = {
    "normal": [("un", 0.9), ("deux", 0.9), ("trois", 0.9)],
    "vite": [("un", 0.42), ("deux", 0.42), ("trois", 0.42)],
    "lent": [("un", 1.4), ("deux", 1.4), ("trois", 1.7)],
    "suspense": [("un", 0.8), ("deux", 0.8), ("trois", 2.6)],
    "quart": [("un", 0.8), ("deux", 0.9), ("deuxQuart", 1.2), ("deuxDemi", 1.2), ("trois", 0.8)],
    "paillasson": [("un", 0.8), ("deux", 0.8), ("trois", 0.8), ("paillasson", 1.7), ("trois", 0.8)],
    "patisserie": [("un", 0.8), ("deux", 0.8), ("trois", 0.8), ("patisserie", 1.8)],
    "brutal": [("un", 0.9)],
    "rebours": [("trois", 0.8), ("deux", 0.8), ("un", 1.0)],
    "atchoum": [("un", 0.8), ("deux", 1.0), ("atchoum", 1.6), ("trois", 0.7)],
    "perdu": [("un", 0.8), ("deux", 0.7), ("trois", 0.7), ("quatre", 0.7), ("cinq", 0.9), ("euh", 1.5)],
    "deuxFois": [("un", 0.7), ("deux", 0.7), ("un", 0.7), ("deux", 0.7), ("trois", 0.8)],
}
COMPTES_DEBUT = ("normal", "lent")   # le tout premier compte de la manche : sans piège
T_AUTRE_MONTRE, T_AUTRE_VERDICT = 1.7, 4.2   # Ou l'autre ? : la carte se retourne, puis la bonne réponse s'allume
T_VERITE = 3             # Pesée : la jauge part vers la bonne réponse
T_VERDICT = 9.5          # Pesée : annonce du plus proche / du plus loin (la jauge feinte entre les deux)
ESSAI = sys.argv[sys.argv.index("--essai") + 1] if "--essai" in sys.argv[:-1] else ""   # essayer une manche (voir Jeu._plan)
ESSAIS_PODIUM = {"podium-chat": 25, "podium-chien": 26, "podium-clown": 27, "podium-magicien": 28,
                 "podium-vampire": 29, "podium-robot": 30, "podium-pirate": 31, "podium-astronaute": 32, "podium-ninja": 33, "podium-poule": 34}
ESSAIS_FETES = {"podium-triomphe": "triomphe", "podium-danse": "danse", "podium-paillettes": "paillettes", "podium-photo": "photo"}   # … avec cette fête-là   # … ou la remise des prix, gagnée par le Chat ou par le Chien (voir _essai_podium) ; « --essai anecdote » : voir _prevoir_anecdotes
_ACC = float(os.environ.get("QUIZ_ACCELERE", "1"))   # > 1 pour accélérer (tests)

# ───────────── Joueurs robots ─────────────
# On les ajoute depuis l'accueil de la télé (POST /api/robot). Ils n'ont pas de téléphone : le serveur les fait jouer
# (voir le bloc « Les robots » de la classe Jeu : _planifier_robots, _plan_robot, _robots_agir). Leur comportement est
# rangé par TYPE DE SAISIE (choix, ordre, nombre, texte, choix d'un joueur), avec quelques cas particuliers par manche :
# une nouvelle manche de type QCM marche donc avec les robots sans rien écrire. outils/test_robots.py vérifie que les
# robots répondent dans TOUTES les manches de MANCHES.
ROBOTS = {
    # sait : probabilité de connaître la réponse (sinon : au hasard parmi les propositions).
    # delai : secondes avant de répondre (min, max) pour une question de T_REF_ROBOT s ; None = jusqu'à presque la fin du chrono.
    #         Plus court, proportionnellement, quand la question est plus courte (Plus ou moins 8 s, Vrai ou Faux 10 s).
    # lettres : Lettre par lettre, part du texte dévoilée quand il répond (1 = tout ; au-delà de 1 : après le dévoilement).
    # pesee : La Pesée, erreur relative ; « x2 » = du simple au double ou à la moitié.
    # tiroir : Tiroir à indices, chances de trouver au 1er, 2e, 3e, 4e indice (le reste : jamais).
    # vise_premier : défis comme Le Hold-up, chance de viser la première place (sinon un autre joueur au hasard).
    # course : Paillettes, chances à chaque compte d'être pris, puis de s'arrêter trop tôt ; délai avant d'avancer (min, max).
    # Par défaut, un robot participe à tout défi comme un humain (il braque, il peut être la cible, il joue le duel).
    "fort": dict(sait=0.75, delai=(2, 6), lettres=(0.4, 0.6), pesee=0.10, tiroir=(0.15, 0.50, 0.20, 0.10), vise_premier=1.0,
                 course=(0.05, 0.15, 0.2, 0.5)),
    "moyen": dict(sait=0.50, delai=(5, 12), lettres=(0.65, 0.85), pesee=0.35, tiroir=(0.05, 0.15, 0.45, 0.20), vise_premier=0.5,
                  course=(0.15, 0.35, 0.4, 1.0)),
    "nul": dict(sait=0.25, delai=(10, None), lettres=(0.9, 1.3), pesee="x2", tiroir=(0.0, 0.0, 0.10, 0.45), vise_premier=0.0,
                course=(0.30, 0.50, 0.8, 1.8)),
}
T_REF_ROBOT = 20          # durée de question pour laquelle les délais de ROBOTS sont donnés (le QCM)
FIN_ROBOT = 0.92          # un robot répond au plus tard à 92 % du chrono
T_ROBOT_RAPIDE = (2, 5)   # vote des manches, choix du thème, cible du Hold-up : au hasard, rapidement
NOMS_ROBOTS = ["Robo-Gégé", "R2-Mamie", "Bip-Bop", "Kiki-Tron", "Zézette 3000", "Gloubi-Boulon",
               "Tic-Tac 2000", "Clic-Clac", "Mimi-Volt", "Bidule-X"]

EMBALLE = getattr(sys, "frozen", False)    # lancé depuis l'exécutable fabriqué par PyInstaller (outils/exe/)


def dossier_donnees():
    """Où garder les réglages et les questions déjà posées. À côté de server.py en temps normal ; pour l'exécutable,
    dans le dossier de l'utilisateur (le contenu de l'exe est décompressé dans un dossier temporaire effacé à la sortie)."""
    if not EMBALLE:
        return Path(__file__).resolve().parent
    if sys.platform == "win32":
        racine = Path(os.environ.get("APPDATA") or Path.home())
    elif sys.platform == "darwin":
        racine = Path.home() / "Library" / "Application Support"
    else:
        racine = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    d = racine / "Grand-Quiz-du-Salon"
    ancien = racine / "Super-Quiz"                 # nom d'avant la v1.5 : on garde réglages et questions déjà posées
    try:
        if ancien.is_dir() and not d.exists():
            ancien.rename(d)
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        d = Path(os.path.dirname(sys.executable))
    return d


BASE = Path(getattr(sys, "_MEIPASS", "")).resolve() if EMBALLE else Path(__file__).resolve().parent   # web/ et questions/
DONNEES = dossier_donnees()                                                                  # fichiers écrits par le jeu
WEB = BASE / "web"
DOSSIER_QUESTIONS = BASE / "questions"
FICHIER_DEJA = DONNEES / "deja_posees.json"
# Un joueur = un avatar (accessoire, N_AVATARS, même ordre que AVATARS dans web/avatars.js) + une couleur.
# Il y a plus d'avatars que de joueurs possibles : chacun a le sien (un avatar pris est refusé). La couleur vient en plus :
# l'avatar i prend COULEURS[i % 8] si personne ne l'a, sinon la moins utilisée ; au-delà de 8 joueurs elles se répètent.
COULEURS = ["#ff3d8b", "#18c8b0", "#ffd23f", "#5b8cff", "#ff7a3d", "#a56bff", "#7bd94e", "#f2efe6"]
N_AVATARS = 35
AVATARS_EPARGNES = (20, 25, 26, 34)   # Le Bébé, le Chat, le Chien, la Poule (AV_… dans avatars.js) : le tableau jeté ne leur tombe jamais sur la tête
# Réglages de la partie, modifiables sur l'écran d'accueil et gardés dans config.json.
# manches : de 1 à 12 (QCM d'ouverture, manches votées ou imposées, finale). questions : de 1 à 12, le même nombre
# pour toutes les manches, exactement celui qui est affiché (rien d'autre ne le modifie).
# explications : le présentateur lit la règle de chaque manche (à décocher quand tout le monde connaît le jeu).
# themes_off : familles de thèmes décochées (NOMS_FAMILLES), voir FAMILLES ; vide = tous les thèmes.
# vitesse : le temps de lire les résultats après chaque question (demande du propriétaire, 22 décembre 2026) : des secondes en
# plus sur toute révélation, avec ou sans son. Un nombre de secondes et pas un coefficient : +20 % de 4 s ne se verrait pas.
# Ni les chronos ni les points ne changent. Réglable à l'accueil et en pleine partie (menu ⚙).
# Les noms ont changé le 24 décembre 2026 (l'ancien « Normal » est devenu « Rapide », « Lent » « Normal », « Très lent » « Lent ») ;
# « Normal » (+ 3 s) est le réglage par défaut. Un ancien config.json qui dit tres_lente est lu comme lente.
VITESSES = {"rapide": 0, "normale": 3, "lente": 6}
CONFIG_DEFAUT = {"manches": 6, "questions": 5, "explications": True, "themes_off": [], "vitesse": "normale", "lecture": False,
                 "farces": True, "anecdotes": True}                   # anecdotes : en montrer ou non ; dites à voix haute si « lecture » est cochée
MAXI_REGLAGE = 12
FICHIER_CONFIG = DONNEES / "config.json"
N_MAX = int(os.environ.get("QUIZ_N_MAX", "0"))       # > 0 : limite le nombre de questions par manche (démo)


# Durée des voix (web/voix/index.json) : les étapes où le présentateur explique durent le temps de sa réplique.
try:
    VOIX = json.loads((WEB / "voix" / "index.json").read_text(encoding="utf-8"))
    VOIX = VOIX if isinstance(VOIX, dict) else {}
except (OSError, ValueError):
    VOIX = {}


# Les questions lues à voix haute (réglage « lecture », 24 décembre 2026) : web/voix/lues/<empreinte du texte>.mp3, faites par
# outils/lire_questions.py. LUES : {empreinte: durée}. Vide (version à télécharger sans ces sons) : la case n'est pas montrée.
try:
    LUES = json.loads((WEB / "voix" / "lues" / "index.json").read_text(encoding="utf-8"))
    LUES = LUES if isinstance(LUES, dict) else {}
except (OSError, ValueError):
    LUES = {}
LISIBLES = ("qcm", "carte", "roi", "duo", "vf", "autre", "plusmoins", "qui", "chrono", "menteur", "pesee")   # pas Lettre par
# lettre (le texte se dévoile), ni L'Intrus, le Tiroir et Paillettes (pas de question)
T_LUE_MOYENNE = 5.0      # secondes, pour l'estimation de la durée
APRES_LUE = 0.7          # entre la fin de la lecture et les propositions (le temps que le son se charge compris)


# Les anecdotes de Clari-Minette (25 décembre 2026, demande du propriétaire : « quelques questions qui ont une anecdote intéressante,
# en donner une de temps en temps ») : après certaines réponses, une phrase de Jean-Mi (parfois) puis une de Clari-Minette.
# questions/anecdotes.json, reliées aux questions par leur énoncé exact dans la banque. Voir le bloc « Les anecdotes » de la classe Jeu.
def charger_anecdotes():
    """{énoncé exact d'une question: anecdote}. Fichier absent ou abîmé : le jeu se joue sans anecdotes."""
    try:
        liste = json.loads((DOSSIER_QUESTIONS / "anecdotes.json").read_text(encoding="utf-8"))
        return {t: a for a in liste if a["clari"] and isinstance(a["jeanmi"], str) for t in a["questions"]}
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("  ! anecdotes.json illisible (%r) : pas d'anecdotes." % e)
        return {}


ANECDOTES = charger_anecdotes()
# Leurs voix : {"157": {"jm": 3.02, "cm": 10.85}}, en secondes. Vide (version à télécharger) : la case n'est pas montrée.
try:
    SONS_ANECDOTES = json.loads((WEB / "voix" / "anecdotes" / "index.json").read_text(encoding="utf-8"))
    SONS_ANECDOTES = SONS_ANECDOTES if isinstance(SONS_ANECDOTES, dict) else {}
except (OSError, ValueError):
    SONS_ANECDOTES = {}
SANS_ANECDOTE = ("pesee", "paillettes", "solo")                    # ni le Hold-up, qui a ses propres phases
ANECDOTES_MAX = {"rapide": 0, "normale": 1, "lente": 2}    # par manche, selon la vitesse
P_ANECDOTE = {None: 0.67, True: 0.5, False: 1.0}   # chance d'une anecdote (lente : d'une deuxième) dans une manche, selon que la
# précédente en a eu une (None : c'est la première) : 2 manches sur 3 à la longue, jamais deux manches de suite sans
T_REPLIQUE_REVEAL = 8.0    # la plus longue réaction de Jean-Mi à une réponse (7,5 s), chargement compris ; voix_finie abrège
T_AVANT_ANECDOTE, T_ENTRE_ANECDOTE, T_APRES_ANECDOTE = 0.4, 0.3, 0.8    # les blancs autour des deux voix
T_BANDEAU_ANECDOTE = 2.0   # sans voix : le bandeau arrive, puis on le lit (1 s, plus 14 caractères par seconde)
VITESSE_BANDEAU = 14.0


def empreinte_lue(texte):
    """Le nom du fichier qui lit ce texte (voir outils/lire_questions.py)."""
    return hashlib.md5(texte.encode("utf-8")).hexdigest()[:12]


@functools.lru_cache(maxsize=None)   # VOIX ne change pas en cours de route ; etat() l'appelle des centaines de fois
def duree_voix(cle, defaut):
    """Durée de la plus longue variante d'une réplique (« intro.qcm », « regle.vf »…), ou la valeur par défaut."""
    d = [v for k, v in VOIX.items() if k.rsplit(".", 1)[0] == cle and isinstance(v, (int, float))]
    return max(d) if d else defaut


def t_magie(scene, tribune):
    """Durée du numéro du Magicien, de la fin de la médaille d'or à la réaction de Jean-Mi : une coupe pour chacun de ceux qui sont sur
    scène (scene, lui compris) et pour Jean-Mi, puis une gerbe vers la tribune. Même calcul que tempsMagie (plateau.js), plus 6,8 s."""
    return 6.8 + max(5.2, 3.3 + sum(max(0.62, 1.15 - i * 0.14) for i in range(1, max(1, scene)))) + (2.0 if tribune else 0) + 1.35


def t_gag(genre, scene, tribune):
    """Ce que le gagnant fait de la coupe : durée de la fin de la médaille d'or à la réaction de Jean-Mi (6,8 s : l'arrivée de la coupe, 4,6 s, et une marge)."""
    if genre == "magie":
        return t_magie(scene, tribune)
    if genre == "pirate":
        return 6.8 + T_PIRATE[max(1, min(8, scene)) - 1]
    duree = T_NUMEROS.get(genre) or T_FETES.get(genre)
    return 6.8 + duree if duree else T_GAG_COUPE[genre]


def voix_tiree(cle, defaut, choix):
    """Remise des prix : le serveur tire lui-même la variante de la réplique (parmi celles qui ont une voix) et la note dans
    choix {cle: indice}, pour que la télé dise CELLE-LÀ ; on cale le minutage sur sa durée (avant : la plus longue des
    variantes, d'où des blancs, 21 décembre 2026). choix None (estimation de durée) : la plus longue."""
    if choix is None:
        return duree_voix(cle, defaut)
    d = [(int(k.rsplit(".", 1)[1]) - 1, v) for k, v in VOIX.items() if k.rsplit(".", 1)[0] == cle and isinstance(v, (int, float))]
    if not d:
        return defaut
    i, v = random.choice(d)
    choix[cle] = i
    return v


P_LANCER = {"coulisse": 0.5, "candidat": 0.35, "jeanmi": 0.15}   # le premier jette son tableau : où il atterrit
# La coupe, selon le gagnant (demande du propriétaire, 24 décembre 2026). Le Chat s'en moque : il la jette, avec les mêmes chances que
# le tableau (dans le public, sur un candidat au pied du podium, sur Jean-Mi). Le Chien, fair-play, la porte à la dernière place.
AVATAR_CHAT, AVATAR_CHIEN = 25, 26
# Le Clown jongle avec la coupe et OBJETS_CLOWN[…] ; le Magicien en sort une de son chapeau pour chacun (demande du propriétaire, 25 décembre 2026).
AVATAR_CLOWN, AVATAR_MAGICIEN = 27, 28
# Leurs numéros avec la coupe (demande du propriétaire, 25 et 26 décembre 2026) : un genre par avatar, dessinés dans NUMEROS (plateau.js).
NUMEROS = {29: "vampire", 30: "robot", 31: "pirate", 32: "astronaute", 33: "ninja", 34: "poule"}
# Durée de chacun, de la coupe brandie à l'instant où Jean-Mi réagit : les mêmes que dans plateau.js (vérifié par test_coupe.py). Le Pirate court
# autour de ceux qui sont sur scène : sa durée dépend de leur nombre (de 1 à 8 ; trajetPirate dans plateau.js).
T_NUMEROS = {"vampire": 10.45, "robot": 9.95, "astronaute": 9.1, "ninja": 3.7, "poule": 8.3}
T_PIRATE = (10.03, 10.03, 10.03, 10.32, 10.87, 11.05, 11.05, 11.05)
# Les fêtes de la victoire (demande du propriétaire, 26 décembre 2026 : « il y aura toujours quelque chose à la fin ») : un gagnant sans numéro à
# lui en a une au hasard, une chance sur quatre chacune, sauf s'il jette son tableau (cette scène-là suffit). Durées : comme T_NUMEROS.
T_FETES = {"triomphe": 9.5, "danse": 9.5, "paillettes": 7.6, "photo": 8.9}
T_APRES_GAG = {"astronaute": 1.6, "paillettes": 1.6}   # une fois sa réaction dite, Jean-Mi redresse sa moumoute, ou s'ébroue
SANS_TABLEAU = (AVATAR_CHAT, AVATAR_CHIEN, AVATAR_CLOWN, AVATAR_MAGICIEN) + tuple(NUMEROS)   # ils ont déjà leur scène avec la coupe : jamais le tableau en plus
# Trois au hasard, plus la ventouse (elle finit sur la moumoute) et le canard (sur la couronne) ; dessinés dans OBJETS (plateau.js).
OBJETS_CLOWN = ("poulet", "poireau", "poisson", "banane", "cactus", "reveil", "chaussette", "saucisson")
P_JETER = {"public": 0.5, "candidat": 0.35, "jeanmi": 0.15}
T_GAG_COUPE = {"jette": 9.6, "fairplay": 10.5, "jongle": 16.4}   # de la fin de la médaille d'or à l'instant où Jean-Mi réagit (coupe remise à 4,6 s, puis le gag)
T_LANCER = 5.5             # de la fin de la médaille d'or à l'impact du tableau (~4,7 s), plus une marge

T_ROULEMENT = 0.0          # remise des prix : le nom tombe DÈS la fin de l'annonce (demande du propriétaire : plus de tambour
                           # de 3 s, c'était un blanc) ; la télé joue un coup de cymbale en même temps
T_CLASSEMENT_PRIX = 6.0    # remise des prix : temps laissé pour lire le classement final (sans le son)
T_LIRE_CLASSEMENT = 3.0    # … et après la fin de « Voici le classement final » (voix_finie)


def t_lecture(texte):
    """Secondes (de jeu) de lecture de la question seule, avant l'apparition des propositions (voir T_LECTURE_MIN)."""
    n = len(texte or "")
    return round(min(T_LECTURE_MAX, T_LECTURE_MIN + max(0, n - LECTURE_BASE) / float(LECTURE_VITESSE)), 2)


def base_lettre(c):
    """Une lettre sans accent, en majuscule (même règle que baseLettre dans ecran.html et telephone.html)."""
    return "".join(x for x in unicodedata.normalize("NFD", c) if not unicodedata.combining(x)).upper()


def n_defis(n):
    """La règle du tiers (décision du propriétaire, 20 décembre 2026) : à n joueurs, Tous contre le roi se joue en
    max(1, n // 3) groupes (un roi + une équipe chacun) et Le Hold-up en autant de duels, tous en parallèle, chacun avec
    sa propre question sur les téléphones. 3 à 5 joueurs : 1 ; 6 à 8 : 2 ; 9 à 11 : 3 ; 20 : 6."""
    return max(1, n // TIERS)


def presentes(n):
    """Générique : nombre de candidats montrés un par un. Au-delà de PALIER_SALON (8), personne : ce serait trop long."""
    return n if n <= PALIER_SALON else 0


T_TETE = 1.1             # secondes par candidat (propriétaire, 24 décembre 2026 : « une seconde, puis tu passes au suivant »)


def plan_presentations(n):
    """Générique : les candidats défilent, un toutes les T_TETE secondes, pendant que Jean-Mi dit une ou deux blagues sur TOUT LE
    MONDE (« ouverture.presentation », jamais deux fois la même) ; après la dernière tête, plan large jusqu'à la fin de la
    blague. {"variantes": [...], "blagues": [début de chacune], "debuts": [début de chaque tête], "fin"} en secondes depuis le
    début du générique. Plus de PALIER_SALON joueurs : rien."""
    t0, p = 30.6, presentes(n)
    debuts = [round(t0 + i * T_TETE, 2) for i in range(p)]
    sac = [int(k.rsplit(".", 1)[1]) - 1 for k in VOIX if k.rsplit(".", 1)[0] == "ouverture.presentation"] or [0]
    random.shuffle(sac)
    t, variantes, blagues = t0, [], []
    while p and sac and len(variantes) < 2 and (not variantes or t + 2.5 < t0 + p * T_TETE):
        v = sac.pop()
        variantes.append(v)
        blagues.append(round(t, 2))
        t += (VOIX.get("ouverture.presentation.%d" % (v + 1)) or 4.5) + APRES_VOIX
    return {"variantes": variantes, "blagues": blagues, "debuts": debuts, "fin": round(max(t, t0 + p * T_TETE), 2)}


N_REGIE = max(1, sum(1 for k in VOIX if k.startswith("regie.annonce.")))       # sketchs de Clari-Minette


def plan_regie(v=0):
    """Questions lues : Jean-Mi présente Clari-Minette, en régie, qui trafique son micro (sketch v, voir repliques.js). Début de chaque
    réplique, en secondes depuis la fin des présentations (voir majRegie dans web/ecran.html)."""
    d = lambda cle, defaut: VOIX.get("regie.%s.%d" % (cle, v + 1)) or defaut
    p = {"tel": d("annonce", 8.5) + 0.3}
    p["bonsoir"] = p["tel"] + d("tel", 4.5) + 0.5
    p["coupe"] = p["bonsoir"] + d("bonsoir", 6.3) + 0.3
    p["muet"] = p["coupe"] + d("coupe", 3.5)
    p["oups"] = p["muet"] + (0.3 if v in REGIE_DEFORME else 1.9)     # micro coupé : il continue un moment sans qu'on l'entende
    p["fin"] = p["oups"] + d("oups", 2.4) + 0.5
    return dict({k: round(x, 2) for k, x in p.items()}, v=v)


REGIE_DEFORME = (2, 4)   # sketchs où sa voix est déformée au lieu d'être coupée


def duree_ouverture(n, lecture=False):
    """Durée du générique, calée sur les voix : entrée du présentateur (30,6 s), les candidats (T_TETE chacun, le temps d'une
    blague au moins), la régie si les questions sont lues, puis le programme et le lancement (voir majOuverture dans web/ecran.html)."""
    return 30.6 + (max(4.5, T_TETE * presentes(n)) if presentes(n) else 0) + (plan_regie()["fin"] if lecture else 0) + 9.9


# ───────────── Banques de questions ─────────────
def _texte(x, maxi=200):
    return isinstance(x, str) and 0 < len(x.strip()) <= maxi


def _valide(type_, q):
    if type_ in ("qui", "paillettes"):
        return _texte(q) or (isinstance(q, dict) and _texte(q.get("q")))
    if type_ == "tiroir":
        return _valide_tiroir(q)
    if type_ == "intrus":
        # L'Intrus : quatre propositions, AUCUNE question ; la raison est seulement écrite à la révélation (jamais dite).
        f = q.get("fausses") if isinstance(q, dict) else None
        return (isinstance(f, list) and len(f) == 3 and _texte(q.get("bonne"), 40) and all(_texte(x, 40) for x in f)
                and _texte(q.get("raison"), 160) and len({normaliser(x) for x in f + [q["bonne"]]}) == 4)
    if not isinstance(q, dict) or not _texte(q.get("q"), 300):
        return False
    if type_ in ("qcm", "intrus", "flou"):
        if type_ == "flou" and not q.get("image"):
            return False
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
    if type_ == "plusmoins":
        # {"q", "a", "b", "bonne": "a" ou "b", "info" (facultatif) : les deux valeurs, "theme"} ; deux propositions distinctes
        return (_texte(q.get("a"), 80) and _texte(q.get("b"), 80) and q.get("bonne") in ("a", "b")
                and normaliser(q["a"]) != normaliser(q["b"]) and (q.get("info") is None or _texte(q.get("info"), 200)))
    if type_ == "pesee":
        return isinstance(q.get("answer"), (int, float)) and not isinstance(q.get("answer"), bool)
    if type_ == "chrono":
        # 4 éléments distincts dans le bon ordre, et la date ou la valeur de chacun (même ordre)
        o, d = q.get("ordre"), q.get("detail")
        return (isinstance(o, list) and isinstance(d, list) and len(o) == len(d) == 4
                and all(_texte(x, 80) for x in o) and all(_texte(x, 80) for x in d)
                and len({normaliser(x) for x in o}) == 4)
    if type_ == "menteur":
        l = q.get("leurres")
        return _texte(q.get("vrai")) and isinstance(l, list) and len(l) >= 2 and all(_texte(x) for x in l)
    return False


# ── Le Tiroir à indices : format des entrées et comparaison tolérante des réponses tapées ──
def _valide_tiroir(q):
    """{"categorie", "reponse", "accepte": [autres formes], "indices": [4, du plus obscur au plus évident], "theme", "info"}."""
    if not isinstance(q, dict) or not _texte(q.get("categorie"), 120) or not _texte(q.get("reponse"), 60):
        return False
    acc, ind = q.get("accepte", []), q.get("indices")
    if not isinstance(acc, list) or not all(_texte(x, 60) for x in acc):
        return False
    if not isinstance(ind, list) or len(ind) != len(POINTS_TIROIR) or not all(_texte(x, 300) for x in ind):
        return False
    if any(k in q and not _texte(q[k], 300) for k in ("theme", "info")):
        return False
    return bool(forme_tiroir(q["reponse"]))


ARTICLES_TIROIR = {"le", "la", "les", "un", "une", "des", "du", "de"}


def forme_tiroir(s):
    """Forme comparable d'une réponse : sans majuscules, accents, ponctuation ni tirets, espaces réduits,
    sans article au début (« le », « l' », « des »… ; « saint » et « sainte » sont gardés)."""
    s = unicodedata.normalize("NFD", str(s).lower().replace("œ", "oe").replace("æ", "ae"))
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("’", "'").replace("ʼ", "'")
    s = re.sub(r"^\s*[ld]'\s*", "", s)                 # l'Everest, d'Artagnan
    mots = re.sub(r"[^a-z0-9]+", " ", s).split()
    if len(mots) > 1 and mots[0] in ARTICLES_TIROIR:
        mots = mots[1:]
    return " ".join(mots)


def levenshtein(a, b):
    prec = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cour = [i]
        for j, cb in enumerate(b, 1):
            cour.append(min(prec[j] + 1, cour[j - 1] + 1, prec[j - 1] + (ca != cb)))
        prec = cour
    return prec[-1]


def tiroir_juste(tape, q):
    """La réponse tapée correspond-elle à la réponse ou à l'une des formes acceptées ? Fautes de frappe tolérées :
    1 lettre d'écart à partir de 5 lettres, 2 à partir de 9 (comptées sur la forme attendue, espaces ignorés)."""
    t = forme_tiroir(tape).replace(" ", "")
    if not t:
        return False
    for forme in [q["reponse"]] + list(q.get("accepte") or []):
        f = forme_tiroir(forme).replace(" ", "")
        if not f:
            continue
        tolere = 2 if len(f) >= 9 else 1 if len(f) >= 5 else 0
        if abs(len(t) - len(f)) <= tolere and levenshtein(t, f) <= tolere:
            return True
    return False


# Ou l'autre ? : « Lequel de ces animaux… » n'a pas de sens quand on ne voit qu'une proposition ; « Les deux », « Aucun » non plus.
SANS_AUTRE = re.compile(r"\b(de|parmi) ces\b|\b(le|la|les)quel(le)?s? (est|sont|tombe|des|du)\b|ci-dessous|proposition", re.I)
REPONSE_SANS_AUTRE = re.compile(r"\b(les deux|aucune?|toutes les|tous les|l'autre|ni l'une?)\b", re.I)


def va_avec_autre(q):
    return not SANS_AUTRE.search(q["q"]) and not any(REPONSE_SANS_AUTRE.search(x) for x in [q["bonne"]] + q["fausses"])


def emprunter(type_, questions):
    """Les questions d'une banque partagée (« banque ») utilisables par cette manche (« tri » : la fonction qui choisit)."""
    tri = MANCHES[type_].get("tri")
    return [q for q in questions if globals()[tri](q)] if tri else questions


def charger_banques():
    banques = {}
    try:                                               # les autres thèmes de chaque question (voir familles)
        en_plus = json.loads((DOSSIER_QUESTIONS / "themes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("  ! themes.json illisible (%s) : chaque question garde son seul thème principal." % e)
        en_plus = {}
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
                if isinstance(q, dict) and (chemin.stem.endswith("_bible") or str(q.get("theme", "")).lower() == "bible"):
                    q["_bible"] = True                  # question sur la Bible (voir dans_la_bible)
                cle = identite(q)                       # même énoncé mais image différente = autre question
                if cle not in vus:
                    vus.add(cle)
                    ok.append(q)
                    plus = [f for f in en_plus.get(empreinte(q), ()) if f in NOMS_FAMILLES] if isinstance(q, dict) else None
                    if plus:
                        q["_plus"] = plus
        if len(ok) >= MANCHES[type_]["n"]:
            banques[type_] = ok
            print("  %-22s %4d questions" % (MANCHES[type_]["nom"], len(ok)))
        else:
            print("  ! Manche « %s » désactivée : pas assez de questions." % MANCHES[type_]["nom"])
    for type_, m in MANCHES.items():
        if m.get("banque") in banques:
            banques[type_] = emprunter(type_, banques[m["banque"]])
    if not banques:
        raise SystemExit("Aucune banque de questions utilisable dans le dossier « questions ».")
    return banques


# « Dans la Bible, … » devant une question biblique, pour qu'elle se comprenne hors contexte (demande du propriétaire :
# « Jusqu'à quel âge a vécu Moïse ? » ne dit pas de quoi on parle). Pas quand le thème choisi est la Bible, ni quand
# l'énoncé le dit déjà. La première lettre passe en minuscule seulement devant un mot courant (pas devant « Moïse »).
DEJA_BIBLIQUE = re.compile(r"bibl|testament|[ée]vangile|gen[èe]se|apocalypse", re.I)
MOTS_COURANTS = set("""quel quelle quels quelles qui que quoi qu combien comment où pourquoi quand lequel laquelle lesquels
    lesquelles selon dans de du des d le la les l un une à au aux en par pour sur avec sans chez après avant pendant depuis
    est ce cet cette ces son sa ses leur leurs il elle ils elles on y a ont était fut furent jusqu lors parmi sous
    entre vers contre comme si ne n s c tout toute tous toutes près environ loin devant derrière durant autour""".split())


def dans_la_bible(texte, brut, theme=None):
    if not (isinstance(brut, dict) and brut.get("_bible")) or not texte:
        return texte
    if str(theme or "").lower() == "bible" or DEJA_BIBLIQUE.search(texte):
        return texte
    premier = re.split(r"[\s'’\-]", texte, maxsplit=1)[0].lower()
    if premier in MOTS_COURANTS:
        texte = texte[0].lower() + texte[1:]
    return "Dans la Bible, " + texte


# ── Thèmes (21 décembre 2026, demande du propriétaire : « un bouton pour choisir les thèmes » sur l'accueil) ──
# Les banques ont des thèmes bruts hétérogènes (casse, accents, « Physique et maths », « cinéma »…). On les regroupe en
# FAMILLES montrées sur l'accueil, toutes cochées par défaut. Une famille décochée (config.json : `themes_off`) : aucune de
# ses questions n'est posée, dans aucune manche, et ses thèmes ne sont jamais proposés (QCM à la carte, Tous contre le roi).
# Correspondance insensible à la casse, aux accents et aux espaces (forme_theme). La Bible se reconnaît comme dans
# charger_banques (`_bible` : fichiers *_bible.json ou thème « Bible »). Sans thème (vf, pesee, menteur) ou thème inconnu :
# FAMILLE_DEFAUT. Nouveau thème brut dans une banque : l'ajouter ici (outils/test_themes.py vérifie qu'aucun n'est oublié).
FAMILLES = [
    ("Bible", ("bible", "histoire du christianisme")),
    ("Histoire", ("histoire", "mythologie et antiquité")),
    ("Géographie", ("géographie", "monuments et voyages", "francophonie")),
    ("Drapeaux", ("drapeaux",)),
    ("Sciences", ("sciences", "physique et maths", "corps humain", "espace et astronomie")),
    ("Nature et animaux", ("animaux", "nature", "nature et plantes")),
    ("Cinéma et séries", ("cinéma", "séries", "disney, pixar et films d'animation", "super-héros et fantasy")),
    ("Télé, BD et culture pop", ("télé et pub", "télévision / culture populaire", "bd, mangas et dessins animés",
                                "années 80 et 90")),
    ("Musique", ("musique", "chanson française")),
    ("Sport", ("sport",)),
    ("Jeux vidéo et jeux de société", ("jeux vidéo", "jeux de société et loisirs", "jeux et loisirs")),
    ("Célébrités", ("people et célébrités", "célébrités")),
    ("Cuisine", ("cuisine", "gastronomie", "cuisine et gastronomie")),
    ("Langue, littérature et arts", ("langue française", "littérature", "proverbes et expressions", "art et peinture",
                                    "contes et livres d'enfance")),
    ("Inventions et technologie", ("inventions", "internet et technologie", "autos, trains et avions")),
    ("Vie quotidienne et insolite", ("vie quotidienne", "insolite", "marques et objets du quotidien", "métiers",
                                     "fêtes et traditions")),
    ("Actualité", ("actualité",)),
]
FAMILLE_DEFAUT = "Culture générale"
NOMS_FAMILLES = [nom for nom, _ in FAMILLES] + [FAMILLE_DEFAUT]
SANS_THEMES = ("qui", "paillettes", "flou")        # « Qui dans le salon ? » parle des joueurs, pas d'un thème : jamais filtrée
OBLIGATOIRES = ("qcm", "pesee")   # première manche et finale : jamais retirées (voir Jeu.banques)


@functools.lru_cache(maxsize=4096)
def forme_theme(t):
    """« Géographie », « geographie », « GÉOGRAPHIE  » -> « geographie »."""
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())


_FAMILLE_DE = {forme_theme(brut): nom for nom, bruts in FAMILLES for brut in bruts}


def familles(q):
    """Toutes les familles de thèmes d'une question de banque, la principale d'abord. Demande du propriétaire (22 décembre
    2026) : « quand je décoche, je n'en veux nulle part ». Napoléon en « Célébrités » est donc aussi en « Histoire » ; une
    seule famille décochée suffit à écarter la question. Les autres familles (et la principale des questions sans thème)
    viennent de questions/themes.json : {empreinte: [familles]}, écrit par des agents, à compléter pour toute question neuve."""
    if not isinstance(q, dict):
        return [FAMILLE_DEFAUT]
    return list(_familles(q.get("theme"), bool(q.get("_bible")), tuple(q.get("_plus") or ())))


@functools.lru_cache(maxsize=4096)
def _familles(theme, bible, plus):
    if bible:
        tete = ["Bible"]
    elif theme:
        tete = [_FAMILLE_DE.get(forme_theme(theme), FAMILLE_DEFAUT)]
    else:
        tete = [] if plus else [FAMILLE_DEFAUT]
    return tete + [f for f in plus if f not in tete]


def famille(q):
    """La famille principale (pour ranger, pas pour filtrer : voir familles)."""
    return familles(q)[0]


@functools.lru_cache(maxsize=20000)
def _tournure(texte, entier):
    mots = re.findall(r"[a-z0-9]+", forme_theme.__wrapped__(texte))
    if not mots or entier:
        return " ".join(mots)
    if mots[0] in ("combien", "comment"):
        return mots[0]
    if mots[0] in ("quel", "quelle", "quels", "quelles") and mots[1:2] in (["est"], ["sont"], ["etait"], ["etaient"]):
        return "quel est"
    return " ".join(mots[:3 if mots[0] in ("en", "a", "de", "dans", "au", "sur", "du", "par", "avec", "pour", "chez", "selon") else 2])


def tournure(q):
    """Le « style » d'une question, pour ne pas en enchaîner deux pareilles : « En quelle année… », « Combien… », « Comment… »,
    « Un personnage… » (Tiroir). Énoncés tout faits (Plus ou moins, Chronologie : « Lequel est le plus haut ? ») : l'énoncé entier.
    "" : pas d'énoncé (L'Intrus)."""
    return _tournure(q.get("q") or q.get("categorie") or "", "ordre" in q or "b" in q) if isinstance(q, dict) else ""


def banques_distinctes(banques):
    """{banque: questions} sans les manches qui empruntent la banque d'une autre (carte, roi… = qcm)."""
    return {t: qs for t, qs in banques.items() if "banque" not in MANCHES.get(t, {})}


def compter_familles(banques):
    """[{nom, n}] : questions de chaque famille (une question compte dans chacune des siennes), toutes banques réunies (sauf « Qui dans le salon ? »), dans l'ordre
    de NOMS_FAMILLES ; une famille sans question n'est pas montrée. Aucune réponse là-dedans : c'est envoyé dans /api/etat à l'accueil."""
    n = dict.fromkeys(NOMS_FAMILLES, 0)
    for t, qs in banques_distinctes(banques).items():
        if t not in SANS_THEMES:
            for q in qs:
                for f in familles(q):
                    n[f] += 1
    return [{"nom": nom, "n": n[nom]} for nom in NOMS_FAMILLES if n[nom]]


def identite(q):
    """Ce qui distingue deux questions : l'énoncé, plus l'image quand il y en a une (les drapeaux ont tous le même énoncé),
    plus ce qui change quand l'énoncé revient souvent (les deux propositions de Plus ou moins, les éléments de la Chronologie)."""
    if isinstance(q, dict) and "q" not in q and "indices" in q:   # Tiroir à indices : la catégorie se répète, pas la réponse
        return q["categorie"] + "|" + q["reponse"]
    if isinstance(q, dict) and "q" not in q and "raison" in q:   # L'Intrus : pas d'énoncé, les quatre propositions
        return "intrus|" + "|".join(sorted([q["bonne"]] + list(q["fausses"])))
    if isinstance(q, dict) and "a" in q and "b" in q:      # Plus ou moins : « Lequel est le plus haut ? » revient souvent
        return q["q"] + "|" + "|".join(sorted([str(q["a"]), str(q["b"])]))
    return (q["q"] + ("|" + str(q["image"]) if isinstance(q, dict) and q.get("image") else "")
            + ("|" + "|".join(q["ordre"]) if isinstance(q, dict) and isinstance(q.get("ordre"), list) else ""))


def empreinte(q):
    return _empreinte(identite(q))


@functools.lru_cache(maxsize=20000)                    # recalculée pour toute la banque à chaque tirage
def _empreinte(texte):
    return hashlib.md5(texte.encode("utf-8")).hexdigest()[:10]


def deja_valide(d):
    """La mémoire des questions posées, relue du disque ou reçue de la télé : {banque: [empreintes]}, le reste est ignoré."""
    if not isinstance(d, dict):
        return {}
    return {t: [e for e in l[-DEJA_MAX:] if isinstance(e, str) and re.fullmatch(r"[0-9a-f]{10}", e)]
            for t, l in d.items() if t in MANCHES and isinstance(l, list)}


def pertes_pesee(lignes):
    """La Pesée : {joueur: points perdus}. Un tiers des joueurs perd (n_defis), les plus loin. La place donne un tarif
    (PESEE_TARIFS, à pas égaux), dont on perd la part manquée : tarif × (1 − précision). Le dernier perd toujours plus que
    l'avant-dernier. Sans réponse : le tarif du dernier en entier, et ces places de perdants sont prises d'abord.
    Ex æquo : la même perte ; s'ils sont trop nombreux, ils sont tous épargnés, sauf s'ils sont les seuls derniers."""
    k, (bas, haut) = n_defis(len(lignes)), PESEE_TARIFS
    tarifs = [haut] if k == 1 else [bas + (haut - bas) * i / (k - 1.0) for i in range(k)]
    muets = [l for l in lignes if l["ecart"] is None]
    avec = [l for l in lignes if l["ecart"] is not None]
    ecarts = sorted({l["ecart"] for l in avec}, reverse=True)
    reste, groupes = k - len(muets), []
    for e in ecarts[:-1]:                              # du plus loin au moins loin ; jamais le plus proche
        g = [l for l in avec if l["ecart"] == e]
        if len(g) > reste and (muets or groupes):
            break
        places = tarifs[max(0, reste - len(g)):reste]
        groupes.append((g, sum(places) / float(len(places))))
        reste -= len(g)
    perdu, avant = {l["id"]: haut for l in muets}, 0
    for g, tarif in reversed(groupes):
        avant = max(avant + PESEE_PAS, int(tarif * (1 - g[0]["precision"]) / PESEE_PAS + 0.5) * PESEE_PAS)
        perdu.update((l["id"], avant) for l in g)
    return perdu


def precision_pesee(ecart, brut):
    """La Pesée : 1 = exact, 0 = très loin, en ligne droite. Un nombre se juge en proportion (se tromper du double = 0) ;
    une date, à son ancienneté : 20 ans d'écart, c'est beaucoup pour 1998, peu pour 1173 (0 à la moitié de l'âge, 50 ans au moins)."""
    v = brut["answer"]
    if not brut.get("unit") and "année" in brut["q"]:
        echelle = max(50, (time.localtime().tm_year - v) / 2.0)
    else:
        echelle = abs(v) or 1
    return max(0.0, 1 - ecart / float(echelle))


ARTICLE_TETE = r"^(?:(?:Le|La|Les|Un|Une|Des|Du)\s+|L['’]\s*)"


def sans_article(s):
    """Pour comparer deux réponses du Menteur : « Le numbat » et « numbat » sont la même proposition."""
    s = str(s or "")
    return normaliser(re.sub(ARTICLE_TETE, "", s, count=1, flags=re.I) or s)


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
def stats_neuves():
    """Statistiques d'un joueur (prix spéciaux). t_cumul : temps de réponse cumulé (une question sans réponse compte
    son chrono entier) ; il départage les égalités de points dans classement()."""
    return {"bonnes": 0, "fausses": 0, "t_total": 0.0, "t_n": 0, "proche": 0, "loin": 0, "pieges": 0, "piege": 0,
            "muet": 0, "manche": 0, "t_cumul": 0.0}


class Jeu:
    def __init__(self, banques, memoire=True, deja=None):
        """deja : les questions déjà posées, gardées par le navigateur de la télé (jeu en ligne, voir deja_valide)."""
        self.verrou = threading.Lock()
        self.banques_toutes = banques  # toutes les questions ; self.banques = celles des thèmes cochés (propriété plus bas)
        self.memoire = memoire
        self.deja = deja_valide(deja)  # type -> empreintes des questions déjà posées (gardé d'une partie à l'autre)
        if memoire:
            try:
                self.deja = deja_valide(json.loads(FICHIER_DEJA.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                self.deja = {}
        self.config = dict(CONFIG_DEFAUT)
        if memoire:
            try:
                d = json.loads(FICHIER_CONFIG.read_text(encoding="utf-8"))
                if d.get("version") != 2:              # avant le 1er janvier 2027, « anecdotes » voulait dire « à voix haute »
                    d.pop("anecdotes", None)
                self.regler(d, sauver=False)
            except (OSError, ValueError, AttributeError):
                pass
        self.plan = self._plan()
        self.joueurs = {}              # id -> dict
        self.jetons = {}               # jeton secret -> id
        self.prochain_id = 1
        self.t_pause, self.decale = None, 0.0
        self._remise_a_zero()

    # ── Pause (menu ⚙ de la télé, 21 décembre 2026 : « si je dois aller aux toilettes ») ──
    # Tout le jeu (chronos, robots, révélations, remise des prix) suit cette horloge : en pause elle s'arrête, et à la reprise
    # elle repart d'où elle était (decale = temps passé en pause). Les écrans reçoivent la même heure (« maintenant »).
    def horloge(self):
        return (self.t_pause if self.t_pause is not None else time.time()) - self.decale

    def pause(self, oui):
        """POST /api/pause {"pause": true|false}. Rend une erreur ou None."""
        if oui and self.t_pause is None:
            if self.phase == "lobby":
                return "La partie n'a pas commencé."
            self._course_lacher_tous()                 # Paillettes : personne n'avance (ni ne se fait prendre) en revenant de pause
            self.t_pause = time.time()
        elif not oui and self.t_pause is not None:
            self.decale += time.time() - self.t_pause
            self.t_pause = None
        return None

    def _remise_a_zero(self):
        self.pause(False)
        self.n_ouverture = 0
        self.regies = getattr(self, "regies", [])      # gardés d'une partie à l'autre : sketchs de Clari-Minette déjà joués (voir lancer)
        self.ouverture = None          # générique : présentations calées sur les voix (plan_presentations)
        # lobby | ouverture | vote | intro | theme | annonce | ecrire | question | reveal | vedette | scores | intermede | prix | final
        self.phase = "lobby"
        self.annonce = None            # ce que le présentateur annonce avant de donner la main aux téléphones
        self.impose = False            # manche choisie par le présentateur (sans vote), et annoncée comme telle
        self.deja_vote = False         # les joueurs ont déjà voté pour une manche dans cette partie
        self.vedette = None            # meilleur score de la manche qui vient de finir
        self.intermede = None          # petite animation entre deux manches
        self.intermedes_faits = []
        # Le tableau (licorne ou chaton) offert à la dernière place : {"id", "image"}. Le joueur le garde en main jusqu'à la
        # fin (pupitre, podium) ; s'il finit premier, il le jette pour prendre la coupe (prix["lancer"]).
        self.cadeau = None
        self.regarde = 0               # pause : la n-ième fois qu'on regarde son tableau sur son téléphone (0 : personne en ce moment)
        self.regards = 0
        self.farce = None              # la farce de la question en cours : {"id", "genre", "ordre"?}
        self.farces_ou = set()         # les questions de la manche où il y en aura une
        self.farces_faites = []
        self.averti = None             # la première place trop en avance, prévenue par Jean-Mi au début de la manche : ses farces sont pour elle
        self.pouvoir = None            # le farceur : {"id", "cible", "manche" (None : pas encore commencée), "faites": [genres],
        #                                "pronos": {id: id}, "gagnants": [ids]}
        self.pouvoirs = 0              # combien dans la partie
        self.victimes = set()          # jamais deux fois la même
        self.prix = None               # remise des prix
        self.signalable = None         # la dernière question révélée, que les téléphones peuvent signaler {"type", "q", "par"}
        self.trophees = None           # prix spéciaux (un par joueur), montrés après le podium
        self.modes_vus = []            # Lettre par lettre : derniers modes de dévoilement tirés
        self.prets = set()             # joueurs qui ont touché « Continuer » pendant la pause entre deux manches
        self.themes_vus = set()        # familles de thèmes déjà sorties dans la manche en cours (voir _varier)
        self.derniers_themes = []      # familles des dernières questions de la partie, d'une manche à l'autre, la plus récente à la fin
        self.tournures = []            # leurs tournures (« En quelle année… »)
        self.anecdote = None           # celle de la révélation en cours (voir le bloc « Les anecdotes »)
        self.anecdotes_dues = []       # numéros des questions de la manche où en placer une
        self.anecdotes_manche = 0      # déjà données dans la manche
        self.anecdote_avant = False    # la dernière question révélée en avait une : pas deux de suite
        self.manche_avec = None        # la dernière manche où c'était possible en a eu une (None : pas encore de manche)
        self.anecdotes_vues, self.intros_vues = set(), set()   # dans la partie
        self.fin_base = self.fin_anecdote = 0.0
        self.theme = None              # thème choisi pour le QCM à la carte
        self.themes = None
        self.solo = None               # Chacun son thème : {"ordre", "tour", "choix": {id: thème}, "groupes"}
        self.decideur = None           # celui qui choisit le thème
        self.rois = []                 # Tous contre le roi : les n_defis(n) premières places au début de la manche (une seule de 3 à 5)
        self.duel = None               # Tous contre le roi : état de la question en cours, camp par camp
        self.duos = None               # En duo : les paires d'ids, figées au début de la manche
        self.holdup = None             # Le Hold-up en cours (braqueur, cible, question, réponses, verdict)
        self.holdup_apres = None       # Le Hold-up : indice de la manche après laquelle il tombe (tiré au lancement), ou None
        self.holdup_fait = False
        self.surprise = None           # la surprise en cours (voir _surprise_debut)
        self.surprise_apres = None     # la manche après laquelle la course tombera, tirée au lancement
        self.flou_apres = None         # … et l'image floue
        self.course = None             # Paillettes : la traversée en cours (voir _course_debut)
        self.heure_robot = None        # Paillettes : heure prévue de l'action du robot en train de jouer
        self.actions_robots = []       # robots : [heure prévue, id, action] à exécuter pendant la phase en cours
        self.debut = self.fin = 0.0
        self.t_choix = 0.0           # apparition des propositions (= debut, sauf pendant une question avec lecture)
        self.i_manche = -1
        self.type = None
        self.jouees = []
        self.i_q = 0
        self.q = None                  # question en cours (vue interne)
        self.saisie = None             # ce que les téléphones doivent saisir
        self.resultat = None
        self.vote = None
        self.vote_double = None         # index (dans plan) du seul vote où la voix du dernier compte double
        self.points_debut_manche = {}
        self.scene = []                # ids aux pupitres (soirée : les SUR_SCENE premiers, figés entre deux manches)
        self.vus_manche = set()        # Menteur : qui a déjà été tiré au sort dans la manche
        for j in self.joueurs.values():
            j.update(points=0, reponse=None, t_reponse=None, mensonge=None, gain=0, stats=stats_neuves())

    # ── réglages de la partie ──
    def _plan(self, tirage=False):
        """ESSAI : « python server.py --essai autre » commence la partie par cette manche, pour l'essayer tout de suite."""
        plan = self._plan_normal(tirage)
        return [ESSAI] + plan[1:] if ESSAI in MANCHES and ESSAI not in SURPRISES else plan     # la surprise : voir lancer

    def _plan_normal(self, tirage):
        if self.config["manches"] <= 1:
            return ["qcm"]
        milieu = ["vote"] * (self.config["manches"] - 2)
        if tirage and len(milieu) >= 2:                # au lancement : quelques manches imposées, jamais toutes
            milieu = ["impose" if random.random() < P_IMPOSE else "vote" for _ in milieu]
            if "vote" not in milieu:
                milieu[random.randrange(len(milieu))] = "vote"
        return ["qcm"] + milieu + ["pesee"]

    def _jouable(self, type_, numero=None):
        """Banque présente et assez de joueurs (« Qui dans le salon ? » : au moins 3 HUMAINS, robots non comptés).
        numero : numéro de la manche à choisir (1 = la première) ; certaines manches n'arrivent qu'en cours de partie."""
        m = MANCHES[type_]
        if numero is not None and numero < m.get("min_manche", 1):
            return False
        if m.get("pair") and len(self.joueurs) % 2:       # En duo : personne ne doit rester sans partenaire
            return False
        if len(self.joueurs) > m.get("max_joueurs", MAX_JOUEURS):   # Qui dans le salon ? : trop de noms à lire
            return False
        if sum(1 for j in self.joueurs.values() if not j["robot"]) < m.get("min_humains", 0):
            return False
        if type_ == "solo" and self._n_themes() <= max(2, len(self.joueurs)):     # thèmes décochés : il n'y en a plus assez pour tous
            return False
        return type_ in self.banques and max(2, len(self.joueurs)) >= m.get("min_joueurs", 2)

    def _t_intro(self, type_, impose=False, averti=False):
        """Présentation d'une manche : son annonce puis sa règle, dites en entier par le présentateur."""
        return ((duree_voix("farce.prevenir", 8) + 0.6 if averti else 0) + (duree_voix("impose", 5) + 0.6 if impose else 0) + (duree_voix("paillettes.surprise", 4) + 0.6 if type_ in SURPRISES else 0)
                + duree_voix("intro." + type_, 5)
                + (duree_voix("regle." + type_, MANCHES[type_].get("t_regle", 9)) if self.config.get("explications", True) else 0) + 3)

    def _t_annonce(self, cle):
        return duree_voix(cle, 6 if cle in ("annonce.ecrire", "annonce.voter", "paillettes.place", "flou.place") else 2.5) + 1.0

    def _t_vedette(self):
        return duree_voix("vedette", 7) + 1.5

    def _lancer_cadeau(self, ordre):
        """Le premier a le tableau : il le jette par-dessus l'épaule pour prendre la coupe. Où atterrit-il ? En coulisse
        (P_LANCER), sur la tête d'un candidat au pied du podium (s'il y en a un sur scène), ou sur Jean-Mi. None sinon."""
        c = self.cadeau
        if not c or not ordre or ordre[-1] != c["id"] or c["id"] not in self.joueurs:
            return None
        pied = [i for i in ordre[:-3] if i in self.scene and i in self.joueurs and self.joueurs[i]["avatar"] not in AVATARS_EPARGNES]
        return self._ou_ca_tombe(P_LANCER, pied)

    @staticmethod
    def _ou_ca_tombe(chances, pied):
        """Où atterrit ce que le gagnant jette. pied : ceux qui peuvent le recevoir sur la tête (aucun : jamais « candidat »)."""
        poids = {k: v for k, v in chances.items() if k != "candidat" or pied}
        issue = random.choices(list(poids), weights=list(poids.values()))[0]
        return {"issue": issue, "cible": random.choice(pied) if issue == "candidat" else None}

    def _gag_coupe(self, ordre, lancer=None):
        """Ce que le gagnant fait de la coupe (voir T_GAG_COUPE) : {genre, issue, cible} ; son numéro à lui, sinon une fête au hasard. None s'il
        jette son tableau (lancer) : cette scène-là suffit. issue = la fin de la clé de la réplique « coupe.<issue> »."""
        gagnant = self.joueurs.get(ordre[-1]) if ordre else None
        if ESSAI in ESSAIS_FETES:
            return {"genre": ESSAIS_FETES[ESSAI], "issue": ESSAIS_FETES[ESSAI], "cible": None}
        genre = {AVATAR_CHAT: "jette", AVATAR_CHIEN: "fairplay", AVATAR_CLOWN: "jongle", AVATAR_MAGICIEN: "magie", **NUMEROS}.get(gagnant["avatar"]) if gagnant else None
        if genre == "fairplay" and len(ordre) < 2:         # tout seul : personne à qui offrir la coupe
            genre = None
        if not genre and gagnant and not lancer:
            genre = random.choice(list(T_FETES))
        if genre == "magie" or genre in NUMEROS.values() or genre in T_FETES:
            return {"genre": genre, "issue": genre, "cible": None}
        if genre == "jongle":
            a, b, c = random.sample(OBJETS_CLOWN, 3)
            return {"genre": genre, "issue": genre, "cible": None, "objets": [a, "ventouse", b, "canard", c]}
        if genre == "fairplay":
            return {"genre": genre, "issue": "fairplay", "cible": ordre[0]}
        if genre == "jette":
            pied = [i for i in ordre[:-3] if i in self.scene and i in self.joueurs and self.joueurs[i]["avatar"] not in AVATARS_EPARGNES]
            return dict(self._ou_ca_tombe(P_JETER, pied), genre=genre)
        return None

    def _etapes_prix(self, ordre, voix=None, lancer=None, gag=None):
        """Remise des prix à suspense, du dernier au premier. Tout le monde attend devant le podium ; les places à partir
        de la 4e sont annoncées ensemble (« au pied du podium »), puis la 3e, la 2e et la 1re, une par une.
        Chaque étape : l'annonce de Jean-Mi, un roulement de tambour, puis le nom (révélé) et la réplique de la médaille.
        Pour finir, le classement complet avec les points. Rend (étapes, heure du classement, heure de fin).
        Au-delà de 6 joueurs, les places 4 et suivantes défilent en liste rapide (T_LISTE_PRIX par nom au-delà du 3e).
        voix : dict rempli des variantes tirées (voir voix_tiree), None pour une simple estimation."""
        n, t, etapes = len(ordre), voix_tiree("prix.debut", 6, voix) + APRES_VOIX, []
        groupes = ([ordre[:n - 3]] if n > 3 else []) + [[i] for i in ordre[max(0, n - 3):]]
        for ids in groupes:
            rangs = [n - ordre.index(i) for i in ids]
            pied = len(ids) > 1
            annonce = "prix.annonce.pied" if pied else "prix.annonce.%d" % rangs[0]
            medaille = "prix.pied.%d" % min(3, len(ids)) if pied else "prix.%d" % rangs[0]   # voix pour 2 et 3 seulement
            roulement = t + voix_tiree(annonce, 3, voix) + APRES_VOIX
            revele = roulement + T_ROULEMENT
            fin = revele + voix_tiree(medaille, 5, voix) + APRES_VOIX + max(0, len(ids) - 3) * T_LISTE_PRIX   # la liste rapide défile
            if rangs[0] == 1:
                coupe = voix_tiree("prix.coupe", 6, voix)        # (tirée dans tous les cas : la télé la dit)
                if gag:      # la coupe remise, puis ce que le gagnant en fait, puis la réaction de Jean-Mi
                    if gag["genre"] in ("jongle", "magie") or gag["genre"] in T_FETES or gag["genre"] in NUMEROS.values() and gag["genre"] != "ninja":
                        voix_tiree("numero." + gag["genre"], 0, voix)      # pendant le numéro : tirée, sans temps en plus
                    fin += t_gag(gag["genre"], len(self.scene), len(self.joueurs) > len(self.scene)) + T_APRES_GAG.get(gag["genre"], 0)
                    fin += voix_tiree("coupe." + gag["issue"], 5, voix) + APRES_VOIX
                    if gag["genre"] == "jette" and "prix.coupe" in (voix or {}) and "prix.coupe.1" in VOIX:
                        voix["prix.coupe"] = 0         # « … Ne la faites pas tomber. »
                elif lancer:   # le tableau jeté retombe ~4,7 s après la médaille d'or (départ de la coupe, calage, vol) et Jean-Mi
                             # réagit aussitôt, en se coupant la parole : sa réaction, puis le classement
                    fin += T_LANCER + voix_tiree("cadeau." + lancer["issue"], 4, voix) + APRES_VOIX
                else:        # après la médaille d'or, Jean-Mi apporte la coupe (marge : sa voix peut partir en retard ; la
                             # télé passe au classement dès la coupe finie, sans attendre cette heure-là)
                    fin += coupe + 1.0
            etapes.append({"ids": ids, "rangs": rangs, "debut": round(t, 2), "roulement": round(roulement, 2), "revele": round(revele, 2)})
            t = fin
        return etapes, round(t, 2), t + voix_tiree("prix.classement", 3, voix) + T_CLASSEMENT_PRIX

    def _t_prix(self, n):
        """Durée totale de la remise des prix pour n joueurs (pour l'estimation de la durée de partie)."""
        return [self._etapes_prix(list(range(n)), gag={"genre": "danse", "issue": "danse"})[2]]   # presque toujours une scène avec la coupe : une durée typique

    def regler(self, d, sauver=True):
        if self.phase_courante() != "lobby" and set(d) == {"explications"}:
            return self._regler_regles(bool(d["explications"]), sauver)
        if d.get("vitesse") == "tres_lente":           # ancien config.json
            d = dict(d, vitesse="lente")
        if d.get("vitesse", "normale") not in list(VITESSES):
            return "Réglage illisible."
        if self.phase_courante() != "lobby" and set(d) in ({"lecture"}, {"anecdotes"}, {"farces"}):   # à partir de la question suivante
            self.config = dict(self.config, **{k: bool(v) for k, v in d.items()})
            if "anecdotes" in d and self.phase in ("intro", "theme", "annonce", "ecrire", "question", "reveal"):
                self._prevoir_anecdotes(self.i_q)
            self._sauver_config(sauver)
            return None
        if self.phase_courante() != "lobby" and set(d) == {"vitesse"}:
            return self._regler_vitesse(d["vitesse"], sauver)
        if self.phase_courante() != "lobby":
            return "On ne change pas les règles en pleine émission !"
        try:
            m = int(d.get("manches", self.config["manches"]))
            if "questions" not in d and "rythme" in d:     # ancien config.json : un multiplicateur
                q = int(round(6 * float(d["rythme"])))
            else:
                q = int(d.get("questions", self.config["questions"]))
        except (TypeError, ValueError):
            return "Réglage illisible."
        off = d.get("themes_off", self.config.get("themes_off", []))
        if not isinstance(off, (list, tuple)):
            return "Réglage illisible."
        montrees = [f["nom"] for f in self._compte_familles()]
        off = [nom for nom in montrees if nom in {str(x) for x in off}]    # noms inconnus ignorés, ordre fixe
        if off and len(off) == len(montrees):
            return "Gardez au moins un thème."
        self.config = {"manches": max(1, min(MAXI_REGLAGE, m)), "questions": max(1, min(MAXI_REGLAGE, q)),
                       "explications": bool(d.get("explications", self.config.get("explications", True))),
                       "themes_off": off, "vitesse": d.get("vitesse", self.config.get("vitesse", "normale")),
                       "lecture": bool(d.get("lecture", self.config.get("lecture", False))),
                       "farces": bool(d.get("farces", self.config.get("farces", True))),
                       "anecdotes": bool(d.get("anecdotes", self.config.get("anecdotes", True)))}
        self.plan = self._plan()
        self._sauver_config(sauver)
        return None

    def _regler_regles(self, lire, sauver=True):
        """« Jean-Mi lit les règles » : change aussi en cours de partie (menu ⚙ de la télé), comme la vitesse. Pendant la présentation
        d'une manche : décoché, elle se termine sans la règle (la télé coupe la voix et envoie voix_finie) ; recoché, on
        laisse de nouveau le temps de la lire."""
        if lire == bool(self.config.get("explications", True)):
            return None
        self.config = dict(self.config, explications=lire)
        if self.phase == "intro":
            vote = self.vote if self.vote and self.vote.get("choisi") == self.type else None
            fin = ((vote or {}).get("t_intro") or self.debut) + self._t_intro(self.type, self.impose, bool(self.averti)) / _ACC
            self.fin = max(self.fin, fin) if lire else min(self.fin, max(fin, self.horloge() + APRES_VOIX / _ACC))
        self._sauver_config(sauver)
        return None

    def _lit(self):
        """Les questions sont-elles lues à voix haute (réglage « lecture », et les sons sont là) ?"""
        return bool(self.config.get("lecture")) and bool(LUES)

    def _lue(self, texte):
        """(empreinte, durée) de la voix qui lit cette question, ou None."""
        k = empreinte_lue(texte) if self._lit() and self.type in LISIBLES else None
        return (k, LUES[k]) if k in LUES else None

    def _t_question(self, texte):
        """Secondes pendant lesquelles la question est seule à l'écran : le temps de la lire, à voix haute ou non."""
        if self.q.get("lue"):
            return self.q["lue"][1] + APRES_LUE
        return t_lecture(texte) if self.type in LECTURE else 0.0

    def _t_lire(self):
        """Secondes ajoutées pour lire les résultats (voir VITESSES)."""
        return VITESSES.get(self.config.get("vitesse"), 0)

    def _regler_vitesse(self, vitesse, sauver=True):
        """La vitesse changée en pleine partie (menu ⚙) : la révélation à l'écran s'allonge ou raccourcit tout de suite."""
        avant = self._t_lire()
        self.config = dict(self.config, vitesse=vitesse)
        if self.phase == "reveal" and self.anecdote:   # une anecdote commencée va au bout
            self.fin_base += (self._t_lire() - avant) / _ACC
            self.fin = max(self.fin_base, self.fin_anecdote)
        elif self.phase in ("reveal", "holdup_verdict"):
            self.fin += (self._t_lire() - avant) / _ACC
        if self._t_lire() != avant and self.phase in ("intro", "theme", "annonce", "ecrire", "question", "reveal"):
            self._prevoir_anecdotes(self.i_q)
        self._sauver_config(sauver)
        return None

    # ── Les anecdotes ──
    # Une manche où c'est possible en prévoit 0, 1 ou 2 (_prevoir_anecdotes), à des places tirées au sort. Quand vient leur tour, _varier
    # préfère, parmi les questions qu'il aurait pu poser (fraîches, thème et tournure variés), une de celles qui en ont une ;
    # s'il n'y en a pas, ce sera pour la question suivante. Le reste du temps il évite ces questions, pour ne pas les gâcher.
    def _anecdotes_max(self):
        """Combien par manche, au plus : 0 si la case « Anecdotes » est décochée."""
        return ANECDOTES_MAX.get(self.config.get("vitesse"), 0) if self.config.get("anecdotes", True) else 0

    def _prevoir_anecdotes(self, depuis=0):
        """Choisit les questions de la manche (à partir de `depuis`) qui auront une anecdote. depuis > 0 : la vitesse vient de changer."""
        self.anecdotes_dues = []
        maxi = self._anecdotes_max() - self.anecdotes_manche
        if maxi <= 0 or not self._type_a_anecdotes(self.type):
            return
        if ESSAI == "anecdote":
            self.anecdotes_dues = [depuis]
            return
        plus = random.random() < P_ANECDOTE[None if depuis else self.manche_avec]
        if not depuis:
            self.manche_avec = False                   # jusqu'à preuve du contraire (_montrer_anecdote)
        n = plus if ANECDOTES_MAX[self.config["vitesse"]] == 1 else min(maxi, 1 + plus)
        places = range(depuis + (1 if self.anecdote_avant else 0), self.n_questions())
        while n:
            choix = [c for c in itertools.combinations(places, n) if all(b - a > 1 for a, b in zip(c, c[1:]))]
            if choix:
                self.anecdotes_dues = list(random.choice(choix))
                return
            n -= 1

    def _type_a_anecdotes(self, type_):
        """Cette manche a-t-elle des questions avec anecdote ? (compté une fois par réglage des thèmes)"""
        if type_ in SANS_ANECDOTE:
            return False
        cache = self.__dict__.setdefault("_avec_anecdotes", {})
        cle = (type_, tuple(self.config.get("themes_off") or ()))
        if cle not in cache:
            cache[cle] = any(q.get("q") in ANECDOTES for q in self.banques.get(type_, []))
        return cache[cle]

    def _anecdote_due(self):
        return (bool(self.anecdotes_dues) and self.i_q >= self.anecdotes_dues[0] and not self.anecdote_avant
                and self.anecdotes_manche < self._anecdotes_max())

    def _anecdote_de(self, q):
        """L'anecdote de cette question, ou None : aucune, déjà donnée (ici, ou avec l'autre question qui la partage, dans une partie
        d'avant), ou sa tournure d'introduction a déjà servi dans la partie."""
        a = ANECDOTES.get(q.get("q")) if isinstance(q, dict) else None
        if not a or a["id"] in self.anecdotes_vues or a["intro"] is not None and a["intro"] in self.intros_vues:
            return None
        autres = [_empreinte(t) for t in a["questions"] if t != q["q"]]
        return None if any(e in l for e in autres for l in self.deja.values()) else a

    def _viser_anecdote(self, choix, toutes, due):
        """choix : les questions que _varier peut poser. Celles à anecdote si c'est le moment, sinon les autres (tant qu'il y en a)."""
        if not self._anecdotes_max():
            return choix
        if due:
            avec = [q for q in choix if self._anecdote_de(q)]
            if not avec and ESSAI == "anecdote":       # à l'essai : tant pis pour la variété
                avec = [q for q in toutes if self._anecdote_de(q)]
            if avec:
                return avec
        return [q for q in choix if q.get("q") not in ANECDOTES] or choix

    def _montrer_anecdote(self):
        """À la révélation (après _phase) : montre l'anecdote de la question et laisse le temps de l'écouter ou de la lire."""
        a = self.q.get("anecdote")
        if not self._anecdotes_max():                  # passé en « rapide », ou case décochée, pendant la question
            a = None
        self.anecdote_avant = bool(a)
        if not a:
            return
        self.anecdotes_manche += 1
        self.manche_avec = True
        self.anecdotes_vues.add(a["id"])
        if a["intro"] is not None:
            self.intros_vues.add(a["intro"])
            if len(self.intros_vues) >= len({x["intro"] for x in ANECDOTES.values()} - {None}):
                self.intros_vues = {a["intro"]}        # toutes servies : on repart, sans répéter la dernière
        d = SONS_ANECDOTES.get(str(a["id"])) if self.config.get("lecture") else None
        jm, cm = (d.get("jm") or 0, d.get("cm") or 0) if isinstance(d, dict) else (0, 0)
        voix = bool(cm and (jm or not a["jeanmi"]))
        self.anecdote = {"id": a["id"], "jeanmi": a["jeanmi"], "clari": a["clari"], "voix": voix,
                         "jm": jm if voix and a["jeanmi"] else 0, "cm": cm if voix else 0}
        depart = T_AUTRE_VERDICT if self.type == "autre" else 0      # Jean-Mi réagit après le verdict
        if voix:
            t = depart + T_REPLIQUE_REVEAL + self._t_voix_anecdote() + T_APRES_ANECDOTE
        else:
            if self.type == "menteur":                 # d'abord lire qui a inventé quoi
                depart = T_LIRE_MENSONGE * len(self.resultat["options"])
            t = depart + T_BANDEAU_ANECDOTE + 1 + len(a["jeanmi"] + a["clari"]) / VITESSE_BANDEAU
        self.fin_base, self.fin_anecdote = self.fin, self.debut + t / _ACC
        self.fin = max(self.fin_base, self.fin_anecdote)

    def _t_voix_anecdote(self):
        """De la fin de la réaction de Jean-Mi à la fin de l'anecdote, en secondes."""
        a = self.anecdote
        return T_AVANT_ANECDOTE + (a["jm"] + T_ENTRE_ANECDOTE if a["jm"] else 0) + a["cm"]

    def _sauver_config(self, sauver=True):
        if sauver and self.memoire:
            try:
                FICHIER_CONFIG.write_text(json.dumps(dict(self.config, version=2)), encoding="utf-8")
            except OSError:
                pass

    def phase_courante(self):
        return getattr(self, "phase", "lobby")

    @property
    def banques(self):
        """Les banques sans les questions des familles décochées (config « themes_off »), recalculées seulement quand le
        réglage change. Pour ne jamais casser une partie : une banque qui garde moins de MANCHES[type]["n"] questions
        (le seuil de charger_banques) est retirée, sa manche n'est donc plus jouable (_jouable, vote, manche imposée) ;
        sauf le QCM Éclair et La Pesée (OBLIGATOIRES : première manche et finale), qui se contentent alors du thème
        principal des questions, et si c'est encore trop peu gardent toute leur banque
        (le filtre est ignoré pour elles seules). Les manches qui empruntent la banque du QCM (carte, roi, lettres, duo)
        suivent le QCM filtré, et disparaissent si le QCM a dû ignorer le filtre (le choix de thème montrerait sinon des
        thèmes décochés)."""
        off = frozenset(getattr(self, "config", {}).get("themes_off") or ())
        cache = self.__dict__.get("_banques_filtrees")
        if cache and cache[0] == off:
            return cache[1]
        res, ignore = self.banques_toutes, set()
        if off:
            res = {}
            for t, qs in banques_distinctes(self.banques_toutes).items():
                gardees = qs if t in SANS_THEMES else [q for q in qs if off.isdisjoint(familles(q))]
                if t in OBLIGATOIRES and len(gardees) < MANCHES[t]["n"]:       # « Actualité » seule : ses questions touchent
                    gardees = [q for q in qs if famille(q) not in off]         # presque toutes un autre thème aussi
                if len(gardees) >= MANCHES[t]["n"]:
                    res[t] = gardees
                elif t in OBLIGATOIRES:
                    res[t] = qs
                    ignore.add(t)
            for t, m in MANCHES.items():
                if m.get("banque") in res and m["banque"] not in ignore and t in self.banques_toutes:
                    res[t] = emprunter(t, res[m["banque"]])
        self._banques_filtrees = (off, res)
        self._filtre_ignore = ignore
        return res

    def _compte_familles(self):
        if "_familles" not in self.__dict__:
            self._familles = compter_familles(self.banques_toutes)
        return self._familles

    def bilan_themes(self):
        """Pour la fenêtre « Thèmes » de l'accueil : les familles (avec leur nombre de questions), les manches retirées
        faute de questions, et les manches obligatoires qui ont dû ignorer le filtre."""
        banques = self.banques
        retirees = [MANCHES[t]["nom"] for t in MANCHES if t in self.banques_toutes and t not in banques]
        return {"familles": self._compte_familles(), "retirees": retirees,
                "ignorees": [MANCHES[t]["nom"] for t in OBLIGATOIRES if t in self._filtre_ignore]}

    def _n(self, type_):
        n = min(self.config["questions"], MANCHES[type_].get("n_max", MAXI_REGLAGE))
        n = min(n, len(self.banques.get(type_, [])) or n)
        return min(n, N_MAX) if N_MAX > 0 else n

    def _secondes_manche(self, type_):
        """Durée d'une manche si chaque chrono va au bout : présentation, questions, révélations, classement."""
        m = MANCHES[type_]
        # + 0,6 s par question et 1 s par manche : le délai des écrans, qui sondent le serveur toutes les 400 ms.
        par_q = m["t"] + m.get("t_ecrire", 0) + m["t_reveal"] + self._t_lire() + self._t_annonce(type_ + ".place" if type_ in SURPRISES else "annonce.question") + 0.8
        par_q += T_LUE_MOYENNE if self._lit() and type_ in LISIBLES and type_ != "menteur" else self._lecture_moyenne(m.get("banque", type_)) if type_ in LECTURE else 0
        if type_ == "menteur":
            par_q += self._t_annonce("annonce.ecrire") + self._t_annonce("annonce.voter") - self._t_annonce("annonce.question") + 0.4
        s = self._t_intro(type_) + self._t_vedette() + T_SCORES + 1.5 + self._n(type_) * par_q
        if type_ == "solo":
            s += T_THEME_SOLO_PREMIER - T_THEME_SOLO + max(2, len(self.joueurs)) * (T_THEME_SOLO + T_SOLO_POSE) + duree_voix("theme.soloFin", 3)
        return s + (T_THEME if type_ in ("carte", "roi") else 0)

    def _lecture_moyenne(self, banque):
        """Temps de lecture moyen (T_LECTURE) des questions d'une banque, calculé une fois (minutes_estimees est appelé à
        chaque sondage)."""
        cache = self.__dict__.setdefault("_lectures", {})
        cle = (banque, tuple(self.config.get("themes_off") or ()))    # le filtre des thèmes change les questions
        if cle not in cache:
            qs = [q for q in self.banques.get(banque, []) if isinstance(q, dict)]
            cache[cle] = sum(t_lecture(q.get("q", "")) for q in qs) / len(qs) if qs else T_LECTURE_MIN
        return cache[cle]

    def minutes_estimees(self):
        """(mini, maxi) en minutes, chronos complets : selon que le salon vote pour les manches courtes ou longues."""
        votables = sorted(self._secondes_manche(t) for t in VOTABLES if self._jouable(t)) or [self._secondes_manche("qcm")]
        nv = self.config["manches"] - 2
        nj = max(2, len(self.joueurs))
        fixe = duree_ouverture(nj, self._lit()) + self._secondes_manche("qcm") + self._secondes_manche("pesee") - T_SCORES + self._t_prix(nj)[-1] + 8 + 8 * (nj if nj <= PALIER_SALON else TROPHEES_MAX_GRAND)
        fixe += nv * (T_VOTE + T_RESULTAT_VOTE)         # le vote, puis son résultat avant la présentation
        fixe += (nv + 1) * (P_INTERMEDE * 12 + 8)       # les intermèdes, en moyenne, et la pause « Continuer »
        fixe += T_HOLDUP_ESTIME + self._t_lire() + self._lecture_moyenne("qcm") if self.config["manches"] >= 4 and nj >= 3 else 0   # Le Hold-up
        for t, p in ((("paillettes", P_SURPRISE), ("flou", P_FLOU)) if self.config["manches"] >= 2 else ()):     # les surprises, en moyenne
            if t in self.banques:
                fixe += p * (self._secondes_manche(t) - self._t_vedette() - T_SCORES)
        court = sum(votables[i % len(votables)] for i in range(nv))
        long_ = sum(votables[-1 - i % len(votables)] for i in range(nv)) + nv * T_TIRAGE   # au pire, égalité à chaque vote
        return int(round((fixe + court) / 60.0)), int(round((fixe + long_) / 60.0))

    # ── joueurs ──
    def _avatar_libre(self, voulu, jid=None):
        """(avatar, couleur, accepté). Un avatar déjà pris est refusé tant qu'il en reste de libres ; ensuite les avatars se
        répètent, avec une autre couleur : jamais deux joueurs avec le même avatar ET la même couleur."""
        autres = [j for j in self.joueurs.values() if j["id"] != jid]
        pris = {j["avatar"] for j in autres}
        try:
            voulu = int(voulu)
        except (TypeError, ValueError):
            voulu = None
        tous_pris = len(pris) >= N_AVATARS
        ok = voulu in range(N_AVATARS) and (voulu not in pris or tous_pris)
        if ok:
            a = voulu
        elif not tous_pris:
            a = next(x for x in range(N_AVATARS) if x not in pris)
        else:                                          # le moins utilisé
            a = min(range(N_AVATARS), key=lambda x: (sum(j["avatar"] == x for j in autres), x))
        paires = {(j["avatar"], j["couleur"]) for j in autres}
        usage = lambda c: sum(j["couleur"] == c for j in autres)
        libres = [c for c in COULEURS if (a, c) not in paires]
        # la couleur de l'avatar si personne ne l'a, sinon la moins utilisée (à égalité : dans l'ordre de COULEURS)
        propre = COULEURS[a % len(COULEURS)]
        couleur = propre if propre in libres and not usage(propre) else min(libres, key=lambda c: (usage(c), COULEURS.index(c)))
        return a, couleur, ok or voulu is None

    def rejoindre(self, nom, jeton, avatar=None):
        if jeton in self.jetons:                       # retour d'un joueur connu
            j = self.joueurs[self.jetons[jeton]]
            if str(nom).strip():
                nom = self._nom_unique(nom, j["id"])
                if nom != j["nom"] and self.phase != "lobby":
                    return None, "On ne change pas de nom en pleine émission !"
                j["nom"] = nom
            if avatar is not None and avatar != j["avatar"]:
                if self.phase != "lobby":
                    return None, "On ne change pas de tête en pleine émission !"
                a, c, ok = self._avatar_libre(avatar, j["id"])
                if not ok:
                    return None, "Cet avatar est déjà pris."
                j["avatar"], j["couleur"] = a, c
            return jeton, None
        if not str(nom).strip():
            return None, "Donnez un prénom."
        if len(self.joueurs) >= MAX_JOUEURS:
            return None, "La partie est complète (%d joueurs)." % MAX_JOUEURS
        jid = self._nouveau_joueur(nom, avatar)
        jeton = secrets.token_urlsafe(12)
        self.jetons[jeton] = jid
        return jeton, None

    def _nouveau_joueur(self, nom, avatar=None, robot=None):
        """robot : None pour un humain, sinon le niveau du robot (« nul », « moyen », « fort »)."""
        jid = self.prochain_id
        self.prochain_id += 1
        a, c, _ = self._avatar_libre(avatar)
        self.joueurs[jid] = {"id": jid, "nom": self._nom_unique(nom, jid), "couleur": c, "avatar": a, "points": 0,
                             "reponse": None, "t_reponse": None, "mensonge": None, "gain": 0, "robot": robot,
                             "stats": stats_neuves()}
        return jid

    def ajouter_robot(self, niveau):
        """Accueil de la télé : un robot de plus (il n'a pas de téléphone, c'est le serveur qui le fait jouer). Rend (id, erreur)."""
        if self.phase != "lobby":
            return None, "On n'ajoute pas de robot en pleine émission !"
        if niveau not in ROBOTS:
            return None, "Niveau de robot inconnu."
        if len(self.joueurs) >= MAX_JOUEURS:
            return None, "La partie est complète (%d joueurs)." % MAX_JOUEURS
        if sum(1 for j in self.joueurs.values() if j["robot"]) >= MAX_ROBOTS:
            return None, "Pas plus de %d robots." % MAX_ROBOTS
        pris = {j["nom"].lower() for j in self.joueurs.values()}
        libres = [n for n in NOMS_ROBOTS if n.lower() not in pris]
        return self._nouveau_joueur(random.choice(libres or NOMS_ROBOTS), robot=niveau), None

    def retirer_robot(self, jid):
        if self.phase != "lobby":
            return "On ne retire personne en pleine émission !"
        try:
            jid = int(jid)
        except (TypeError, ValueError):
            return "Robot inconnu."
        if jid not in self.joueurs or not self.joueurs[jid]["robot"]:
            return "Robot inconnu."
        self.retirer(jid)
        return None

    def api_robot(self, d):
        """POST /api/robot : {"action": "ajouter", "niveau": …} ou {"action": "retirer", "id": …}. Rend (erreur, extra)."""
        if d.get("action") == "ajouter":
            jid, err = self.ajouter_robot(d.get("niveau"))
            return err, ({"id": jid} if jid else {})
        if d.get("action") == "retirer":
            return self.retirer_robot(d.get("id")), {}
        return "Action inconnue.", {}

    def _nom_unique(self, nom, jid):
        nom = " ".join(str(nom).split())[:14] or "Joueur"
        autres = {j["nom"].lower() for j in self.joueurs.values() if j["id"] != jid}
        base, n = nom, 2
        while nom.lower() in autres:
            nom = "%s %d" % (base[:12], n)
            n += 1
        return nom

    def retirer(self, jid):
        """POST /api/retirer {"id": …} (la télé seulement) : à l'accueil, ou pendant la pause entre deux manches si quelqu'un s'en va.
        Jamais pendant une manche : duos, votes et réponses en cours comptent sur lui. Rend une erreur ou None."""
        if self.phase not in ("lobby", "pause"):
            return "On retire un joueur entre deux manches, pas pendant."
        try:
            jid = int(jid)
        except (TypeError, ValueError):
            return "Joueur inconnu."
        if jid not in self.joueurs:
            return None                                # déjà parti (double clic)
        if self.phase == "pause":
            restent = [j for i, j in self.joueurs.items() if i != jid]
            if len(restent) < 2:
                return "Il faut rester au moins 2 joueurs pour continuer."
            if all(j["robot"] for j in restent):
                return "Il ne resterait que des robots !"
        del self.joueurs[jid]
        self.jetons = {t: i for t, i in self.jetons.items() if i != jid}
        self.prets.discard(jid)                        # tous les autres sont prêts : avancer() enchaîne
        if self.phase == "pause":
            self._maj_scene()                          # soirée : le suivant du classement prend le pupitre libre
        return None

    def classement(self):
        """Du premier au dernier. À égalité de points : le plus rapide sur l'ensemble de la partie (temps cumulé)."""
        return [j["id"] for j in sorted(self.joueurs.values(),
                                         key=lambda j: (-j["points"], round(j["stats"].get("t_cumul", 0.0), 3), j["id"]))]

    def grand(self):
        """La soirée (plus de PALIER_SALON joueurs) : chacun pour soi, scène + tribune, affichages résumés."""
        return len(self.joueurs) > PALIER_SALON

    def _maj_scene(self, par_id=False):
        """Qui est aux pupitres. Salon : tout le monde, dans l'ordre d'arrivée. Soirée : les SUR_SCENE premiers du
        classement, figés jusqu'à la mise à jour suivante (début de partie, fin de manche, remise des prix).
        par_id : dans l'ordre d'arrivée et non du classement (la file d'attente du podium ne doit rien révéler)."""
        if not self.grand():
            self.scene = sorted(self.joueurs)
            return
        haut = self.classement()[:SUR_SCENE]
        self.scene = sorted(haut) if par_id else haut

    # ── déroulé ──
    def _phase(self, nom, duree, lecture=0.0):
        """lecture : secondes pendant lesquelles la question est seule (T_LECTURE) ; la saisie, le chrono et les robots
        partent de t_choix = debut + lecture, et la phase dure lecture + duree."""
        self.phase = nom
        self.debut = self.horloge()
        self.t_choix = self.debut + lecture / _ACC
        self.fin = self.t_choix + duree / _ACC
        self._planifier_robots()

    def lancer(self, regies=None):
        """regies : les sketchs de Clari-Minette déjà vus sur cette télé (localStorage « quiz_regie »), du plus ancien au plus récent."""
        if self.phase not in ("lobby", "final"):
            return "La partie est déjà en cours."
        if len(self.joueurs) < 2 and not (self.joueurs and (ESSAI in ESSAIS_PODIUM or ESSAI in ESSAIS_FETES)):
            return "Il faut au moins 2 joueurs."
        self._remise_a_zero()
        self.plan = self._plan(tirage=True)
        self.holdup_apres = self._tirer_holdup()
        self.surprise_apres = self._tirer_surprise("paillettes", P_SURPRISE)
        self.flou_apres = self._tirer_surprise("flou", P_FLOU, self.surprise_apres)
        # Une seule fois par partie (au hasard parmi les votes), la voix de la dernière place compte double
        votes = [i for i, c in enumerate(self.plan) if c == "vote"]
        self.vote_double = random.choice(votes) if votes else None
        self.n_ouverture = len(self.joueurs)
        self._maj_scene()
        self.ouverture = plan_presentations(self.n_ouverture)
        if self._lit():
            if not self.regies and isinstance(regies, list):
                self.regies = [v for v in regies[-20:] if type(v) is int and 0 <= v < N_REGIE]
            # jamais le même sketch tant qu'il en reste
            vus = self.regies[-(N_REGIE - 1):] if N_REGIE > 1 else []
            self.regies.append(random.choice([v for v in range(N_REGIE) if v not in vus]))
            self.ouverture["regie"] = plan_regie(self.regies[-1])
        self._phase("ouverture", self.ouverture["fin"] + self.ouverture.get("regie", {}).get("fin", 0) + 9.9)   # 9,9 : le programme et le lancement (voir duree_ouverture)
        if ESSAI in ESSAIS_PODIUM or ESSAI in ESSAIS_FETES:
            return self._essai_podium(ESSAIS_PODIUM.get(ESSAI))
        if ESSAI in SURPRISES:                         # droit à la surprise, puis la partie continue ; jamais compté
            self.i_manche, self.type, self.surprise_apres, self.flou_apres = 0, self.plan[0], None, None
            self.jouees.append(self.type)
            return self._surprise_debut(ESSAI)
        if ESSAI not in ("anecdote", "tableau", "farces", "farceur"):
            stats.partie_debut(self, EN_LIGNE, _ACC)
        return None

    def _essai_podium(self, avatar):
        """« --essai podium-chat » (ou -chien, -clown… : voir ESSAIS_PODIUM) : droit à la remise des prix, gagnée par ce personnage (à défaut, le premier inscrit le
        devient). Pour regarder la scène de la coupe sans jouer une partie ; jamais compté dans les statistiques."""
        gagnant = next((j for j in self.joueurs.values() if j["avatar"] == avatar), None)
        if not gagnant:                                # une fête (avatar None) : le premier inscrit gagne, avec la tête qu'il a choisie
            gagnant = min(self.joueurs.values(), key=lambda j: j["id"])
            if avatar is not None:
                gagnant["avatar"] = avatar
        for j in self.joueurs.values():
            j["points"] = 10000 if j is gagnant else random.randrange(5, 90) * 100
        self.i_manche = len(self.plan) - 1
        self._maj_scene()
        ordre = list(reversed(self.classement()))
        self._maj_scene(par_id=True)
        self._annoncer_prix(ordre)
        return None

    def passer(self):
        """Bouton « Passer » de l'écran télé : abrège le générique ou la présentation d'une manche."""
        if self.phase in ("ouverture", "intro"):
            self.fin = self.horloge()
        elif self.phase == "pause":                    # bouton « Continuer » de la télé : on n'attend plus les téléphones
            self._manche_suivante()

    def voix_finie(self, phase, debut):
        """La télé : Jean-Mi a fini la réplique de l'écran « phase » commencé à « debut » ; on passe à la suite sans attendre."""
        try:
            debut = float(debut)
        except (TypeError, ValueError):
            return
        if phase != self.phase or self.t_pause is not None or abs(debut - self.debut) > 1e-3:
            return
        if phase == "reveal":
            if self.type == "autre":                   # la réaction vient après le verdict, jamais avant
                if self.horloge() < (self.resultat or {}).get("t_verdict", 0):
                    return
                mini = T_AUTRE_VERDICT + 3.0
            elif self.type == "pesee":                 # la Pesée : seulement après le verdict (la télé n'envoie que lui)
                if self.horloge() < (self.resultat or {}).get("t_verdict", 0):
                    return
                mini = T_VERDICT + 1.5                 # le temps de lire les gains
            else:
                mini = T_REVEAL_MIN_LIRE.get(self.type, T_REVEAL_MIN)
                if self.type == "menteur":             # qui a inventé quoi, qui est tombé dedans : selon le nombre de lignes
                    mini += T_LIRE_MENSONGE * len((self.resultat or {}).get("options") or ())
        elif phase == "holdup_verdict":                # la réplique du verdict, jamais avant le verdict lui-même
            if self.horloge() < ((self.holdup or {}).get("t_verdict") or 1e18):
                return
            mini = T_HOLDUP_SUSPENSE + 1.5
        elif phase == "prix":                          # « Voici le classement final » dit : encore de quoi le lire
            # (la télé ne l'envoie qu'après cette phrase-là ; sans 3D, elle y arrive bien avant l'heure prévue : la scène de la coupe ne se voit pas)
            if not self.prix or self.horloge() < self.debut + self.prix["etapes"][-1]["revele"] / _ACC:
                return
            self.fin = min(self.fin, self.horloge() + T_LIRE_CLASSEMENT / _ACC)
            return
        elif phase in MINI_VOIX:
            mini = MINI_VOIX[phase]
        else:
            return
        plus = self._t_lire() if phase in ("reveal", "holdup_verdict") else 0
        t = self.horloge()
        fin = max(t + (T_REVEAL_APRES + plus) / _ACC, self.debut + (mini + plus) / _ACC)
        if phase == "reveal" and self.anecdote:        # la télé n'envoie voix_finie qu'après la dernière voix de l'anecdote
            if self.anecdote["voix"]:
                if t < self.debut + ((T_AUTRE_VERDICT if self.type == "autre" else 0) + self._t_voix_anecdote()) / _ACC:
                    return                             # trop tôt : elle ne peut pas être finie, on ne la coupe pas
                fin = self.debut + (mini + plus) / _ACC      # on a eu le temps de lire pendant les voix : pas de blanc en plus
                self.fin_anecdote = min(self.fin_anecdote, t + T_APRES_ANECDOTE / _ACC)
            self.fin_base = min(self.fin_base, fin)
            self.fin = max(self.fin_base, self.fin_anecdote)
            return
        self.fin = min(self.fin, fin)

    def finir_manche(self):
        """Menu de l'écran télé : arrête la manche en cours (la question affichée ne compte pas) et montre le classement."""
        if self.phase in ("theme", "annonce", "ecrire", "question", "reveal"):
            self._fin_manche()

    def retour_lobby(self):
        stats.abandon(self)                            # rien si la partie était finie (ou pas commencée)
        self._remise_a_zero()
        self.plan = self._plan()

    def finale(self):
        return self.i_manche >= len(self.plan) - 1

    def _fin_manche(self):
        """La manche est finie : gros plan sur son meilleur score, puis le classement (ou la remise des prix)."""
        stats.manche_fin(self)
        if self.surprise:
            return self._surprise_fin()
        gains = {j["id"]: j["points"] - self.points_debut_manche.get(j["id"], 0) for j in self.joueurs.values()}
        for j in self.joueurs.values():
            j["stats"]["manche"] = max(j["stats"]["manche"], gains[j["id"]])
        meilleur = max(gains.values()) if gains else 0
        if meilleur <= 0:
            self.vedette = None
            return self._apres_vedette()
        ids = [i for i in self.classement() if gains[i] == meilleur]
        self.vedette = {"id": ids[0], "gain": meilleur, "ex_aequo": ids[1:]}
        self._phase("vedette", self._t_vedette())

    def _apres_vedette(self):
        if self.finale():
            return self._remise_des_prix()
        if self._farceur_actif():
            self._prono_points()
        self._phase("scores", T_SCORES)
        self._maj_scene()                              # soirée : les SUR_SCENE premiers montent sur scène

    def _remise_des_prix(self):
        stats.partie_fin(self)
        ordre = list(reversed(self.classement()))      # du dernier au premier
        self._maj_scene(par_id=True)                   # soirée : les 6 premiers sur scène, dans un ordre qui ne révèle rien
        self._annoncer_prix(ordre)

    def _annoncer_prix(self, ordre):
        voix = {}
        lancer = self._lancer_cadeau(ordre)
        gag = self._gag_coupe(ordre, lancer)
        if gag and gag["genre"] == "fairplay" and ordre[0] not in self.scene:   # soirée : la dernière place monte sur scène pour la recevoir
            self.scene = sorted(self.scene + [ordre[0]])
        etapes, classement, fin = self._etapes_prix(ordre, voix, lancer, gag)
        revele = {i: x["revele"] for x in etapes for i in x["ids"]}
        # debuts[i] : secondes (temps de jeu) avant que ordre[i] soit révélé (les téléphones attendent jusque-là)
        # voix : {réplique: indice de la variante} que la télé doit dire (le minutage est calé dessus)
        self.prix = {"ordre": ordre, "etapes": etapes, "classement": classement, "debuts": [revele[i] for i in ordre], "voix": voix,
                     "lancer": lancer, "gag": gag}
        self._phase("prix", fin)

    def _prix_speciaux(self):
        """Après le podium : un prix rigolo par joueur, d'après ce qu'il a fait pendant la partie (jamais le même tirage)."""
        js = list(self.joueurs.values())
        st = lambda j: j["stats"]
        moy = lambda j: st(j)["t_total"] / st(j)["t_n"] if st(j)["t_n"] >= 2 else None
        s1 = lambda n, mot: "%d %s%s" % (n, mot, "s" if n > 1 else "")
        # clé -> (valeur à maximiser ou None si le joueur n'est pas concerné, texte du détail)
        regles = {
            "eclair": (lambda j: None if moy(j) is None else -moy(j), lambda j: ("%.1f s de moyenne pour répondre" % moy(j)).replace(".", ",")),
            "tortue": (lambda j: moy(j), lambda j: ("%.1f s de moyenne pour répondre" % moy(j)).replace(".", ",")),
            "cerveau": (lambda j: st(j)["bonnes"] or None, lambda j: s1(st(j)["bonnes"], "bonne") + " réponse" + ("s" if st(j)["bonnes"] > 1 else "")),
            "boulette": (lambda j: st(j)["fausses"] or None, lambda j: s1(st(j)["fausses"], "erreur")),
            "pifometre": (lambda j: st(j)["loin"] or None, lambda j: "%d fois le plus loin de la bonne valeur" % st(j)["loin"]),
            "lynx": (lambda j: st(j)["proche"] or None, lambda j: "%d fois le plus près de la bonne valeur" % st(j)["proche"]),
            "baratin": (lambda j: st(j)["pieges"] or None, lambda j: s1(st(j)["pieges"], "victime") + " de ses mensonges"),
            "poire": (lambda j: st(j)["piege"] or None, lambda j: "%d fois dans le panneau" % st(j)["piege"]),
            "distrait": (lambda j: st(j)["muet"] or None, lambda j: s1(st(j)["muet"], "question") + " sans réponse"),
            "sprint": (lambda j: st(j)["manche"] or None, lambda j: "%d points en une seule manche" % st(j)["manche"]),
            "casse": (lambda j: st(j).get("braquage") or None, lambda j: "%d points dérobés en un seul braquage" % st(j)["braquage"]),
        }
        titres, libres, liste = dict(TROPHEES + CONSOLATIONS), list(js), []
        ordre = [c for c, _ in TROPHEES]
        random.shuffle(ordre)
        for cle in ordre:
            valeur, detail = regles[cle]
            # Le prix dit « le plus… du salon » : il ne va qu'au vrai premier de TOUS les joueurs, s'il n'a pas déjà un prix.
            notes = [(valeur(j), j) for j in js if valeur(j) is not None]
            if not notes:
                continue
            maxi = max(n for n, _ in notes)
            gagnants = [j for n, j in notes if n == maxi and j in libres]
            if not gagnants:
                continue
            j = random.choice(gagnants)
            libres.remove(j)
            liste.append({"id": j["id"], "cle": cle, "titre": titres[cle], "detail": detail(j)})
        if self.grand():
            # Soirée : seulement les prix mérités, et pas trop (8 s chacun) ; pas de lots de consolation.
            liste = liste[:TROPHEES_MAX_GRAND]
        else:
            lots = [c for c, _ in CONSOLATIONS]
            random.shuffle(lots)
            for j, cle in zip(libres, lots):            # jamais deux fois le même lot (le second passait en silence)
                liste.append({"id": j["id"], "cle": cle, "titre": titres[cle], "detail": ""})
        random.shuffle(liste)
        # Rythmé par Jean-Mi (21 décembre 2026 : « dès qu'il a fini, bim, on passe au suivant ») : variantes tirées par le
        # serveur (voix_tiree), chaque prix commence APRES_VOIX après la fin de la réplique du précédent.
        voix = {}
        t = [voix_tiree("trophees.debut", 6, voix) + APRES_VOIX]
        for x in liste:
            t.append(t[-1] + voix_tiree("trophee." + x["cle"], 6, voix) + APRES_VOIX)
        self.trophees = {"liste": liste, "debuts": t[:-1], "voix": voix}
        self._phase("trophees", t[-1] + 1)

    def _apres_scores(self):
        """De temps en temps, une petite animation avant la manche suivante : jamais deux fois la même dans une partie."""
        if ESSAI == "tableau" and not self.cadeau:     # pour l'essayer : le tableau dès la fin de la première manche
            jid = next((i for i in reversed(self.classement()) if self.joueurs[i]["avatar"] not in SANS_TABLEAU and not self.joueurs[i]["robot"]), None)
            if jid is not None:
                genre = random.choice(["licorne", "chaton"])
                self.intermedes_faits.append(genre)
                self.cadeau = {"id": jid, "image": genre + ".svg"}
                self.intermede = dict(self.cadeau, genre=genre)
                return self._phase("intermede", duree_voix("intermede." + genre, 9) + 2)
        if self._holdup_possible():                    # Le Hold-up remplace l'intermède quand il tombe à cet endroit
            return self._holdup_annonce()
        if self.i_manche == self.surprise_apres and not self.finale():
            self.surprise_apres = None
            return self._surprise_debut("paillettes")
        if self.i_manche == self.flou_apres and not self.finale():
            self.flou_apres = None
            return self._surprise_debut("flou")
        c = self.classement()
        pts = lambda i: self.joueurs[i]["points"]
        possibles = []
        if len(c) >= 2 and pts(c[0]) > pts(c[1]) and "premier" not in self.intermedes_faits:
            possibles.append(("premier", c[0], None))
        # Le Chat, le Chien, le Clown et le Magicien ne reçoivent jamais le tableau, même derniers : s'ils gagnent, ils ont déjà
        # leur scène avec la coupe (_gag_coupe), et l'un des deux seulement.
        if len(c) >= 2 and pts(c[-1]) < pts(c[-2]) and self.joueurs[c[-1]]["avatar"] not in SANS_TABLEAU \
                and not {"licorne", "chaton"} & set(self.intermedes_faits):
            genre = random.choice(["licorne", "chaton"])
            if (WEB / "images" / (genre + ".svg")).is_file():
                possibles.append((genre, c[-1], genre + ".svg"))
        if self.intermedes_faits.count("blague") < 2:
            possibles.append(("blague", None, None))
        genre, jid, image = random.choice(possibles) if possibles and random.random() <= P_INTERMEDE else (None, None, None)
        if not image and self._farceur_possible() and (ESSAI == "farceur" or random.random() < P_FARCEUR):
            return self._farceur_debut()
        if not genre:
            return self._pause()
        self.intermedes_faits.append(genre)
        self.intermede = {"genre": genre, "id": jid, "image": image}
        if image:
            self.cadeau = {"id": jid, "image": image}
        self._phase("intermede", duree_voix("blague" if genre == "blague" else "intermede." + genre, 9) + 2)

    # ── Le pouvoir de farceur ──
    def _farceur(self):
        """Au hasard dans la moitié du bas du classement (à 6 : les places 4, 5 et 6), jamais un robot. L'id, ou None."""
        c = self.classement()
        c = [i for i in c[len(c) - len(c) // 2:] if not self.joueurs[i]["robot"] and self._cibles(i)]
        return random.choice(c) if c else None

    def _cibles(self, jid):
        return [i for i in self.classement() if i != jid and i not in self.victimes and not self.joueurs[i]["robot"]]

    def _manches_a_farces(self, dispo):
        return [t for t in dispo if t in FARCES]

    def _farceur_possible(self):
        """La manche SUIVANTE doit pouvoir porter des farces, et ne pas être la finale : le pouvoir ne reste jamais en attente."""
        i = self.i_manche + 1
        if not self.config.get("farces", True) or self.pouvoirs >= FARCEUR_MAX or i >= len(self.plan) - 1:
            return False
        if self._farceur() is None:
            return False
        case = self.plan[i]
        if case not in ("vote", "impose"):
            return case in FARCES and case in self.banques
        return len(self._manches_a_farces(self._dispo(i, case == "impose"))) >= (2 if case == "vote" else 1)

    def _farceur_debut(self):
        self.pouvoirs += 1
        self.pouvoir = {"id": self._farceur(), "cible": None, "manche": None, "faites": [], "pronos": {}, "gagnants": []}
        self.intermede = {"genre": "farceur", "id": None, "image": None}     # sans l'id : la télé ne dit pas qui
        self._phase("intermede", duree_voix("intermede.farceur", 8) + 2)

    def _farceur_part(self):
        """La pause est finie. Rien de choisi, ou la victime est partie : au hasard. Le farceur est parti : plus de pouvoir."""
        p = self.pouvoir
        if p and p["manche"] is not None:              # celui de la manche d'avant : terminé
            p = self.pouvoir = None
        if not p:
            return
        cibles = self._cibles(p["id"]) if p["id"] in self.joueurs and self.config.get("farces", True) else []
        if not cibles:
            self.pouvoir = None
            return
        if p["cible"] not in cibles:
            p["cible"] = random.choice(cibles)
        p["manche"] = self.i_manche + 1
        self.victimes.add(p["cible"])
        p["pronos"][p["id"]] = p["id"]                 # le farceur parie d'office sur lui-même

    def _prono_points(self):
        """La manche du farceur est finie : BONUS_PRONO à qui a désigné le meilleur score, soi-même compris (le farceur, toujours
        lui-même) ; à égalité, tous les meilleurs comptent."""
        p = self.pouvoir
        gains = {i: j["points"] - self.points_debut_manche.get(i, 0) for i, j in self.joueurs.items()}
        for jid, choix in p["pronos"].items():
            if jid in self.joueurs and choix in gains and gains[choix] > 0 and gains[choix] == max(gains.values()):
                p["gagnants"].append(jid)
        for jid in p["gagnants"]:
            self.joueurs[jid]["points"] += BONUS_PRONO

    def _farceur_actif(self):
        return bool(self.pouvoir) and self.pouvoir["manche"] == self.i_manche and not self.surprise

    # Les surprises (la course Un, deux, trois… Paillettes ! et l'image floue) : un happening entre deux manches, pas une manche. Elles
    # empruntent les phases d'une manche (intro → annonce → question → reveal), puis on passe à la pause, sans meilleur score ni classement.
    def _tirer_surprise(self, type_="paillettes", chance=P_SURPRISE, prise=None):
        """Au lancement : l'indice de la manche après laquelle elle tombera, ou None (le plus souvent). Jamais là où tombe le Hold-up,
        ni l'autre surprise (prise)."""
        ou = [i for i in range(len(self.plan) - 1) if i not in (self.holdup_apres, prise)]
        return random.choice(ou) if ou and self._jouable(type_) and random.random() < chance else None

    def _surprise_debut(self, type_="paillettes"):
        garde = ("type", "i_q", "q", "saisie", "resultat", "theme", "themes", "themes_vus", "duel", "rois", "vus_manche", "duos", "solo", "impose", "vote")
        self.intermede = None
        self.surprise = {k: getattr(self, k) for k in garde}     # la manche qui vient de finir, rendue telle quelle après la surprise
        self.vote = None
        self._intro(type_)
        self.jouees.pop()

    def _surprise_fin(self):
        for k, v in self.surprise.items():
            setattr(self, k, v)
        self.surprise = self.course = None
        self._pause()

    def _pause(self):
        """Entre deux manches, rien n'avance tout seul : ce sont les joueurs qui touchent « Continuer » sur leur téléphone."""
        self.regarde = 0
        self.prets = {j["id"] for j in self.joueurs.values() if j["robot"]}     # les robots sont toujours prêts
        for j in self.joueurs.values():
            j.update(reponse="pret" if j["robot"] else None, t_reponse=None)
        self._phase("pause", 24 * 3600)

    def _dispo(self, i, impose=False):
        """Les manches que l'on peut voter (ou que Jean-Mi peut imposer) à l'indice i du plan."""
        jouables = [t for t in (IMPOSABLES if impose else VOTABLES) if self._jouable(t, i + 1)]
        # tout a déjà été joué (partie longue) : on rejoue, mais pas la manche qui vient de finir
        return [t for t in jouables if t not in self.jouees] or [t for t in jouables if t != self.type] or jouables

    def _manche_suivante(self):
        self._farceur_part()
        self.i_manche += 1
        self.intermede = None
        if self.i_manche >= len(self.plan):
            return self._remise_des_prix()
        case = self.plan[self.i_manche]
        if case not in ("vote", "impose"):
            if case not in self.banques:               # banque absente : on passe à la suite
                return self._manche_suivante()
            return self._intro(case)
        dispo = self._dispo(self.i_manche, case == "impose")
        if self._farceur_actif():                      # seulement des manches où les farces existent
            dispo = self._manches_a_farces(dispo) or dispo
        if not dispo:
            return self._manche_suivante()
        if len(dispo) == 1:
            return self._intro(dispo[0])
        if case == "impose":                           # le présentateur décide, sans vote
            return self._intro(random.choice(dispo), impose=True)
        candidats = random.sample(dispo, min(3, len(dispo)))
        # la voix du dernier compte double à un seul vote de la partie (tiré au lancement), et seulement à partir de
        # 3 joueurs (à deux, cela déciderait de tout)
        double = len(self.joueurs) >= 3 and self.i_manche == self.vote_double
        self.vote = {"candidats": candidats, "voix": {}, "choisi": None, "comptes": None, "double": double}
        # la règle de chaque manche est aussi affichée sur le téléphone, sous son nom
        self.saisie = {"type": "choix", "options": [{"id": t, "texte": MANCHES[t]["nom"], "sous": self._regle(t)}
                                                    for t in candidats]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("vote", T_VOTE)

    def _fin_vote(self):
        v = self.vote
        dernier = self.classement()[-1] if self.joueurs else None
        comptes = {t: 0 for t in v["candidats"]}
        for jid, t in v["voix"].items():
            comptes[t] += 2 if jid == dernier and v.get("double") else 1
        maxi = max(comptes.values())
        v["comptes"] = comptes
        ex_aequo = [t for t, n in comptes.items() if n == maxi]
        v["egalite"] = ex_aequo if len(ex_aequo) > 1 else None   # l'écran télé anime alors un tirage au sort
        v["choisi"] = random.choice(ex_aequo)
        v["dernier"] = dernier
        v["double_pour"] = v["voix"].get(dernier) if v.get("double") else None   # la télé l'écrit (sinon « 5 voix à 4 »)
        stats.vote(self)
        self.deja_vote = True
        self._intro(v["choisi"])

    def _intro(self, type_, impose=False):
        self.type = type_
        # « Pas de vote cette fois » n'a de sens que si on a déjà voté (propriétaire, 22 décembre 2026) : avant le premier vote,
        # la manche choisie par Jean-Mi est présentée comme les autres.
        self.impose = impose and self.deja_vote
        if impose:
            self.vote = None
        self.jouees.append(type_)
        self.i_q = 0
        self.q = self.saisie = self.resultat = None
        self.theme = self.themes = None
        self.themes_vus = set()
        self.duel = None
        # Tous contre le roi : les k = n_defis(n) premières places au début de la manche (à égalité : classement()) forment
        # le camp des rois jusqu'au bout de la manche ; tous les autres font équipe.
        self.rois = self.classement()[:n_defis(len(self.joueurs))] if type_ == "roi" else []
        self.vus_manche = set()
        self.duos = self._duo_former() if type_ == "duo" else None
        self.solo = None
        self.points_debut_manche = {j["id"]: j["points"] for j in self.joueurs.values()}
        # Après un vote, l'écran montre d'abord le résultat (et le tirage au sort s'il y a égalité).
        vote = self.vote if self.vote and self.vote.get("choisi") == type_ else None
        tirage = T_TIRAGE if vote and vote.get("egalite") else 0
        self.anecdotes_manche = 0
        self._prevoir_anecdotes()
        n = self.n_questions()
        if self._farceur_actif():
            self.farces_ou = {i for i in range(n) if random.random() < FARCEUR_CHANCE} or {random.randrange(n)}
        else:
            self.farces_ou = set(range(n)) if ESSAI == "farces" else set(random.sample(range(n), min(n, random.randint(1, 2))))
        self.averti = self._trop_en_avance()
        self._phase("intro", self._t_intro(type_, self.impose, bool(self.averti)) + (T_RESULTAT_VOTE + tirage if vote else 0))
        if vote:
            vote["t_intro"] = self.debut + (T_RESULTAT_VOTE + 0.3 + tirage) / _ACC   # heure à laquelle la manche est présentée
        stats.manche_debut(self, impose)

    def n_questions(self):
        return self._n(self.type)

    def mult(self):
        """Les points montent régulièrement de manche en manche : ×1 à la première, ×2 à la finale."""
        n = len(self.plan)
        if n < 2 or self.i_manche <= 0:
            return 1
        return round(1 + (MULT_FINALE - 1) * min(self.i_manche, n - 1) / (n - 1.0), 1)

    def _annoncer(self, genre=None):
        """Avant chaque question, le présentateur prévient : personne ne doit être surpris par le changement d'écran."""
        if genre is None:
            genre = "ecrire" if self.type == "menteur" else "question"
        cle = "annonce." + genre
        if genre in ("ecrire", "voter") and self.i_q > 0:      # la consigne complète n'est dite qu'à la première question
            cle += "Court"
        if genre == "question":
            n = self.n_questions()
            cle = "annonce.premiere" if self.i_q == 0 else "annonce.derniere" if self.i_q == n - 1 else cle
        if self.type in SURPRISES:                     # la course : tout le monde se place ; l'image floue : on regarde la télé
            cle = self.type + ".place"
        self.annonce = {"genre": genre, "cle": cle}
        self._phase("annonce", self._t_annonce(cle))

    def _par_theme(self):
        groupes = {}
        for q in self.banques.get("qcm", []):
            t = " ".join(str(q.get("theme", "")).split())
            t = t[:1].upper() + t[1:]
            if t:
                groupes.setdefault(t, []).append(q)
        return {t: qs for t, qs in groupes.items() if len(qs) >= MIN_PAR_THEME}

    def _choix_theme(self):
        """QCM à la carte : le dernier du classement choisit parmi 6 thèmes tirés au sort.
        Tous contre le roi : c'est le roi qui choisit (seul contre tous, c'est sa compensation)."""
        groupes = self._par_theme()
        if len(groupes) < 2:
            return self._annoncer()
        self.themes = random.sample(sorted(groupes), min(6, len(groupes)))
        self.decideur = self.rois[0] if self.type == "roi" and self.rois else self.classement()[-1]
        self.saisie = {"type": "choix", "pour": self.decideur,
                       "options": [{"id": k, "texte": t} for k, t in enumerate(self.themes)]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("theme", T_THEME)

    # ── Chacun son thème ──
    # Chacun son tour, de la dernière place à la première (ordre figé), on prend un thème : un thème pris ne l'est qu'une fois. Chaque
    # tour est une phase « theme » neuve, avec son chrono ; personne n'a choisi à temps : au hasard. Ensuite, à chaque question, chacun a
    # LA SIENNE (self.q["solo"][id]) : son téléphone la reçoit à la place de la question commune, la télé ne montre que qui a répondu.
    def _n_themes(self):
        """Combien de thèmes peuvent être proposés (compté une fois par réglage des thèmes)."""
        cache = self.__dict__.setdefault("_nb_themes", {})
        cle = tuple(self.config.get("themes_off") or ())
        if cle not in cache:
            cache[cle] = len(self._par_theme())
        return cache[cle]

    def _solo_debut(self):
        groupes, n = self._par_theme(), len(self.joueurs)
        longs = {t: qs for t, qs in groupes.items() if len(qs) >= self.n_questions()}      # de quoi ne jamais se répéter
        groupes = longs if len(longs) > n else groupes
        self.themes = random.sample(sorted(groupes), min(len(groupes), max(THEMES_SOLO_MIN, n + THEMES_EN_PLUS)))
        self.solo = {"ordre": self.classement()[::-1], "tour": 0, "choix": {}, "groupes": groupes}
        self._solo_tour()

    def _solo_libres(self):
        return [k for k, t in enumerate(self.themes) if t not in self.solo["choix"].values()]

    def _solo_tour(self):
        self.decideur = self.solo["ordre"][self.solo["tour"]]
        self.saisie = {"type": "choix", "pour": self.decideur, "options": [{"id": k, "texte": self.themes[k]} for k in self._solo_libres()]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("theme", T_THEME_SOLO if self.solo["tour"] else T_THEME_SOLO_PREMIER)

    def _solo_choisir(self, k):
        """Le joueur dont c'est le tour prend le thème k ; l'écran le montre un instant."""
        s = self.solo
        s["choix"][self.decideur] = self.themes[k]
        if self.decideur in self.joueurs:
            self.joueurs[self.decideur]["reponse"] = self.themes[k]
        fini = s["tour"] + 1 >= len(s["ordre"])
        self.fin = self.horloge() + (duree_voix("theme.soloFin", 3) + APRES_VOIX if fini else T_SOLO_POSE) / _ACC

    def _solo_avancer(self):
        """Fin d'un tour (temps écoulé, ou choix montré assez longtemps)."""
        s = self.solo
        if self.decideur not in s["choix"]:
            return self._solo_choisir(random.choice(self._solo_libres()))
        s["tour"] += 1
        if s["tour"] < len(s["ordre"]):
            self._solo_tour()
        else:
            self._annoncer()

    def _solo_question(self):
        """Une question par joueur, dans son thème, et un seul chrono : on laisse à tous le temps de lire la plus longue."""
        s, siennes = self.solo, {}
        for jid in self.joueurs:
            if jid not in s["choix"]:                  # arrivé en cours de manche : un thème encore libre
                s["choix"][jid] = random.choice([self.themes[k] for k in self._solo_libres()] or self.themes)
            theme = s["choix"][jid]
            brut = self._varier(self._fraiches("qcm", s["groupes"][theme]), True)
            self._marquer("qcm", brut)
            textes = [brut["bonne"]] + list(brut["fausses"])
            ordre = list(range(len(textes)))
            random.shuffle(ordre)
            siennes[jid] = {"texte": dans_la_bible(brut["q"], brut, theme), "image": brut.get("image"), "brut": brut, "theme": theme, "empreinte": empreinte(brut),
                            "options": [{"id": k, "texte": textes[i]} for k, i in enumerate(ordre)], "bonne": ordre.index(0)}
        self.saisie = {"type": "choix", "options": []}
        self.q = {"texte": "Chacun sa question !", "unite": "", "brut": {}, "image": None, "solo": siennes}
        self._phase("question", MANCHES["solo"]["t"], max(t_lecture(x["texte"]) for x in siennes.values()))

    def _question_de(self, jid):
        """La question à laquelle ce joueur répond : la sienne (Chacun son thème), sinon celle de tout le monde. {} : arrivé entre deux."""
        return self.q["solo"].get(jid, {}) if "solo" in self.q else self.q

    def _fraiches(self, cle, banque):
        """Les questions de `banque` pas encore posées. Quand elles l'ont toutes été, on oublie la moitié posée il y a le
        plus longtemps (self.deja garde l'ordre) : la question d'hier ne revient jamais avant celle du mois dernier."""
        vues = set(self.deja.get(cle, []))
        restantes = [q for q in banque if empreinte(q) not in vues]
        if restantes or not banque:
            return restantes
        ici = {empreinte(q) for q in banque}
        anciennes = [e for e in self.deja[cle] if e in ici]
        oubliees = set(anciennes[:(len(anciennes) + 1) // 2])
        self.deja[cle] = [e for e in self.deja[cle] if e not in oubliees]
        return [q for q in banque if empreinte(q) in oubliees]

    def _marquer(self, cle, q):
        """Question posée : retenue d'une partie à l'autre (en local sur le disque, en ligne par la télé, voir « memoire »)."""
        self.deja.setdefault(cle, []).append(empreinte(q))
        if self.memoire:
            try:
                FICHIER_DEJA.write_text(json.dumps(self.deja), encoding="utf-8")
            except OSError:
                pass

    def _tirer(self, type_):
        cle = MANCHES[type_].get("banque", type_)      # les manches qui partagent une banque partagent la mémoire
        banque = self.banques[type_]
        if self.theme:
            banque = self._par_theme().get(self.theme, banque)
        restantes = self._fraiches(cle, banque)
        q = random.choice(restantes) if type_ in SANS_THEMES else self._varier(restantes, bool(self.theme), self._anecdote_due())
        self._marquer(cle, q)
        return q

    def _varier(self, questions, theme_choisi=False, anecdote=False):
        """Une question au hasard, mais variée (demande du propriétaire, 24 décembre 2026 : « souvent deux questions à la suite dans le
        même thème »). D'abord le thème : parmi les familles jamais sorties dans la manche ni dans les RECENTS dernières questions de
        la partie, une au hasard, les petites familles comme les grandes ou presque (une question compte pour TOUTES ses familles : voir familles).
        Puis la tournure : si possible une qui n'est pas parmi les dernières. Quand toutes les familles sont sorties (longue
        manche, thèmes décochés), celles sorties il y a le plus longtemps. Thème choisi par un joueur : seule la tournure varie.
        anecdote : c'est le moment d'en placer une (_viser_anecdote)."""
        toutes = questions
        if not theme_choisi:
            groupes = {}                               # {familles: questions}, pour ne pas tout reparcourir à chaque critère
            for q in questions:
                groupes.setdefault(tuple(familles(q)), []).append(q)
            recents = set().union(*self.derniers_themes[-RECENTS:])
            for exclus in (self.themes_vus | recents, self.themes_vus):
                libres = [f for f in groupes if exclus.isdisjoint(f)]
                if libres:
                    break
            else:
                passe = self.derniers_themes[::-1]     # âge d'une famille : combien de questions depuis sa dernière sortie
                age = {f: next((k for k, x in enumerate(passe) if f in x), 999) for f in NOMS_FAMILLES}
                ages = {f: min(age[x] for x in f) for f in groupes}
                libres = [f for f in groupes if ages[f] == max(ages.values())]
            questions = [q for f in libres for q in groupes[f]]
        for k in (RECENTS, 1):                         # seulement s'il reste de quoi choisir
            eviter = set(self.tournures[-k:]) - {""}
            if eviter:
                questions = [q for q in questions if tournure(q) not in eviter] or questions
        questions = self._viser_anecdote(questions, toutes, anecdote)
        if not theme_choisi:
            n = {}                                     # d'abord la famille, au hasard ; racine du nombre de questions : les petites
            for q in questions:                        # sortent vraiment, sans s'épuiser en quelques parties
                n.setdefault(famille(q), []).append(q)
            questions = random.choices(list(n.values()), [math.sqrt(len(x)) for x in n.values()])[0]
        q = random.choice(questions)
        self.themes_vus.update(familles(q))
        self.derniers_themes.append(set(familles(q)))
        self.tournures.append(tournure(q))
        return q

    def _question(self):
        due = self._anecdote_due()
        brut = self._tirer(self.type) if self.type != "solo" else None
        self.resultat = self.anecdote = self.farce = None
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None, mensonge=None, gain=0)
        if self.type == "solo":
            return self._solo_question()
        if self.type == "tiroir":
            return self._question_tiroir(brut)
        q = {"texte": brut.get("q", TEXTE_INTRUS) if self.type == "intrus" else dans_la_bible(brut["q"], brut, self.theme), "unite": "", "brut": brut, "image": brut.get("image") if isinstance(brut, dict) else None}
        q["anecdote"] = self._anecdote_de(brut) if due else None     # jamais envoyée avant la révélation (_montrer_anecdote)
        if q["anecdote"]:
            self.anecdotes_dues.pop(0)
        m = MANCHES[self.type]
        if self.type in ("qcm", "intrus", "carte", "roi", "lettres", "duo", "flou"):
            textes = [brut["bonne"]] + list(brut["fausses"])
            ordre = list(range(len(textes)))
            random.shuffle(ordre)
            self.saisie = {"type": "choix", "options": [{"id": k, "texte": textes[i]} for k, i in enumerate(ordre)]}
            q["bonne"] = ordre.index(0)
            if self.type == "roi":
                # un camp = une seule réponse : celle du premier qui touche son téléphone (choix, heure, auteur, juste ou non)
                vide = lambda: {"choix": None, "t": None, "par": None, "juste": None}
                self.duel = {"camps": {"roi": vide(), "equipe": vide()}, "gagnant": None}
            if self.type == "intrus":
                q["info"] = brut["raison"]
            if self.type == "flou":
                self.saisie["flou"] = T_FLOU
            if self.type == "lettres":
                self.saisie["devoile"] = self._devoile(q["texte"], textes)
        elif self.type == "vf":
            self.saisie = {"type": "choix", "options": [{"id": 1, "texte": "Vrai"}, {"id": 0, "texte": "Faux"}]}
            q["bonne"] = 1 if brut["vrai"] else 0
            q["info"] = brut.get("info", "")
        elif self.type == "plusmoins":
            # L'ordre d'affichage est tiré au sort (le même pour tous) : la banque n'a pas à équilibrer les « a » et les « b ».
            cotes = [brut["a"], brut["b"]]
            echange = random.random() < 0.5
            if echange:
                cotes.reverse()
            self.saisie = {"type": "choix", "options": [{"id": 0, "texte": cotes[0]}, {"id": 1, "texte": cotes[1]}]}
            q["bonne"] = (0 if brut["bonne"] == "a" else 1) ^ (1 if echange else 0)
            q["info"] = brut.get("info", "") or ""
        elif self.type == "autre":
            # id 0 : la proposition visible ; id 1 : « L'autre », dont le texte ne part vers les écrans qu'à la révélation.
            k = random.randrange(len(brut["fausses"]))
            cotes = [("bonne", brut["bonne"]), ("f%d" % k, brut["fausses"][k])]
            random.shuffle(cotes)
            self.saisie = {"type": "choix", "options": [{"id": 0, "texte": cotes[0][1]}, {"id": 1, "texte": "L'autre"}]}
            q["bonne"] = 0 if cotes[0][0] == "bonne" else 1
            q["cotes"], q["cachee"] = [c[0] for c in cotes], cotes[1][1]
        elif self.type == "chrono":
            # Le même mélange pour tout le monde, jamais déjà dans le bon ordre. id = place dans le mélange.
            ordre = list(range(4))
            while ordre == sorted(ordre):
                random.shuffle(ordre)
            self.saisie = {"type": "ordre", "options": [{"id": k, "texte": brut["ordre"][i]} for k, i in enumerate(ordre)]}
            q["bonne"] = [ordre.index(i) for i in range(4)]       # les id dans le bon ordre
            q["detail"] = list(brut["detail"])
        elif self.type == "paillettes":
            self.saisie = {"type": "course"}
            self.q = q
            self._phase("question", m["t"])
            return self._course_debut()
        elif self.type == "pesee":
            q["unite"] = brut.get("unit", "") or ""
            self.saisie = {"type": "nombre", "unite": q["unite"]}
        elif self.type == "qui":
            self.saisie = {"type": "choix", "joueurs": True,
                           "options": [{"id": i, "texte": self.joueurs[i]["nom"], "couleur": self.joueurs[i]["couleur"],
                                        "avatar": self.joueurs[i]["avatar"]} for i in self.joueurs]}   # tout le monde, toujours
        elif self.type == "menteur":
            # Pour que les mensonges ressemblent à la vraie réponse : même longueur, et une indication de forme.
            modeles = [brut["vrai"]] + list(brut["leurres"])
            maxi = max(12, min(40, int(max(len(x) for x in modeles) * 1.4) + 4))
            mots = max(len(x.split()) for x in modeles)
            forme = brut.get("forme") if _texte(brut.get("forme"), 120) else (
                "une réponse courte, %s" % ("un seul mot ou deux" if mots <= 2 else "%d mots au plus" % (mots + 1)))
            self.saisie = {"type": "texte", "forme": forme, "max": maxi}
            q["lue"] = self._lue(q["texte"])            # lue pendant que l'on écrit : rien n'attend
            self.q = q
            return self._phase("ecrire", m["t_ecrire"])
        self.farce = self._tirer_farce()
        q["lue"] = self._lue(q["texte"])               # figé ici : la case décochée en route vaut pour la question suivante
        self.q = q
        self._phase("question", m["t"], self._t_question(q["texte"]))

    def _trop_en_avance(self):
        """Au début de la manche : la première place à qui Jean-Mi fera une ou deux farces, et qu'il prévient. L'id, ou None."""
        c = self.classement()
        if self.type not in FARCES or not self.config.get("farces", True) or self.surprise or self._farceur_actif() or len(c) < 2:
            return None
        if ESSAI == "farces":                          # pour les essayer : à chaque question, au premier humain du classement
            return next((i for i in c if not self.joueurs[i]["robot"]), None)
        pts = [self.joueurs[i]["points"] for i in c[:2]]
        if self.finale() or self.i_manche + 1 < FARCE_MANCHE or pts[1] <= 0 or pts[0] < pts[1] * (1 + FARCE_AVANCE):
            return None
        return None if self.joueurs[c[0]]["robot"] else c[0]

    def _tirer_farce(self):
        """La farce de la question qui commence (self.type, self.saisie), ou None. Jamais à un robot ; la moins vue d'abord."""
        genres, c, p = FARCES.get(self.type), self.classement(), self.pouvoir if self._farceur_actif() else None
        if not genres or not self.config.get("farces", True) or self.i_q not in self.farces_ou or self.surprise or len(c) < 2:
            return None
        if p:                                          # une seule attaque à la fois : la victime du farceur, et personne d'autre
            c = [p["cible"]] if p["cible"] in self.joueurs else []
        elif self.averti in self.joueurs and (ESSAI == "farces" or c[0] == self.averti):    # prévenue, et toujours première
            c = [self.averti]
        else:
            return None
        if not c or self.joueurs[c[0]]["robot"]:
            return None
        courtes = all(len(o["texte"]) <= FARCE_COURTE for o in self.saisie["options"])
        faites = p["faites"] if p else self.farces_faites          # du farceur : toutes différentes dans la manche, tant qu'il en reste
        genres = [g for g in genres if g not in faites[-1:] and (courtes or g != "balade")]     # jamais deux fois de suite la même
        vues = [faites.count(g) for g in genres]
        genre = random.choice([g for g, n in zip(genres, vues) if n == min(vues)])
        faites.append(genre)
        farce = {"id": c[0], "genre": genre}
        if p:
            farce["envoi"] = True                      # « quelqu'un » : le nom attend la fin de la manche
        if genre == "ordre":                           # aucune réponse à la même place que sur la télé
            ids = [o["id"] for o in self.saisie["options"]]
            k = random.randrange(1, len(ids))
            farce["ordre"] = ids[k:] + ids[:k]
        elif genre == "chat":
            farce["sur"] = random.randrange(len(self.saisie["options"]))
        elif genre == "certain":
            farce["deux"] = random.random() < 0.5
        return farce

    def _menteur_options(self):
        """Mélange la vraie réponse et les mensonges des joueurs (complétés par des leurres)."""
        brut = self.q["brut"]
        opts = [{"texte": brut["vrai"], "auteurs": [], "vrai": True}]
        for j in self.joueurs.values():
            if not j["mensonge"]:
                continue
            meme = next((o for o in opts if not o["vrai"] and sans_article(o["texte"]) == sans_article(j["mensonge"])), None)
            if meme:
                meme["auteurs"].append(j["id"])
            else:
                opts.append({"texte": j["mensonge"], "auteurs": [j["id"]], "vrai": False})
        if len(self.joueurs) > SEUIL_MENTEUR and len(opts) - 1 > MENSONGES_MAX:
            # Grand groupe : MENSONGES_MAX mensonges tirés au sort, d'abord ceux dont aucun auteur n'a encore été tiré dans la
            # manche (chacun a sa chance à tour de rôle). Un mensonge non tiré ne rapporte rien (personne ne peut tomber dedans).
            mensonges = opts[1:]
            random.shuffle(mensonges)
            mensonges.sort(key=lambda o: any(a in self.vus_manche for a in o["auteurs"]))
            garde = mensonges[:MENSONGES_MAX]
            self.q["ecartes"] = [a for o in mensonges[MENSONGES_MAX:] for a in o["auteurs"]]
            self.vus_manche |= {a for o in garde for a in o["auteurs"]}
            opts = opts[:1] + garde
        for leurre in brut["leurres"]:
            if len(opts) >= 4:
                break
            if all(sans_article(o["texte"]) != sans_article(leurre) for o in opts):
                opts.append({"texte": leurre, "auteurs": [], "vrai": False})
        random.shuffle(opts)
        for k, o in enumerate(opts):
            o["id"] = k
        self.q["options"] = opts
        self.q["bonne"] = next(o["id"] for o in opts if o["vrai"])
        self.saisie = {"type": "choix", "options": [{"id": o["id"], "texte": o["texte"]} for o in opts]}
        for j in self.joueurs.values():
            j.update(reponse=None, t_reponse=None)
        self._phase("question", MANCHES["menteur"]["t"], t_lecture(self.q["texte"]) if "menteur" in LECTURE else 0.0)

    def repondre(self, jeton, valeur, ecoule=None):
        j = self.joueurs.get(self.jetons.get(jeton))
        if not j:
            return "Joueur inconnu : rechargez la page."
        if self.t_pause is not None:
            return "Le jeu est en pause."
        if ecoule is None:                             # même appel qu'avant (outils/test_robots.py espionne _repondre(j, v))
            return self._repondre(j, valeur)
        return self._repondre(j, valeur, ecoule)

    def _repondre(self, j, valeur, ecoule=None):
        """Une réponse d'un joueur, humain (par son téléphone) ou robot (par _robots_agir) : mêmes règles pour tous.
        ecoule : secondes mesurées PAR LE TÉLÉPHONE depuis l'affichage de la question (équité wifi / 4G : ni la latence ni
        le sondage ne comptent). Borné : jamais après l'arrivée au serveur, jamais avant T_REPONSE_MIN après le début, et au
        plus RATTRAPAGE_MAX de rendu (un téléphone trafiqué ne gagne pas plus). None (robots, ancien téléphone) : l'arrivée.
        Vaut pour les questions à choix, à nombre et la Chronologie ; Tous contre le roi, le Tiroir et le Hold-up gardent
        l'heure d'arrivée (l'ordre d'arrivée y décide de la suite du jeu)."""
        arrivee = self.horloge()
        try:
            ecoule = float(ecoule) if ecoule is not None else None
        except (TypeError, ValueError):
            ecoule = None
        t_rep = arrivee
        if ecoule is not None and ecoule == ecoule and ecoule >= 0:
            t_rep = min(arrivee, max(self.t_choix + ecoule, self.t_choix + T_REPONSE_MIN, arrivee - RATTRAPAGE_MAX))
        if valeur == "signaler":                       # « cette question est louche » : une fois par joueur et par question
            return self._signaler(j["id"])
        if self.phase in PHASES_HOLDUP:
            return self._repondre_holdup(j, valeur)
        if self.phase == "vote":
            if valeur not in self.vote["candidats"]:
                return "Choix inconnu."
            self.vote["voix"][j["id"]] = valeur
            j["reponse"] = valeur
            return None
        if self.phase == "pause":
            mien = bool(self.cadeau) and self.cadeau["id"] == j["id"]
            if valeur in ("regarde", "repose"):        # son chaton ou sa licorne, en grand sur son téléphone : la télé le dit
                if mien and j["id"] not in self.prets:
                    self.regards += valeur == "regarde" and not self.regarde
                    self.regarde = self.regards if valeur == "regarde" else 0
                return None
            if isinstance(valeur, str) and valeur.startswith("choix:"):     # le farceur, sa victime ; les autres, leur pronostic (vide : changer d'avis)
                p, n = self.pouvoir, valeur[6:]
                if not p or p["manche"] is not None or j["id"] in self.prets:
                    return "Ce n'est plus le moment de choisir."
                if n and (not n.isdigit() or int(n) not in self.joueurs):
                    return "Choix inconnu."
                n = int(n) if n else None
                if p["id"] != j["id"]:
                    p["pronos"][j["id"]] = n
                elif n is None or n in self._cibles(j["id"]):
                    p["cible"] = n
                elif n == j["id"]:                     # son propre nom est là aussi, comme chez les autres
                    return "Pas vous-même ! Choisissez quelqu'un d'autre."
                else:                                  # le même bouton que chez les autres : un nom grisé le trahirait
                    return "Les farces ne font rien aux robots. Choisissez quelqu'un d'autre." if self.joueurs[n]["robot"] else \
                        "Cette personne a déjà eu ses farces. Choisissez quelqu'un d'autre."
                return None
            if mien:
                self.regarde = 0
            self.prets.add(j["id"])
            j["reponse"] = "pret"
            return None
        if self.phase == "theme":
            if j["id"] != self.decideur:
                return "Ce n'est pas à vous de choisir."
            if self.solo:
                if j["id"] in self.solo["choix"]:
                    return "Thème déjà choisi."
                try:
                    k = int(valeur)
                except (TypeError, ValueError):
                    return "Choix inconnu."
                if k not in self._solo_libres():
                    return "Ce thème n'est plus libre."
                self._solo_choisir(k)
                return None
            try:
                self.theme = self.themes[int(valeur)]
            except (TypeError, ValueError, IndexError):
                return "Choix inconnu."
            j["reponse"] = self.theme
            self.fin = min(self.fin, self.horloge() + (duree_voix("theme.choisi", 2.5) + APRES_VOIX) / _ACC)   # le temps de l'annoncer (voix_finie)
            return None
        if self.phase == "ecrire":
            texte = " ".join(str(valeur).split()).strip(" .!?…;:,«»\"")
            if texte.count("«") > texte.count("»"):     # « Une « fanfare » » : le » final est parti avec le strip
                texte += " »"
            if not texte:
                return "Écrivez quelque chose !"
            if len(texte) > self.saisie.get("max", 40):
                return "Trop long ! Faites court, comme une vraie réponse."
            if normaliser(texte) == normaliser(self.q["brut"]["vrai"]):
                return "Trop proche de la vérité… inventez autre chose !"
            j["mensonge"] = texte[0].upper() + texte[1:]
            j["reponse"] = j["mensonge"]
            return None
        if self.phase != "question":
            return "Trop tard !"
        if arrivee < self.t_choix:                     # la question est encore seule à l'écran
            return MSG_LECTURE
        if self.type == "chrono":
            err = self._repondre_chrono(j, valeur)
            if err is None:
                j["t_reponse"] = t_rep
            return err
        if self.type == "tiroir":
            return self._repondre_tiroir(j, valeur)
        if self.type == "paillettes":
            return self._repondre_course(j, valeur, t_rep if self.heure_robot is None else self.heure_robot)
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
            if self.type == "roi":
                pourquoi = self._bloque_roi(j["id"])
                if pourquoi:
                    return pourquoi
            try:
                v = int(valeur)
            except (TypeError, ValueError):
                return "Choix inconnu."
            if self.type == "solo" and not self._question_de(j["id"]):
                return "Vous jouerez à la prochaine question !"
            if v not in [o["id"] for o in (self._question_de(j["id"]) if self.type == "solo" else self.saisie)["options"]]:
                return "Choix inconnu."
            if self.type == "menteur" and j["id"] in self.q["options"][v]["auteurs"]:
                return "C'est votre propre mensonge !"
            if self.type == "roi":
                return self._repondre_roi(j, v)
            j["reponse"] = v
        j["t_reponse"] = t_rep
        return None

    # ── Un, deux, trois… Paillettes ! ──
    # Une « question » = une traversée. Chacun tient son doigt appuyé pour avancer (« appui »), le lève pour s'arrêter
    # (« lache »). Jean-Mi compte le dos tourné (COMPTES), puis se retourne sur le mot « Paillettes ! » : le verdict tombe à
    # t_verdict, et ceux qui bougeaient encore à cet instant reculent de RECUL_COURSE. Poser le doigt pendant qu'il regarde : pris aussi.
    # Rien de ce qui va arriver n'est envoyé aux écrans (les mots partent un par un, à leur heure) : l'état ne trahit pas la suite.
    # Les heures des doigts sont celles du téléphone (t_rep, bornées par RATTRAPAGE_MAX) : le réseau ne fait pas prendre.
    def _course_debut(self):
        self.course = {"joueurs": {i: {"p": 0.0, "depuis": None, "lache": 0.0, "pris": 0, "t_pris": None, "compte_pris": None,
                                       "rang": None, "t": None} for i in self.joueurs},
                       "compte": None, "juge": False, "vus": [], "arrives": 0, "vue": None, "t_vue": 0.0}
        self._course_compter(self.t_choix + T_PLACE_COURSE / _ACC)
        self._course_vue(force=True)

    def _course_compter(self, t0):
        """Un nouveau compte commence à t0 : ses mots, le demi-tour, le verdict, puis la fin du regard."""
        s, avant = self.course, self.course["compte"]
        if self.i_q == 0 and not avant:
            genre = random.choice(COMPTES_DEBUT)
        else:                                          # jamais deux fois le même tant qu'il en reste
            restants = [c for c in COMPTES if c not in s["vus"]] or [c for c in COMPTES if c != s["vus"][-1]]
            genre = random.choice(restants)
        s["vus"].append(genre)
        t, mots = t0 + 0.3 / _ACC, []
        for mot, attente in COMPTES[genre] + [("paillettes", 0)]:
            mots.append((t, mot))
            t += attente * random.uniform(0.9, 1.15) / _ACC
        fin_mot = mots[-1][0] + T_TOURNE / _ACC
        verdict = fin_mot + MARGE_COURSE[min(self.i_q, len(MARGE_COURSE) - 1)] / _ACC
        s["compte"] = {"n": avant["n"] + 1 if avant else 1, "t0": t0, "genre": genre, "mots": mots, "t_tourne": fin_mot,
                       "t_verdict": verdict, "t_fin": verdict + random.uniform(*T_REGARD) / _ACC}
        s["juge"] = False
        self._course_robots()

    def _course_place(self, x, t):
        """Où en est un joueur à l'heure t."""
        return x["p"] if x["depuis"] is None else min(1.0, x["p"] + max(0.0, t - x["depuis"]) * _ACC / T_COURSE)

    def _course_arreter(self, x, t):
        x["p"], x["depuis"], x["lache"] = self._course_place(x, t), None, t

    def _course_lacher_tous(self):
        if self.course and self.phase == "question" and self.type == "paillettes":
            t = self.horloge()
            for x in self.course["joueurs"].values():
                if x["depuis"] is not None:
                    self._course_arreter(x, t)
            self._course_vue(force=True)

    def _course_prendre(self, x, t):
        """Vu en train de bouger : trois pas en arrière, et il faudra reposer le doigt."""
        self._course_arreter(x, t)
        x["p"] = max(0.0, x["p"] - RECUL_COURSE)
        x["pris"] += 1
        x["t_pris"], x["compte_pris"] = t, self.course["compte"]["n"]

    def _repondre_course(self, j, valeur, t):
        s = self.course
        x = s["joueurs"].get(j["id"]) if s else None
        if x is None:
            return "Trop tard !"
        if valeur not in ("appui", "lache"):
            return "Choix inconnu."
        c = s["compte"]
        if valeur == "lache":
            if x["depuis"] is not None:
                self._course_arreter(x, max(t, x["depuis"]))
        elif x["rang"] is None and x["depuis"] is None:
            j["reponse"] = "appui"                     # il joue (sinon : « distrait » dans les prix de fin de partie)
            if x["compte_pris"] == c["n"] and t < c["t_fin"] - T_FIN_REGARD / _ACC:
                pass                                   # déjà pris pendant ce regard : on ne le punit pas deux fois
            elif c["t_verdict"] <= t < c["t_fin"] - T_FIN_REGARD / _ACC:
                self._course_prendre(x, t)
            else:
                x["depuis"] = max(t, x["lache"], c["t0"])
        self._course_vue()
        return None

    def _course_arrivees(self, t):
        """Ceux qui ont touché Jean-Mi avant t, dans l'ordre exact."""
        s = self.course
        ligne = []
        for i, x in s["joueurs"].items():
            if x["depuis"] is not None and self._course_place(x, t) >= 1.0:
                ligne.append((x["depuis"] + (1.0 - x["p"]) * T_COURSE / _ACC, i))
        for ta, i in sorted(ligne):
            x = s["joueurs"][i]
            s["arrives"] += 1
            x.update(p=1.0, depuis=None, lache=ta, rang=s["arrives"], t=round((ta - self.t_choix) * _ACC - T_PLACE_COURSE, 1))
            if i in self.joueurs:
                self.joueurs[i]["t_reponse"] = ta
        return bool(ligne)

    def _avancer_course(self, t):
        s, neuf = self.course, False
        while True:
            c = s["compte"]
            neuf |= self._course_arrivees(t if s["juge"] else min(t, c["t_verdict"]))
            if not s["juge"] and t >= c["t_verdict"] + T_RESEAU_COURSE / _ACC:
                for x in s["joueurs"].values():        # encore en mouvement quand il a regardé
                    if x["rang"] is None and x["compte_pris"] != c["n"] and (x["depuis"] is not None and x["depuis"] < c["t_fin"] - T_FIN_REGARD / _ACC
                                                                            or x["lache"] > c["t_verdict"]):
                        self._course_prendre(x, c["t_verdict"])
                s["juge"] = neuf = True
            elif s["juge"] and t >= c["t_fin"]:
                self._course_compter(c["t_fin"])
                neuf = True
            else:
                break
        self._course_vue(force=neuf)
        humains = [s["joueurs"][j["id"]] for j in self.joueurs.values() if not j["robot"] and j["id"] in s["joueurs"]]
        if all(x["rang"] for x in s["joueurs"].values()) or (humains and all(x["rang"] for x in humains)):
            self.fin = min(self.fin, t + T_COMPLET / _ACC)

    def _course_vue(self, force=False):
        """Les positions envoyées à la télé : [place, avance depuis (ou None), fois pris, rang]. Elles ne changent que quand un doigt se
        pose ou se lève, et partent groupées (T_VUE_COURSE) : à 20 joueurs, sinon, l'état complet partirait à chaque doigt."""
        s, t = self.course, self.horloge()
        if force or t - s["t_vue"] >= T_VUE_COURSE:
            vue = {i: [round(x["p"], 4), x["depuis"], x["pris"], x["rang"]] for i, x in s["joueurs"].items()}
            if vue != s["vue"]:
                s["vue"], s["t_vue"] = vue, t

    def _course_robots(self):
        """Les robots prévoient ce compte : quand ils partent, quand ils s'arrêtent (trop tôt, à temps, ou trop tard)."""
        s, c = self.course, self.course["compte"]
        for i, x in s["joueurs"].items():
            j = self.joueurs.get(i)
            if not j or not j["robot"] or x["rang"]:
                continue
            p_pris, p_tot, lo, hi = ROBOTS[j["robot"]]["course"]
            dernier, avant = c["mots"][-1][0], c["mots"][-2][0]
            if random.random() < p_pris:
                stop = c["t_verdict"] + random.uniform(0.3, 0.7) / _ACC
            elif random.random() < p_tot:
                stop = random.uniform(avant, dernier)
            else:
                stop = random.uniform(dernier + 0.2 / _ACC, c["t_verdict"] - 0.1 / _ACC)
            part = c["t0"] + random.uniform(lo, hi) / _ACC
            if part < stop:
                self.actions_robots += [[part, i, lambda: "appui"], [stop, i, lambda: "lache"]]

    def _etat_course(self, jid):
        """Ce qui est déjà arrivé, jamais la suite : les mots déjà dits, s'il se retourne, s'il regarde."""
        s, t = self.course, self.horloge()
        c = s["compte"]
        e = {"n": c["n"], "t0": c["t0"], "mots": [[h, m] for h, m in c["mots"] if h <= t], "tourne": t >= c["t_tourne"],
             "regarde": t >= c["t_verdict"], "depart": self.t_choix + T_PLACE_COURSE / _ACC, "duree": T_COURSE, "recul": RECUL_COURSE}
        if jid is None:                                # la télé : toutes les positions
            e["joueurs"] = s["vue"]
        elif jid in s["joueurs"]:                      # un téléphone : seulement la sienne
            x = s["joueurs"][jid]
            e["moi"] = {"p": round(x["p"], 4), "depuis": x["depuis"], "pris": x["pris"], "rang": x["rang"],
                        "puni": x["compte_pris"] == c["n"]}
        return e

    # ── Chronologie express ──
    def _repondre_chrono(self, j, valeur):
        """Un ordre complet (les 4 id, chacun une fois), envoyé d'un coup par « Valider », puis figé."""
        if j["reponse"] is not None:
            return "Réponse déjà validée."
        try:
            v = [int(x) for x in valeur]
        except (TypeError, ValueError):
            return "Ordre illisible."
        if sorted(v) != [o["id"] for o in sorted(self.saisie["options"], key=lambda o: o["id"])]:
            return "Placez les quatre éléments, chacun une fois."
        j["reponse"], j["t_reponse"] = v, self.horloge()
        return None

    # ── Tous contre le roi ──
    # Règle du tiers : les k = n_defis(n) premières places forment le camp des rois (1 de 3 à 5 joueurs, 2 de 6 à 8, 6 à 20),
    # contre tous les autres réunis en équipe. Toujours deux camps et une seule question ; dans chaque camp, la première
    # réponse touchée engage tout le camp. Le thème est choisi par la première place (rois[0]).
    def camp(self, jid):
        return "roi" if jid in self.rois else "equipe"

    def _regle(self, type_):
        """La règle affichée d'une manche (Tous contre le roi change quand il y a plusieurs rois)."""
        m = MANCHES[type_]
        return m.get("regle_grand", m["regle"]) if type_ == "roi" and n_defis(len(self.joueurs)) > 1 else m["regle"]

    def _bloque_roi(self, jid):
        """Pourquoi ce joueur ne peut plus répondre à la question en cours (None s'il le peut encore)."""
        d = self.duel
        if not d:
            return "Trop tard !"
        moi, autre = self.camp(jid), "equipe" if self.camp(jid) == "roi" else "roi"
        c = d["camps"][moi]
        if c["par"] is not None:
            return "Réponse déjà validée." if c["par"] == jid else ("Un autre roi a déjà répondu pour la couronne." if moi == "roi"
                                                                     else "Un coéquipier a déjà répondu pour l'équipe.")
        if d["gagnant"] == autre:
            if autre == "roi":
                return "Trop tard : les rois ont été plus rapides !" if len(self.rois) > 1 else "Trop tard : le roi a été plus rapide !"
            return "Trop tard : l'équipe a été plus rapide !"
        return "Trop tard !" if d["gagnant"] else None

    def _repondre_roi(self, j, v):
        """La première réponse d'un camp engage tout le camp. Juste : la question est gagnée et s'arrête.
        Fausse : ce camp est hors jeu, l'autre peut encore répondre jusqu'à la fin du chrono."""
        d, t = self.duel, self.horloge()
        c = d["camps"][self.camp(j["id"])]
        c.update(choix=v, t=t, par=j["id"], juste=(v == self.q["bonne"]))
        j["reponse"], j["t_reponse"] = v, t
        if c["juste"]:
            d["gagnant"] = self.camp(j["id"])
        if d["gagnant"] or all(x["par"] is not None for x in d["camps"].values()):
            self.fin = min(self.fin, t + T_COMPLET / _ACC)    # la question est jouée : on abrège
        return None

    # ── Le Tiroir à indices ──
    def _devoile(self, question, reponses):
        """Lettre par lettre : ce qui se dévoile (tiré au sort, jamais trois fois de suite pareil) et l'ordre des lettres,
        sans accent ni casse (« E » dévoile aussi « é », « È »…). Les écrans calculent eux-mêmes ce qui est visible."""
        mode = random.choice([m for m in DEVOILE_MODES if self.modes_vus[-2:].count(m) < 2])
        self.modes_vus = self.modes_vus[-2:] + [mode]
        textes = ([question] if mode != "reponses" else []) + (list(reponses) if mode != "question" else [])
        lettres = sorted({base_lettre(c) for t in textes for c in t if c.isalnum()})
        random.shuffle(lettres)
        depart = 1.5
        pas = round(min(2.5, (T_DEVOILE - depart) / max(1, len(lettres))), 3)   # peu de lettres : chacune se fait attendre
        return {"mode": mode, "lettres": lettres, "depart": depart, "pas": pas}

    def _question_tiroir(self, brut):
        """La catégorie et le premier indice tout de suite, puis un indice de plus toutes les T_INDICE secondes."""
        self.q = {"texte": "On cherche : " + brut["categorie"], "unite": "", "brut": brut, "image": None,
                  "t0": self.horloge(), "reponses": {}}      # reponses : id -> {texte, indice, juste}
        self.saisie = {"type": "texte", "tiroir": True, "max": 40}
        self._phase("question", MANCHES["tiroir"]["t"])

    def n_indices(self):
        """Nombre d'indices affichés en ce moment (tous pendant la révélation)."""
        if not self.q or "t0" not in self.q:
            return 0
        if self.phase != "question":
            return len(POINTS_TIROIR)
        return max(1, min(len(POINTS_TIROIR), 1 + int((self.horloge() - self.q["t0"]) * _ACC / T_INDICE)))

    def points_tiroir(self, n):
        """Ce que rapporte une bonne réponse validée quand n indices sont affichés (multiplicateur compris)."""
        return int(round(POINTS_TIROIR[max(1, min(n, len(POINTS_TIROIR))) - 1] * self.mult() / 10.0)) * 10

    def _repondre_tiroir(self, j, valeur):
        """Une seule tentative, figée dès qu'elle est validée. On ne dit pas si c'est juste avant la révélation."""
        if j["id"] in self.q["reponses"]:
            return "Réponse déjà validée."
        texte = " ".join(str(valeur).split()).strip()
        if not texte:
            return "Écrivez quelque chose !"
        if len(texte) > self.saisie.get("max", 40):
            return "Trop long ! Juste le nom, pas une phrase."
        n = self.n_indices()
        self.q["reponses"][j["id"]] = {"texte": texte, "indice": n, "juste": tiroir_juste(texte, self.q["brut"])}
        j["reponse"], j["t_reponse"] = texte, self.horloge()
        return None

    def _etat_tiroir(self):
        """Ce que voient la télé et les téléphones : la catégorie, les indices déjà sortis, le barème du moment."""
        n, brut = self.n_indices(), self.q["brut"]
        suivant = self.q["t0"] + n * T_INDICE / _ACC if self.phase == "question" and n < len(POINTS_TIROIR) else None
        return {"categorie": brut["categorie"], "indices": brut["indices"][:n], "n": n, "total": len(POINTS_TIROIR),
                "points": self.points_tiroir(n), "t_suivant": suivant,
                "bareme": [self.points_tiroir(k + 1) for k in range(len(POINTS_TIROIR))]}

    def avancer(self):
        """Fait progresser la partie selon l'heure ; appelé à chaque requête."""
        if self.t_pause is not None:                   # en pause : rien ne bouge
            return
        t = self.horloge()
        self._robots_agir(t)
        if self.phase in PHASES_HOLDUP:
            return self._avancer_holdup(t)
        if self.phase == "theme":
            if t >= self.fin and self.solo:
                self._solo_avancer()
            elif t >= self.fin:
                if not self.theme:                     # pas de choix à temps : tirage au sort
                    self.theme = random.choice(self.themes)
                self._annoncer()
            return
        if self.phase in ("vote", "ecrire", "question"):
            # Tous les humains ont répondu ET plus aucun robot ne réfléchit : on abrège. Les robots gardent leur rythme
            # (demande du propriétaire, 21 décembre 2026 : ils ne doivent pas répondre juste après les humains) ; un robot
            # qui ne joue pas (plan None) ne retient rien. (Tous contre le roi : la question s'abrège dans _repondre_roi.)
            if self.phase == "question" and self.type == "paillettes":
                self._avancer_course(min(t, self.fin))
                if t >= self.fin:
                    self._reveler()
                return
            humains = [j for j in self.joueurs.values() if not j["robot"]
                       and (self.phase != "question" or self.type != "solo" or j["id"] in self.q["solo"])]
            if ((self.phase != "question" or self.type != "roi") and not self.actions_robots
                    and all(j["reponse"] is not None for j in humains)):
                self.fin = min(self.fin, t + T_COMPLET / _ACC)
            if t < self.fin:
                return
            if self.phase == "vote":
                self._fin_vote()
            elif self.phase == "ecrire":
                self._annoncer("voter")
            else:
                self._reveler()
        elif self.phase == "ouverture" and t >= self.fin:
            self._manche_suivante()
        elif self.phase == "intro" and t >= self.fin:
            if self.type in ("carte", "roi"):
                self._choix_theme()
            elif self.type == "solo":
                self._solo_debut()
            else:
                self._annoncer()
        elif self.phase == "annonce" and t >= self.fin:
            if self.annonce["genre"] == "voter":
                self._menteur_options()
            else:
                self._question()
        elif self.phase == "reveal" and t >= self.fin:
            self.i_q += 1
            if self.i_q < self.n_questions():
                self._annoncer()
            else:
                self._fin_manche()
        elif self.phase == "vedette" and t >= self.fin:
            self._apres_vedette()
        elif self.phase == "scores" and t >= self.fin:
            self._apres_scores()
        elif self.phase == "intermede" and t >= self.fin:
            self._pause()
        elif self.phase == "pause":
            if self.joueurs and all(i in self.prets for i in self.joueurs) and t >= self.debut + 1.2 / _ACC:
                self._manche_suivante()
        elif self.phase == "prix" and t >= self.fin:
            self._prix_speciaux()
        elif self.phase == "trophees" and t >= self.fin:
            self._phase("final", 0)

    # ── calcul des points ──
    def _temps_reponse(self, j, duree):
        """Secondes de jeu mises par j pour répondre à la question qui se termine ; sans réponse : tout le chrono.
        Tous contre le roi : un membre dont le camp a répondu compte le temps de ce camp."""
        t = j["t_reponse"]
        if t is None and self.type == "roi" and self.duel:
            t = self.duel["camps"][self.camp(j["id"])]["t"]
        if t is None:
            return float(duree)
        return max(0.0, min(float(duree), (t - self.t_choix) * _ACC))

    def _rapides(self, js):
        """Grand groupe : les 3 plus rapides parmi ceux qui ont marqué en répondant juste (la télé les montre à la place
        de « qui a répondu quoi »). [{id, t (secondes), gain}]."""
        bons = [j for j in js if j["gain"] > 0 and j["t_reponse"] is not None
                and (self.type != "menteur" or j["reponse"] == self.q.get("bonne"))]
        bons.sort(key=lambda j: j["t_reponse"])
        return [{"id": j["id"], "t": round((j["t_reponse"] - self.t_choix) * _ACC, 1), "gain": j["gain"]} for j in bons[:3]]

    def _reveler(self):
        m, mult, js = MANCHES[self.type], self.mult(), list(self.joueurs.values())
        gains = {j["id"]: 0 for j in js}
        duree = max(0.001, self.fin - self.t_choix) if all(j["reponse"] is None for j in js) else m["t"] / _ACC
        res = {}

        def rapidite(j):                               # 1 = réponse immédiate, 0 = à la dernière seconde
            return max(0.0, min(1.0, 1 - (j["t_reponse"] - self.t_choix) / duree))

        if self.type in ("qcm", "intrus", "carte", "vf", "plusmoins", "lettres", "autre", "solo", "flou"):
            # Juste : de 20 points (dernière seconde) à 250 (tout de suite ; 180 au Vrai ou Faux et au Plus ou moins), au carré.
            mini, maxi = POINTS_RAPIDE.get(self.type, POINTS_RAPIDE_DEFAUT)
            for j in js:
                if j["reponse"] is not None and j["reponse"] == self._question_de(j["id"]).get("bonne"):
                    gains[j["id"]] = int(round((mini + (maxi - mini) * rapidite(j) ** 2) / 10.0)) * 10
            if self.type == "solo":                    # pas de bonne réponse commune : chaque téléphone reçoit la sienne (etat)
                res = {"justes": [i for i, g in gains.items() if g > 0], "muets": [j["id"] for j in js if j["reponse"] is None]}
            else:
                res = {"bonne": self.q["bonne"], "choix": {j["id"]: j["reponse"] for j in js}, "info": self.q.get("info", "")}
            if self.type == "autre":                   # d'abord ce que cachait « l'autre », la bonne réponse ensuite
                t = self.horloge()
                res.update(cachee=self.q["cachee"], t_montre=t + T_AUTRE_MONTRE / _ACC, t_verdict=t + T_AUTRE_VERDICT / _ACC)

        elif self.type == "chrono":
            # Tout juste : de CHRONO_MIN (dernière seconde) à CHRONO_MAX (immédiat). Sinon CHRONO_PLACE par élément bien placé.
            bien = {}
            for j in js:
                r = j["reponse"]
                bien[j["id"]] = 0 if r is None else sum(a == b for a, b in zip(r, self.q["bonne"]))
                if bien[j["id"]] == 4:
                    gains[j["id"]] = int(round((CHRONO_MIN + (CHRONO_MAX - CHRONO_MIN) * rapidite(j) ** 2) / 10.0)) * 10
                else:
                    gains[j["id"]] = CHRONO_PLACE * bien[j["id"]]
            res = {"bonne": self.q["bonne"], "detail": self.q["detail"], "choix": {j["id"]: j["reponse"] for j in js}, "bien": bien}

        elif self.type == "roi":
            d = self.duel
            if d["gagnant"]:                           # pas de partage : chaque membre du camp reçoit tout, même sans avoir touché son téléphone
                for j in js:
                    if self.camp(j["id"]) == d["gagnant"]:
                        gains[j["id"]] = GAIN_ROI
            res = {"bonne": self.q["bonne"], "gagnant": d["gagnant"], "rois": list(self.rois),
                   "camps": {k: {"choix": c["choix"], "par": c["par"], "juste": c["juste"]} for k, c in d["camps"].items()},
                   # seules les deux réponses qui comptent (le roi, et le membre qui a répondu pour l'équipe)
                   "choix": {c["par"]: c["choix"] for c in d["camps"].values() if c["par"] is not None}}

        elif self.type == "duo":
            res = self._duo_reveler(js, gains, duree)

        elif self.type == "tiroir":
            # Juste : 250, 200, 150 ou 100 selon le nombre d'indices affichés à la validation. Faux ou rien : 0.
            reps, brut = self.q["reponses"], self.q["brut"]
            for jid, r in reps.items():
                if r["juste"] and jid in gains:
                    gains[jid] = POINTS_TIROIR[r["indice"] - 1]
            res = {"reponse": brut["reponse"], "info": brut.get("info", ""), "categorie": brut["categorie"],
                   "lignes": [dict(id=j["id"], **(reps.get(j["id"]) or {"texte": None, "indice": None, "juste": False})) for j in js]}

        elif self.type == "paillettes":
            s = self.course["joueurs"]
            lignes = []
            for j in js:
                x = s.get(j["id"]) or {"p": 0.0, "depuis": None, "pris": 0, "rang": None, "t": None}
                p = self._course_place(x, self.fin)
                gains[j["id"]] = ((POINTS_ARRIVEE + [POINTS_ARRIVE] * MAX_JOUEURS)[x["rang"] - 1] if x["rang"]
                                  else POINTS_DISTANCE * p)
                lignes.append({"id": j["id"], "p": round(p, 3), "rang": x["rang"], "t": x["t"], "pris": x["pris"]})
            lignes.sort(key=lambda l: (l["rang"] or 99, -l["p"]))
            res = {"lignes": lignes}

        elif self.type == "pesee":
            verite = self.q["brut"]["answer"]
            lignes = [{"id": j["id"], "reponse": j["reponse"],
                       "ecart": None if j["reponse"] is None else abs(j["reponse"] - verite),
                       "proche": False, "perd": False} for j in js]
            mini = min((l["ecart"] for l in lignes if l["ecart"] is not None), default=None)
            for l in lignes:
                l["precision"] = None if l["ecart"] is None else round(precision_pesee(l["ecart"], self.q["brut"]), 3)
                l["proche"] = l["ecart"] is not None and l["ecart"] == mini
            perdu = pertes_pesee(lignes)
            for l in lignes:                           # doublés en finale
                l["perd"] = l["id"] in perdu
                gains[l["id"]] = ((PESEE_PILE if l["ecart"] == 0 else PESEE_PROCHE) if l["proche"]
                                  else -perdu[l["id"]] if l["perd"] else PESEE_PRECISION * l["precision"])
            res = {"verite": verite, "lignes": lignes,
                   "t_verite": self.horloge() + T_VERITE / _ACC, "t_verdict": self.horloge() + T_VERDICT / _ACC}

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
            comptes = {o["id"]: 0 for o in self.saisie["options"]}
            for j in js:
                if j["reponse"] in comptes:
                    comptes[j["reponse"]] += 1
            maxi = max(comptes.values()) if comptes else 0
            elus = [jid for jid, n in comptes.items() if n == maxi and n > 0]
            for j in js:
                if j["reponse"] in elus:
                    gains[j["id"]] = 100
            res = {"comptes": comptes, "elus": elus, "choix": {j["id"]: j["reponse"] for j in js}}

        for j in js:                                   # temps cumulé (départage les égalités) : sans réponse, tout le chrono
            t = self._temps_reponse(j, m["t"])
            j["stats"]["t_cumul"] = j["stats"].get("t_cumul", 0.0) + t
        for j in js:                                   # de quoi décerner les prix spéciaux de fin de partie
            s = j["stats"]
            if self.type == "roi" and j["reponse"] is None:
                # un membre de l'équipe qui a laissé répondre un coéquipier n'est pas « distrait »
                if self.duel["camps"][self.camp(j["id"])]["par"] is None:
                    s["muet"] += 1
                continue
            if j["reponse"] is None:
                s["muet"] += 1
                continue
            if j["t_reponse"] and self.type not in ("menteur", "paillettes"):
                s["t_total"] += max(0.0, j["t_reponse"] - self.t_choix) * _ACC
                s["t_n"] += 1
            if self.type in ("qcm", "intrus", "carte", "vf", "menteur", "roi", "plusmoins", "lettres", "duo", "autre", "solo", "flou"):
                s["bonnes" if j["reponse"] == self._question_de(j["id"]).get("bonne") else "fausses"] += 1
            if self.type == "chrono":                  # bonne réponse = l'ordre entièrement juste
                s["bonnes" if j["reponse"] == self.q["bonne"] else "fausses"] += 1
        if self.type == "tiroir":
            for jid, r in self.q["reponses"].items():
                if jid in self.joueurs:
                    self.joueurs[jid]["stats"]["bonnes" if r["juste"] else "fausses"] += 1
        if self.type == "pesee":
            for l in res["lignes"]:
                if l["reponse"] is not None and (l["proche"] or l["perd"]):
                    self.joueurs[l["id"]]["stats"]["proche" if l["proche"] else "loin"] += 1
        if self.type == "menteur":
            for o in self.q["options"]:
                if not o["vrai"]:
                    for a in o["auteurs"]:
                        self.joueurs[a]["stats"]["pieges"] += len(o["votants"])
                    if o["auteurs"]:
                        for v in o["votants"]:
                            self.joueurs[v]["stats"]["piege"] += 1
        pas = 5 if self.type == "chrono" else 10       # Chronologie express : 25 points par élément restent 25 à ×1
        for j in js:
            g = int(round(gains[j["id"]] * mult / float(pas))) * pas
            avant = j["points"]
            j["points"] = max(0, avant + g)            # jamais en dessous de zéro
            j["gain"] = j["points"] - avant
        res["gains"] = {j["id"]: j["gain"] for j in js}
        res["rapides"] = self._rapides(js)
        self.resultat = res
        stats.question(self, None if self.type == "solo" else empreinte(self.q["brut"]), m["t"], m.get("banque", self.type))   # avant _phase (self.debut)
        # La question que l'on peut signaler depuis son téléphone : rien pour « Qui dans le salon ? » et la course (pas de bonne réponse)
        self.signalable = None if self.type in ("qui", "paillettes") or not stats.actif() else {
            "type": self.type, "par": set(), "q": {i: q["brut"] for i, q in self.q["solo"].items()} if self.type == "solo" else self.q["brut"]}
        self._phase("reveal", m["t_reveal"] + self._t_lire())
        self._montrer_anecdote()

    def _signalable(self, jid):
        """La question que ce joueur peut signaler, ou None. Jusqu'au classement, jamais pendant « Question suivante ! » : le doigt
        tomberait sur une réponse de la question d'après."""
        s = self.signalable
        if not s or self.phase not in ("reveal", "vedette", "scores"):
            return None
        return s["q"].get(jid) if s["type"] == "solo" else s["q"]

    def _signaler(self, jid):
        q = self._signalable(jid)
        if not q:
            return "Trop tard pour signaler cette question."
        if jid not in self.signalable["par"]:
            self.signalable["par"].add(jid)
            stats.signalement(self, empreinte(q), self.signalable["type"], q)
        return None

    # ── ce que voient les écrans ──
    def etat(self, jeton, adresse):
        en_jeu = self.phase not in ("lobby", "ouverture", "prix", "trophees", "final")
        e = {
            "maintenant": self.horloge(), "en_pause": self.t_pause is not None, "phase": self.phase, "debut": self.debut, "fin": self.fin, "adresse": adresse,
            # apparition des propositions (question et duel du Hold-up) ; avant : la question seule, sans boutons
            "t_choix": self.t_choix if self.phase in ("question", "holdup_duel") else None,
            "acc": _ACC, "config": dict(self.config, lecture_possible=bool(LUES), anecdotes_possible=bool(ANECDOTES), minutes=self.minutes_estimees()[1], minutes_min=self.minutes_estimees()[0], maxi=MAXI_REGLAGE), "n_ouverture": self.n_ouverture, "max_joueurs": MAX_JOUEURS,
            "joueurs": [{"id": j["id"], "nom": j["nom"], "couleur": j["couleur"], "avatar": j["avatar"], "points": j["points"],
                         "a_repondu": j["reponse"] is not None, "robot": j.get("robot")} for j in self.joueurs.values()],
            "classement": self.classement(),
            "manche": None, "question": None, "saisie": None, "resultat": None, "anecdote": None, "vote": None, "moi": None,
            "manches_prevues": len(self.plan),
        }
        # Grand groupe : les seuils (pour que les écrans n'aient aucun nombre en dur) et qui est aux pupitres.
        if self.phase == "ouverture" and self.ouverture:
            e["ouverture"] = self.ouverture
        if self.phase == "lobby":                      # fenêtre « Thèmes » de l'accueil (aucune réponse là-dedans)
            e["themes"] = self.bilan_themes()
        e["seuils"] = {"max_robots": MAX_ROBOTS, "salon": PALIER_SALON, "sur_scene": SUR_SCENE, "revelation": SEUIL_REVELATION,
                       "colonnes": SEUIL_COLONNES, "menteur": SEUIL_MENTEUR, "defis": n_defis(len(self.joueurs)),
                       "presentes": presentes(self.n_ouverture or len(self.joueurs))}
        if self.phase == "lobby":
            self._maj_scene()
        e["scene"] = [i for i in self.scene if i in self.joueurs]
        if self.phase in ("scores", "pause") and len(self.joueurs) > SEUIL_COLONNES:
            e["remontee"] = self._remontee()
        if self.type and self.phase != "lobby":
            m = MANCHES[self.type]
            e["manche"] = {"numero": self.i_manche + 1, "total": len(self.plan), "type": self.type, "nom": m["nom"],
                           "regle": m["regle"], "mult": self.mult(), "i_q": self.i_q + 1, "n_q": self.n_questions(),
                           "finale": self.finale(), "theme": self.theme, "impose": self.impose, "surprise": bool(self.surprise),
                           "explications": self.config.get("explications", True), "rois": list(self.rois)}
            e["manche"]["regle"] = self._regle(self.type)
        if self.phase == "vote" or (self.phase == "intro" and self.vote and self.vote.get("choisi") == self.type):
            v = self.vote
            e["vote"] = {"candidats": [{"id": t, "nom": MANCHES[t]["nom"], "regle": self._regle(t)}
                                       for t in v["candidats"]],
                         "comptes": v["comptes"], "choisi": v["choisi"], "dernier": v.get("dernier"),
                         "egalite": v.get("egalite"), "t_intro": v.get("t_intro"), "double": v.get("double", False), "double_pour": v.get("double_pour"),
                         "numero": self.i_manche + 1}
        if self.q and self.phase in ("ecrire", "question", "reveal"):
            e["question"] = {"texte": self.q["texte"], "unite": self.q["unite"], "image": self.q.get("image"), "lue": self.q.get("lue")}
        if self.phase == "annonce":
            e["annonce"] = self.annonce
        if self.phase == "vedette":
            e["vedette"] = self.vedette
        if self.phase == "intermede":
            e["intermede"] = self.intermede
        if self.cadeau and self.cadeau["id"] in self.joueurs and self.phase != "lobby":
            e["cadeau"] = self.cadeau                  # qui tient le tableau (toute la partie, podium compris)
            if self.phase == "pause" and self.regarde:
                e["regarde"] = self.regarde
        p = self.pouvoir
        if p and self.phase == "pause" and p["manche"] is None:
            e["prepare"] = True                        # tout le monde choisit un nom : la télé ne dit pas pourquoi
        if p and self.phase in ("scores", "pause") and p["manche"] == self.i_manche and p["faites"] and p["id"] in self.joueurs and p["cible"] in self.joueurs:
            e["farceur"] = {"id": p["id"], "cible": p["cible"], "n": len(p["faites"]),     # la manche est finie : on dit qui
                            "pronos": [i for i in p["gagnants"] if i in self.joueurs]}
        if self.phase in ("prix", "trophees", "final") and self.prix:
            e["prix"] = self.prix
        if self.phase in ("trophees", "final") and self.trophees:
            e["trophees"] = self.trophees
        if self.phase == "theme":
            e["theme"] = {"decideur": self.decideur, "themes": self.themes, "choisi": self.solo["choix"].get(self.decideur) if self.solo else self.theme}
        if self.type == "solo" and self.solo and self.phase in ("theme", "annonce", "question", "reveal"):
            e["solo"] = {"ordre": self.solo["ordre"], "tour": self.solo["tour"], "choix": self.solo["choix"]}
        if self.saisie and self.phase in ("vote", "theme", "ecrire", "question", "reveal"):
            e["saisie"] = self.saisie
        if self.phase == "intro" and self.averti in self.joueurs and self.config.get("farces", True):
            e["averti"] = self.averti                  # public : Jean-Mi prévient, le nom est à l'écran
        if self.farce and self.phase == "question":
            e["farce"] = self.farce                    # public : la télé vend la mèche
        if self.resultat and self.phase == "reveal":
            e["resultat"] = self.resultat
            e["anecdote"] = self.anecdote
        if self.phase in ("vedette", "scores", "intermede", "pause", "prix", "trophees", "final"):
            e["gains_manche"] = {j["id"]: j["points"] - self.points_debut_manche.get(j["id"], 0)
                                 for j in self.joueurs.values()}
        if self.type == "roi" and self.duel and self.phase in ("question", "reveal"):
            # Ce que tout le salon peut voir : qui a répondu, et qui est hors jeu (un camp qui s'est trompé doit le savoir,
            # puisque l'autre continue). Les choix eux-mêmes ne sont montrés qu'à la révélation.
            d = self.duel
            e["duel"] = {"rois": list(self.rois), "gagnant": d["gagnant"],
                         "camps": {k: {"repondu": c["par"] is not None, "par": c["par"], "hors_jeu": c["juste"] is False}
                                   for k, c in d["camps"].items()}}
        if self.type == "tiroir" and self.q and "t0" in self.q and self.phase in ("question", "reveal"):
            e["tiroir"] = self._etat_tiroir()            # jamais la réponse, ni qui a juste, avant la révélation
        jid = self.jetons.get(jeton)
        if self.type == "paillettes" and self.course and self.phase == "question":
            e["course"] = self._etat_course(jid)
        if jid in self.joueurs:
            j = self.joueurs[jid]
            e["moi"] = {"id": jid, "reponse": j["reponse"] if en_jeu else None,
                        "gain": j["gain"] if self.phase == "reveal" else 0, "interdit": None}
            if self.type == "menteur" and self.phase == "question":
                e["moi"]["interdit"] = next((o["id"] for o in self.q["options"] if jid in o["auteurs"]), None)
                # grand groupe : son propre mensonge est caché sur son téléphone (pas seulement grisé)
                e["moi"]["cacher"] = len(self.joueurs) > SEUIL_MENTEUR
            if self.type == "solo" and self.q and "solo" in self.q and self.phase in ("question", "reveal"):
                sienne = self._question_de(jid)        # sa question à lui, et sa bonne réponse à la révélation seulement
                if sienne:
                    e["question"] = {"texte": sienne["texte"], "unite": "", "image": sienne["image"], "lue": None}
                    e["saisie"] = {"type": "choix", "options": sienne["options"]}
                    if e["resultat"]:
                        e["resultat"] = dict(e["resultat"], bonne=sienne["bonne"])
            e["moi"]["rang"] = self.classement().index(jid) + 1
            if self._signalable(jid):
                e["moi"]["signale"] = jid in self.signalable["par"]
            if p and p["manche"] is None and self.phase in ("intermede", "pause"):     # le même écran pour tous ; "farceur" : lui seul le sait
                cible = p["cible"] if p["id"] == jid else p["pronos"].get(jid)
                e["moi"]["pouvoir"] = {"farceur": p["id"] == jid, "choix": self.classement(),
                                       "cible": cible if cible in self.joueurs else None}
            if self.type == "roi" and self.rois and self.phase != "lobby":
                e["moi"].update(self._moi_roi(jid))
            if "tiroir" in e and jid in self.q["reponses"]:   # sa propre tentative : à quel indice (pas si c'est juste)
                e["moi"]["indice"] = self.q["reponses"][jid]["indice"]
        if self.holdup and self.phase in PHASES_HOLDUP:
            e["holdup"] = self._etat_holdup(jid)
        if self.type == "duo" and self.duos and self.phase in ("intro", "annonce", "question", "reveal"):
            e["duo"] = self._duo_etat(jid)
        return e

    def _remontee(self):
        """Classement résumé (au-delà de SEUIL_COLONNES joueurs) : la plus belle remontée de la manche, hors top 5 et
        dernier (déjà affichés). {id, places} ou None."""
        avant = sorted(self.joueurs, key=lambda i: (-self.points_debut_manche.get(i, 0), i))
        apres = self.classement()
        sauts = [(avant.index(i) - apres.index(i), i) for i in apres[5:-1]]
        sauts = [x for x in sauts if x[0] > 0]
        if not sauts:
            return None
        places, jid = max(sauts, key=lambda x: (x[0], -apres.index(x[1])))
        return {"id": jid, "places": places}

    def _moi_roi(self, jid):
        """Tous contre le roi, pour un téléphone : son camp, s'il peut encore répondre, et pourquoi non."""
        camp = self.camp(jid)
        r = {"camp": camp, "peut": False, "pourquoi": None, "info": None, "camp_choix": None, "camp_par": None}
        if self.phase != "question" or not self.duel:
            return r
        d, autre = self.duel, "equipe" if camp == "roi" else "roi"
        c, a = d["camps"][camp], d["camps"][autre]
        r["camp_choix"], r["camp_par"] = c["choix"], c["par"]    # la réponse de son propre camp (jamais celle de l'autre)
        bloque = self._bloque_roi(jid)
        if bloque is None:
            r["peut"] = True
            if a["juste"] is False:                    # l'autre camp s'est trompé : on peut prendre son temps
                r["info"] = (("Les rois se sont trompés !" if len(self.rois) > 1 else "Le roi s'est trompé !") + " À l'équipe de jouer, sans se presser." if autre == "roi"
                             else "L'équipe s'est trompée ! À vous de jouer, sans vous presser.")
        elif c["juste"] is False:                      # son camp a répondu faux : hors jeu, et il doit le savoir
            r["pourquoi"] = ("Mauvaise réponse : vous êtes hors jeu pour cette question." if c["par"] == jid
                             else "Un coéquipier a répondu pour %s, et c'est raté : hors jeu pour cette question." % ("la couronne" if camp == "roi" else "l'équipe"))
            r["info"] = "L'autre camp peut encore répondre."
        elif c["par"] is not None and c["par"] != jid:
            r["pourquoi"] = "Un coéquipier a répondu pour %s." % ("la couronne" if camp == "roi" else "l'équipe")
        elif c["par"] == jid:
            r["pourquoi"] = "Réponse validée."
        else:
            r["pourquoi"] = bloque
        return r

    # ── En duo ──
    # Au début de la manche, le classement est figé : la 1re place fait équipe avec la dernière, la 2e avec l'avant-dernière…
    # Chacun répond seul sur son téléphone (la réponse du partenaire n'est montrée qu'à la révélation). Points : voir
    # DUO_ACCORD_FAUX. Les gains vont à chacun, au classement individuel. Les robots jouent comme au QCM (saisie « choix »).
    def _duo_former(self):
        """Les paires, du haut vers le bas du classement. Nombre impair (jamais en partie, mais possible quand une manche est
        forcée, par exemple dans les tests) : la place du milieu rejoint le dernier duo, qui devient un trio."""
        c = self.classement()
        n = len(c)
        duos = [[c[i], c[n - 1 - i]] for i in range(n // 2)]
        if n % 2 and duos:
            duos[-1].append(c[n // 2])
        return duos or [list(c)]

    def duo_de(self, jid):
        return next((d for d in self.duos or [] if jid in d), [jid])

    def _duo_reveler(self, js, gains, duree):
        """Accord sur la bonne réponse : rapidité du plus lent (même barème que le QCM), pour chacun. Accord sur une mauvaise :
        DUO_ACCORD_FAUX chacun. Sinon 0. Remplit gains (avant le multiplicateur) et rend le résultat de la révélation."""
        mini, maxi = POINTS_RAPIDE_DEFAUT
        bonne, lignes = self.q["bonne"], []
        for d in self.duos:
            membres = [self.joueurs[i] for i in d if i in self.joueurs]
            reps = [j["reponse"] for j in membres]
            accord = len(membres) > 1 and all(r is not None for r in reps) and len(set(reps)) == 1
            if accord and reps[0] == bonne:
                lent = max(j["t_reponse"] for j in membres)
                base = int(round((mini + (maxi - mini) * max(0.0, min(1.0, 1 - (lent - self.t_choix) / duree)) ** 2) / 10.0)) * 10
                base, verdict = max(base, DUO_ACCORD_FAUX + 10), "juste"   # juste paie toujours plus que faux
            elif accord:
                base, verdict = DUO_ACCORD_FAUX, "faux"
            else:
                base = 0
                verdict = "muet" if any(r is None for r in reps) else "desaccord"
            for j in membres:
                gains[j["id"]] = base
            lignes.append({"ids": [j["id"] for j in membres], "verdict": verdict, "repondu": sum(r is not None for r in reps)})
        return {"bonne": bonne, "choix": {j["id"]: j["reponse"] for j in js}, "info": "", "duos": lignes}

    def _duo_etat(self, jid):
        """Ce que voient la télé et les téléphones : les paires, combien ont répondu dans chaque duo (jamais quoi),
        et pour un téléphone, son (ou ses) partenaire(s)."""
        r = {"duos": self.duos, "repondus": [sum(1 for i in d if i in self.joueurs and self.joueurs[i]["reponse"] is not None)
                                             for d in self.duos]}
        if jid in self.joueurs:
            r["partenaires"] = [i for i in self.duo_de(jid) if i != jid]
        return r

    def _duo_niveau_robot(self, j):
        """Le niveau avec lequel un robot joue la phase qui commence. En duo, pendant les questions, un robot joue TOUJOURS
        au niveau « fort » (chances et vitesse), quel que soit son réglage, pour ne pas pénaliser son partenaire (décision du
        propriétaire). Son niveau réglé (j["robot"]) ne change pas : il reprend dès la fin de la manche."""
        if self.type == "duo" and self.phase == "question":
            return ROBOTS["fort"]
        return ROBOTS[j["robot"]]

    # ── Le Hold-up ──
    # Au plus une fois par partie, entre deux manches : la dernière place choisit une cible et l'affronte sur UNE question
    # de QCM. Juste, et plus rapide que la cible (ou la cible se trompe, ou ne répond pas) : le butin change de poche.
    # Phases : holdup (annonce) → holdup_cible → holdup_duel → holdup_verdict → pause, comme après un intermède.
    def _tirer_holdup(self):
        """Au lancement : l'indice de la manche après laquelle le Hold-up tombera, ou None. Jamais après la première manche,
        ni juste avant la finale, ni après elle ; seulement à 3 joueurs et dans une partie de 4 manches au moins."""
        possibles = list(range(1, len(self.plan) - 2))
        if len(self.joueurs) < 3 or len(self.plan) < 4 or not possibles or not self._questions_holdup():
            return None
        return random.choice(possibles)

    def _questions_holdup(self):
        """Les questions de QCM utilisables pour le duel : sans image, exactement 4 propositions."""
        return [q for q in self.banques.get("qcm", []) if not q.get("image") and len(q.get("fausses", [])) == 3]

    def _holdup_possible(self):
        if self.holdup_fait or self.holdup_apres is None or self.i_manche != self.holdup_apres or self.finale():
            return False
        c = self.classement()
        # pas de braquage quand la dernière et la première place ont autant de points
        return len(c) >= 3 and self.joueurs[c[-1]]["points"] < self.joueurs[c[0]]["points"]

    def _holdup_annonce(self):
        """La bande, règle du tiers : les k = n_defis(n) dernières places braquent chacune quelqu'un (la dernière place seule
        de 3 à 5 joueurs). Cibles distinctes, jamais un braqueur : chaque joueur est dans un seul duel. Chaque duel a SA
        question, sur les téléphones de ses deux joueurs, tous les duels en même temps. Les champs braqueur, cible, auto,
        q, succes et butin du Hold-up restent ceux de la dernière place (duels[0])."""
        self.holdup_fait = True
        self.intermede = None
        c = self.classement()
        duels = [{"braqueur": b, "cible": None, "auto": False, "q": None, "succes": None, "butin": 0}
                 for b in reversed(c[-n_defis(len(c)):])]
        self.holdup = {"braqueur": duels[0]["braqueur"], "cible": None, "auto": False, "q": None, "reponses": {},
                       "succes": None, "butin": 0, "t_verdict": None, "duels": duels}
        self._phase("holdup", duree_voix("holdup.annonce", 11) + 1.0)

    def _holdup_braqueurs(self):
        return [d["braqueur"] for d in self.holdup["duels"]]

    def _holdup_cibles(self):
        return [d["cible"] for d in self.holdup["duels"] if d["cible"] is not None]

    def _holdup_joueurs(self):
        """Ceux qui répondent : les braqueurs et leurs cibles."""
        return set(self._holdup_braqueurs()) | set(self._holdup_cibles())

    def _duel_holdup(self, jid):
        """Le duel de ce joueur (braqueur ou cible), ou None."""
        return next((d for d in self.holdup["duels"] if jid in (d["braqueur"], d["cible"])), None)

    def _holdup_vise(self, jid, auto=False, braqueur=None):
        """Une cible est choisie (auto : pas de choix à temps, c'est la meilleure place encore libre). Quand chaque braqueur a
        sa cible, on les annonce avant les duels."""
        h = self.holdup
        d = next(x for x in h["duels"] if x["braqueur"] == (h["braqueur"] if braqueur is None else braqueur))
        d.update(cible=jid, auto=auto)
        h["cible"], h["auto"] = h["duels"][0]["cible"], h["duels"][0]["auto"]
        if all(x["cible"] is not None for x in h["duels"]):
            self.fin = self.horloge() + T_HOLDUP_CHOISI / _ACC

    def _holdup_question(self, deja=()):
        """Une question de QCM sans image, à 4 propositions, pas déjà posée (ni dans un autre duel) ; marquée comme posée."""
        banque = [q for q in self._questions_holdup() if empreinte(q) not in deja] or self._questions_holdup()
        brut = self._varier(self._fraiches("qcm", banque))
        self._marquer("qcm", brut)
        textes = [brut["bonne"]] + list(brut["fausses"])
        ordre = list(range(len(textes)))
        random.shuffle(ordre)
        return {"texte": dans_la_bible(brut["q"], brut), "options": [{"id": k, "texte": textes[i]} for k, i in enumerate(ordre)], "bonne": ordre.index(0),
                "empreinte": empreinte(brut)}

    def _holdup_verdict(self):
        """Pour chaque duel : réussi si le braqueur répond juste ET la cible répond faux, ne répond pas, ou répond juste mais
        après lui. Raté : rien ne bouge. Les questions des duels ne comptent pas dans les statistiques des prix spéciaux."""
        h = self.holdup
        for duo in h["duels"]:                         # chaque joueur est dans un seul duel : les transferts sont indépendants
            b, c, bonne = duo["braqueur"], duo["cible"], duo["q"]["bonne"]
            rb, rc = h["reponses"].get(b), h["reponses"].get(c)
            juste = lambda r: r is not None and r["choix"] == bonne
            duo["succes"], duo["butin"] = juste(rb) and (not juste(rc) or rc["t"] > rb["t"]), 0
            if duo["succes"]:
                pts = self.joueurs[c]["points"]
                duo["butin"] = min(pts, max(MIN_HOLDUP, int(round(pts * PART_HOLDUP / 10.0)) * 10))
                for jid, d in ((c, -duo["butin"]), (b, duo["butin"])):
                    self.joueurs[jid]["points"] += d
                    # les gains « de la manche » affichés à la pause restent ceux de la manche
                    self.points_debut_manche[jid] = self.points_debut_manche.get(jid, 0) + d
                s = self.joueurs[b]["stats"]
                s["braquage"] = max(s.get("braquage", 0), duo["butin"])
        h["succes"], h["butin"] = h["duels"][0]["succes"], h["duels"][0]["butin"]
        reussi = any(d["succes"] for d in h["duels"])
        stats.holdup(self, T_HOLDUP_DUEL, _ACC)
        if len(h["duels"]) > 1:                        # plusieurs duels : bilanTiers est dit avant ; les lignes à lire
            self._phase("holdup_verdict", T_HOLDUP_SUSPENSE + 4.0 + len(h["duels"]) + self._t_lire())
        else:                                          # un duel : la réplique du verdict finit la phase (voix_finie)
            self._phase("holdup_verdict", T_HOLDUP_SUSPENSE + duree_voix("holdup.reussi" if reussi else "holdup.rate", 7) + 1.5 + self._t_lire())
        h["t_verdict"] = self.debut + T_HOLDUP_SUSPENSE / _ACC

    def _avancer_holdup(self, t):
        h = self.holdup
        duel = self._holdup_joueurs()
        if self.phase == "holdup_duel" and all(i in h["reponses"] for i in duel):
            self.fin = min(self.fin, t + T_COMPLET / _ACC)   # tout le monde a répondu : on abrège
        if t < self.fin:
            return
        if self.phase == "holdup":
            self._phase("holdup_cible", T_HOLDUP_CIBLE)
        elif self.phase == "holdup_cible":
            sans = [d for d in h["duels"] if d["cible"] is None]
            if sans:                                   # pas de choix à temps : la meilleure place encore libre
                for d in sans:
                    libre = next(i for i in self.classement() if i not in self._holdup_joueurs())
                    self._holdup_vise(libre, auto=True, braqueur=d["braqueur"])
            else:
                for d in h["duels"]:                   # une question par duel, toutes différentes
                    d["q"] = self._holdup_question([x["q"]["empreinte"] for x in h["duels"] if x["q"]])
                h["q"] = h["duels"][0]["q"]
                # lecture : la plus longue des questions des duels (une seule phase pour tous les duels)
                self._phase("holdup_duel", T_HOLDUP_DUEL, max(t_lecture(d["q"]["texte"]) for d in h["duels"]))
        elif self.phase == "holdup_duel":
            self._holdup_verdict()
        else:
            self._pause()

    def _repondre_holdup(self, j, valeur):
        h = self.holdup
        try:
            v = int(valeur)
        except (TypeError, ValueError):
            return "Choix inconnu."
        if self.phase == "holdup_cible":
            duo = next((d for d in h["duels"] if d["braqueur"] == j["id"]), None)
            if not duo:
                return "Ce n'est pas à vous de choisir."
            if duo["cible"] is not None:
                return "La cible est déjà choisie."
            if v not in self.joueurs or v in self._holdup_braqueurs():
                return "Choix inconnu."
            if v in self._holdup_cibles():
                return "Cette cible est déjà visée : choisissez quelqu'un d'autre."
            self._holdup_vise(v, braqueur=j["id"])
            return None
        if self.phase == "holdup_duel":
            duo = self._duel_holdup(j["id"])
            if not duo:
                return "Ce n'est pas à vous de jouer : regardez le duel !"
            if self.horloge() < self.t_choix:
                return MSG_LECTURE
            if j["id"] in h["reponses"]:
                return "Réponse déjà validée."
            if v not in [o["id"] for o in duo["q"]["options"]]:
                return "Choix inconnu."
            h["reponses"][j["id"]] = {"choix": v, "t": self.horloge()}
            return None
        return "Trop tard !"

    def _etat_holdup(self, jid):
        """Ce que voient la télé et les téléphones. Un seul duel (3 à 5 joueurs) : la télé montre la question et, au verdict,
        les réponses. Plusieurs duels : la télé montre les paires et leur question, sans les propositions, puis les résultats et
        les bonnes réponses ; chaque duelliste voit SA question et ses propositions sur son téléphone ; les autres attendent. Les réponses ne sont montrées qu'au verdict."""
        h = self.holdup
        b, c, seul = h["braqueur"], h["cible"], len(h["duels"]) == 1
        # pendant le choix : seulement les cibles encore libres ; ensuite : tous sauf les braqueurs
        pris = self._holdup_joueurs() if self.phase == "holdup_cible" else set(self._holdup_braqueurs())
        r = {"braqueur": b, "cible": c, "auto": h["auto"], "part": int(round(PART_HOLDUP * 100)), "mini": MIN_HOLDUP,
             "options": [{"id": j["id"], "texte": j["nom"], "couleur": j["couleur"], "avatar": j["avatar"], "points": j["points"]}
                         for j in self.joueurs.values() if j["id"] not in pris],
             "question": None, "repondu_braqueur": b in h["reponses"], "repondu_cible": c in h["reponses"],
             "moi_reponse": None, "verdict": None}
        mien = self._duel_holdup(jid) if jid is not None else None
        q = (mien or (h["duels"][0] if seul else {})).get("q")
        if q and self.phase in ("holdup_duel", "holdup_verdict"):
            r["question"] = {"texte": q["texte"], "options": q["options"]}
            if jid in h["reponses"]:
                r["moi_reponse"] = h["reponses"][jid]["choix"]
            if self.phase == "holdup_verdict" and mien:
                r["question"]["bonne"] = q["bonne"]
        if self.phase == "holdup_verdict" and seul:
            rb, rc = h["reponses"].get(b), h["reponses"].get(c)
            premier = None
            if rb and rc:
                premier = b if rb["t"] < rc["t"] else c        # à égalité, le braquage échoue : la cible compte comme première
            r["verdict"] = {"bonne": h["q"]["bonne"], "choix_braqueur": rb["choix"] if rb else None,
                            "choix_cible": rc["choix"] if rc else None, "premier": premier,
                            "succes": h["succes"], "butin": h["butin"], "t_verdict": h["t_verdict"]}
        elif self.phase == "holdup_verdict":
            r["verdict"] = {"t_verdict": h["t_verdict"], "succes": h["succes"], "butin": h["butin"]}
        verdict = self.phase == "holdup_verdict"
        r["duels"] = []                                # tous les duels : les paires, qui a répondu, puis les résultats
        for d in h["duels"]:
            x = {"braqueur": d["braqueur"], "cible": d["cible"], "auto": d["auto"],
                 "repondu_braqueur": d["braqueur"] in h["reponses"], "repondu_cible": d["cible"] in h["reponses"]}
            if not seul and d["q"] and self.phase in ("holdup_duel", "holdup_verdict"):     # la question, sans les propositions : tout le monde suit
                x["texte"] = d["q"]["texte"]
            if verdict:
                x.update(succes=d["succes"], butin=d["butin"])
                if not seul:
                    x["reponse"] = next(o["texte"] for o in d["q"]["options"] if o["id"] == d["q"]["bonne"])
            r["duels"].append(x)
        return r

    # ── Les robots ──
    # Au début de chaque phase (_phase → _planifier_robots), chaque robot prévoit ce qu'il fera et quand (_plan_robot).
    # La boucle d'avancement (avancer → _robots_agir) exécute les actions échues en passant par _repondre, exactement
    # comme un téléphone : mêmes règles, mêmes points, mêmes statistiques. Une action est une fonction appelée au dernier
    # moment (elle voit le jeu tel qu'il est à cet instant) ; elle rend la valeur à envoyer, ou None pour ne rien faire.
    # Un robot ne se dépêche jamais parce que les humains ont fini : il répond à l'heure qu'il a prévue.
    def _planifier_robots(self):
        self.actions_robots = []
        for j in self.joueurs.values():
            if not j["robot"]:
                continue
            plan = self._plan_robot(j, self._duo_niveau_robot(j))
            if plan:
                heure = self.t_choix + plan[0] / _ACC   # après la lecture : un robot n'anticipe jamais
                self.actions_robots.append([heure, j["id"], plan[1]])

    def _robots_agir(self, t):
        """Exécute les actions des robots dont l'heure est venue (une erreur, « Trop tard ! » par exemple, est ignorée)."""
        dues = sorted((a for a in self.actions_robots if a[0] <= t), key=lambda a: a[0])
        if not dues:
            return
        self.actions_robots = [a for a in self.actions_robots if a[0] > t]
        phase = self.phase
        for heure, jid, action in dues:
            j = self.joueurs.get(jid)
            if not j or self.phase != phase:
                continue
            v = action()
            if v is not None:
                self.heure_robot = heure
                self._repondre(j, v)
                self.heure_robot = None

    def _delai_robot(self, r, duree):
        """Temps de réponse naturel (secondes de jeu) pour une question de « duree » secondes : les délais de ROBOTS valent
        pour T_REF_ROBOT ; plus court en proportion pour une question courte ; jamais après FIN_ROBOT du chrono."""
        lo, hi = r["delai"]
        k, fin = min(1.0, duree / float(T_REF_ROBOT)), duree * FIN_ROBOT
        hi = fin if hi is None else min(fin, hi * k)
        return random.uniform(min(lo * k, hi), hi)

    def _choix_robot(self, r, options, bonne=None, exclus=()):
        """Une proposition : la bonne si le robot la connaît (probabilité r["sait"]), sinon au hasard (hors « exclus »)."""
        ids = [o["id"] for o in options if o["id"] not in exclus]
        if not ids:
            return None
        if bonne in ids and random.random() < r["sait"]:
            return bonne
        return random.choice(ids)

    def _plan_robot(self, j, r):
        """(délai en secondes de jeu, action) : ce que fait le robot j pendant la phase qui commence, ou None.
        Comportement rangé par type de saisie ; cas particuliers seulement pour les manches qui en ont besoin."""
        ph, s, moi = self.phase, self.saisie, j["id"]
        rapide = random.uniform(*T_ROBOT_RAPIDE)
        if ph == "vote":
            return rapide, lambda: random.choice(self.vote["candidats"])
        if ph == "theme" and self.solo:
            return (rapide, lambda: random.choice(self._solo_libres())) if moi == self.decideur else None
        if ph == "theme":
            return (rapide, lambda: random.randrange(len(self.themes))) if moi == self.decideur and self.themes else None
        if ph == "holdup_cible":                       # robot braqueur : il choisit sa cible (voir vise_premier), parmi les libres
            if moi not in self._holdup_braqueurs():
                return None
            return rapide, lambda: self._cible_robot(r, moi, self._holdup_joueurs())   # vu au moment de choisir
        if ph == "holdup_duel":
            d = self._duel_holdup(moi)                 # sa question à lui (chaque duel a la sienne)
            if not d or not d["q"]:
                return None
            return self._delai_robot(r, T_HOLDUP_DUEL), lambda: self._choix_robot(r, d["q"]["options"], d["q"]["bonne"])
        if ph == "ecrire" and self.type == "menteur":
            return self._delai_robot(r, MANCHES["menteur"]["t_ecrire"]), lambda: self._mensonge_robot()
        if ph != "question" or not s or not self.q:
            return None
        if self.type == "paillettes":                  # plusieurs actions par question : voir _course_robots, compte par compte
            return None
        duree = MANCHES[self.type]["t"]
        delai = self._delai_robot(r, duree)

        # ── cas particuliers ──
        if self.type == "roi":
            # Dans son camp, un robot laisse les humains décider (et gagne avec eux). Camp sans humain : un seul robot joue
            # pour lui (le roi seul, s'il est robot, joue donc toujours).
            camp = [x for x in self.joueurs.values() if self.camp(x["id"]) == self.camp(moi)]
            if any(not x["robot"] for x in camp) or moi != min(x["id"] for x in camp):
                return None
        if self.type == "tiroir":
            return self._plan_tiroir(r, duree)
        if self.type == "menteur":                     # jamais son propre mensonge
            mien = [o["id"] for o in self.q["options"] if moi in o["auteurs"]]
            return delai, lambda: self._choix_robot(r, s["options"], self.q["bonne"], mien)
        if self.type == "lettres" and s.get("devoile"):
            # répond quand une certaine part du texte est dévoilée
            d = s["devoile"]
            delai = min(duree * FIN_ROBOT, (d["depart"] + d["pas"] * len(d["lettres"])) * random.uniform(*r["lettres"]))
            return delai, lambda: self._choix_robot(r, s["options"], self.q["bonne"])
        if self.type == "flou":                        # répond quand l'image est assez nette pour lui
            return min(duree * FIN_ROBOT, T_FLOU * random.uniform(*r["lettres"])), lambda: self._choix_robot(r, s["options"], self.q["bonne"])
        if self.type == "pesee" or s["type"] == "nombre":
            verite = self.q["brut"].get("answer") if isinstance(self.q.get("brut"), dict) else None
            return (delai, lambda: self._estimation_robot(r, verite)) if isinstance(verite, (int, float)) else None

        # ── comportement générique, selon le type de saisie ──
        if self.type == "solo":
            sienne = self._question_de(moi)
            return (delai, lambda: self._choix_robot(r, sienne["options"], sienne["bonne"])) if sienne else None
        if s["type"] == "choix":
            if s.get("joueurs"):                       # « Qui dans le salon ? » : un autre joueur, au hasard
                return delai, lambda: self._choix_robot(r, s["options"], None, (moi,))
            return delai, lambda: self._choix_robot(r, s["options"], self.q.get("bonne"))
        if s["type"] == "ordre":                       # s'il sait : l'ordre exact ; sinon un autre ordre (0 à 2 bien placés)
            ids = [o["id"] for o in s["options"]]
            bonne = list(self.q["bonne"]) if isinstance(self.q.get("bonne"), list) else None

            def ordre():
                if bonne and random.random() < r["sait"]:
                    return list(bonne)
                v = list(ids)
                random.shuffle(v)
                while bonne and len(v) > 1 and v == bonne:
                    random.shuffle(v)
                return v
            return delai, ordre
        return None                                    # saisie inconnue des robots : voir outils/test_robots.py

    def _cible_robot(self, r, moi, exclus=()):
        """Un défi lancé par un robot : la première place (chance r["vise_premier"]), sinon un autre joueur au hasard
        (jamais lui-même ni un joueur d'« exclus », par exemple les autres braqueurs)."""
        autres = [i for i in self.classement() if i != moi and i not in exclus]
        if not autres:
            return None
        return autres[0] if random.random() < r.get("vise_premier", 0) else random.choice(autres)

    def _estimation_robot(self, r, verite):
        """La Pesée : la vérité multipliée par une erreur aléatoire, arrondie comme le ferait un humain (2 ou 3 chiffres)."""
        e = r["pesee"]
        x = verite * (2 ** random.uniform(-1, 1) if e == "x2" else 1 + random.uniform(-e, e))
        if abs(x) < 1:
            return round(x, 2)
        if abs(x) < 20:
            return int(round(x))
        chiffres = random.choice((2, 2, 3))
        return int(round(x, chiffres - 1 - int(math.floor(math.log10(abs(x))))))

    def _plan_tiroir(self, r, duree):
        """Le Tiroir : le robot trouve au k-ième indice (chances r["tiroir"]) et tape la réponse exacte de la banque,
        peu après la sortie de cet indice. Sinon : une autre réponse fausse plausible vers la fin, ou rien."""
        brut, x, k = self.q["brut"], random.random(), None
        for i, p in enumerate(r["tiroir"]):
            x -= p
            if x < 0:
                k = i + 1
                break
        faux = self._faux_tiroir(brut)
        if k:
            delai = min(duree * FIN_ROBOT, (k - 1) * T_INDICE + random.uniform(2, 6))
            # pressé avant d'avoir vu l'indice qui l'aurait mis sur la voie : il tente sa réponse fausse
            return delai, lambda: brut["reponse"] if self.n_indices() >= k else faux
        if faux is None or random.random() < 0.5:
            return None
        return min(duree * FIN_ROBOT, (len(POINTS_TIROIR) - 1) * T_INDICE + random.uniform(1, 6)), lambda: faux

    def _faux_tiroir(self, brut):
        """Une réponse fausse plausible : la réponse d'une autre entrée de la même catégorie (sinon de n'importe laquelle)."""
        autres = [q for q in self.banques.get("tiroir", []) if not tiroir_juste(q["reponse"], brut)]
        meme = [q for q in autres if q["categorie"] == brut["categorie"]]
        return random.choice(meme or autres)["reponse"] if autres else None

    def _mensonge_robot(self):
        """Le Menteur : un mensonge pioché dans « mensonges_robot » (sinon dans les leurres), jamais la vraie réponse,
        jamais un mensonge déjà écrit. Les mensonges_robot égaux à un leurre sont écartés (le leurre pourrait être affiché
        aussi). Pris dans les leurres, on part des derniers : _menteur_options complète avec les premiers ; s'il tombe sur
        un leurre affiché, les deux sont de toute façon fusionnés en une seule proposition."""
        brut, maxi = self.q["brut"], self.saisie.get("max", 40)
        deja = {sans_article(brut["vrai"])} | {sans_article(x["mensonge"]) for x in self.joueurs.values() if x["mensonge"]}
        leurres = {sans_article(x) for x in brut["leurres"]}
        ok = lambda m: _texte(m, maxi) and sans_article(m) and sans_article(m) not in deja
        propres = [m for m in (brut.get("mensonges_robot") if isinstance(brut.get("mensonges_robot"), list) else [])
                   if ok(m) and sans_article(m) not in leurres]
        m = random.choice(propres) if propres else next((m for m in reversed(brut["leurres"]) if ok(m)), None)
        return m and self._a_la_main(m, ok)

    @staticmethod
    def _a_la_main(m, ok):
        """Un mensonge de robot écrit comme par un humain au téléphone (21 décembre 2026 : pas trop « harmonisé ») :
        parfois sans l'article du début, parfois sans majuscule. Jamais au point de redevenir la vérité (ok)."""
        v = m
        if random.random() < 0.45:
            v = re.sub(ARTICLE_TETE, "", v, count=1) or v
        if random.random() < 0.35 and v[:1].isupper() and v[1:2].islower():
            v = v[0].lower() + v[1:]
        return v if ok(v) else m


JEU = None              # mode local : la partie unique
ADRESSE = ""            # mode local : l'adresse des téléphones (QR code)
TYPES_MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
              ".css": "text/css; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg",
              ".mp4": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml"}

# ───────────── Le jeu en ligne (une salle par code) ─────────────
# Activé par QUIZ_EN_LIGNE=1 (ou --en-ligne). Sans cela, rien ne change : une salle implicite, mêmes adresses, mémoire sur disque.
# En ligne : accueil sur « / », télé sur /s/CODE, téléphones sur /r/CODE, API sous /api/s/CODE/… ; aucune écriture sur disque.
EN_LIGNE = os.environ.get("QUIZ_EN_LIGNE", "") not in ("", "0") or "--en-ligne" in sys.argv
URL_PUBLIQUE = os.environ.get("QUIZ_URL_PUBLIQUE", "").strip().rstrip("/")    # pour le QR code ; sinon déduite de la requête
MAX_SALLES = 20                  # salles ouvertes en même temps, au maximum
T_ACTIVITE = 15 * 60            # /activite : une salle à l'accueil compte comme occupée si une action date de moins de 15 min
T_INACTIF = 2 * 3600             # une salle sans aucune action (POST) depuis 2 h est supprimée ; le sondage ne compte pas
CREATIONS_IP = (6, 600)          # au plus 6 créations de salle par adresse IP en 10 minutes (ne ferme jamais rien)
LETTRES_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"    # sans 0/O ni 1/I
LONGUEUR_CODE = 4
NOM_MAX = 14                     # comme _nom_unique ; au-delà de NOM_ILLISIBLE caractères envoyés, on refuse
NOM_ILLISIBLE = 40
EN_TETE_PROPRIO = "X-Quiz-Proprio"   # le jeton secret de l'animateur (créateur de la salle), jamais dans l'URL
# Routes POST de l'API d'une salle (/api/s/CODE/<route>). Toute autre est inconnue (404).
ROUTES_JOUEURS = ("rejoindre", "repondre")                 # ouvertes à tous les téléphones
ROUTES_PILOTAGE = ("lancer", "config", "passer", "finir_manche", "pause", "voix_finie", "lobby", "retirer", "robot", "supprimer",
                   "memoire")
ROUTES_LECTURE = ("etat", "flux")                          # routes GET : l'état (sondage) ou le flux poussé (SSE)
# ↑ en ligne : jeton de l'animateur obligatoire. lancer, config (réglages), passer (générique, intro, pause), finir_manche,
#   pause (mettre en pause / reprendre), voix_finie (la télé : Jean-Mi a fini la réplique de l'écran), lobby (retour à l'accueil / rejouer), retirer (un joueur), robot (ajouter / retirer), supprimer (fermer la salle).
#   En local, aucun jeton (comme avant) et « supprimer » n'existe pas.
BANQUES = None
# Petit filtre de grossièretés pour les noms affichés sur la télé : mots entiers (après accents, casse et chiffres-lettres
# retirés), plus quelques racines sans ambiguïté cherchées dans le nom collé.
GROS_MOTS = {"con", "cons", "conne", "connard", "connasse", "pute", "putes", "salope", "salaud", "encule", "enculer",
             "enfoire", "merde", "bite", "couille", "couilles", "chier", "nique", "niquer", "batard", "bouffon", "pd",
             "fdp", "ntm", "tg", "pede", "tapette", "nazi", "hitler", "fuck", "shit", "bitch", "dick", "cunt", "nigger",
             "negre", "bougnoule", "youpin", "pouffiasse", "petasse", "trouduc", "zizi", "cul", "sexe", "porno"}
RACINES_GROSSES = ("connard", "connass", "salope", "encul", "enfoir", "pouffias", "petasse", "fuck", "bitch", "nigg",
                   "bougnoul", "youpin", "hitler", "porno", "batard")   # pas « nique » : Monique, Dominique…
CHIFFRES_LETTRES = str.maketrans("0134578@$", "oieastbas")


def nom_grossier(nom):
    s = unicodedata.normalize("NFD", str(nom).lower().translate(CHIFFRES_LETTRES))
    s = "".join(c for c in s if not unicodedata.combining(c))
    mots = re.findall(r"[a-z]+", s)
    colle = "".join(mots)
    return any(m in GROS_MOTS for m in mots) or any(r in colle for r in RACINES_GROSSES)


class Salle:
    def __init__(self, code, proprio, t, deja=None, themes_off=None, vitesse=None, lecture=None, anecdotes=None, farces=None):
        self.code, self.proprio = code, proprio
        # Rien sur le disque du serveur. Les questions déjà posées sont gardées par le navigateur de la télé (localStorage
        # « quiz_deja ») : il les envoie en créant la salle et les relit par la route « memoire » pendant la partie.
        # Pareil pour les thèmes décochés et la vitesse (localStorage « quiz_themes », « quiz_vitesse »).
        self.jeu = Jeu(BANQUES, memoire=False, deja=deja)
        if themes_off:
            self.jeu.regler({"themes_off": themes_off}, sauver=False)      # illisible : refusé, tout reste coché
        if vitesse:
            self.jeu.regler({"vitesse": vitesse}, sauver=False)
        if lecture is True:
            self.jeu.regler({"lecture": True}, sauver=False)
        if anecdotes is False:
            self.jeu.regler({"anecdotes": False}, sauver=False)
        if farces is False:
            self.jeu.regler({"farces": False}, sauver=False)
        self.cree = self.vu = t


class Salles:
    """Les salles ouvertes. Une salle = un Jeu + le jeton secret de son animateur. Verrou propre (chaque Jeu a le sien)."""

    def __init__(self):
        self.verrou = threading.Lock()
        self.salles = {}              # code -> Salle
        self.creations = {}           # adresse IP -> heures des dernières créations

    def _purger(self, t):
        for code in [c for c, s in self.salles.items() if t - s.vu > T_INACTIF]:
            del self.salles[code]
        for ip in [i for i, h in self.creations.items() if all(t - x >= CREATIONS_IP[1] for x in h)]:
            del self.creations[ip]

    def creer(self, ip, ancien="", deja=None, themes_off=None, vitesse=None, lecture=None, anecdotes=None, farces=None):
        """Rend (code, jeton, erreur). ancien : le jeton que ce navigateur avait déjà ; sa salle est fermée.
        Le jeton est toujours neuf et tiré par le serveur : un jeton inventé par le client ne sert à rien."""
        t = time.time()
        with self.verrou:
            self._purger(t)
            recentes = [h for h in self.creations.get(ip, []) if t - h < CREATIONS_IP[1]]
            if len(recentes) >= CREATIONS_IP[0]:
                return None, None, "Trop de salles créées depuis cette connexion. Réessayez dans quelques minutes."
            if ancien:                                 # une salle par navigateur : la nouvelle remplace l'ancienne
                for code in [c for c, s in self.salles.items() if self._est(s, ancien)]:
                    del self.salles[code]
            if len(self.salles) >= MAX_SALLES:
                return None, None, ("Toutes les salles sont occupées (%d au maximum). Réessayez un peu plus tard, "
                                    "ou téléchargez le jeu pour jouer sans internet." % MAX_SALLES)
            code = None
            while not code or code in self.salles:
                code = "".join(secrets.choice(LETTRES_CODE) for _ in range(LONGUEUR_CODE))
            jeton = secrets.token_urlsafe(24)
            self.salles[code] = Salle(code, jeton, t, deja, themes_off, vitesse, lecture, anecdotes, farces)
            self.creations[ip] = recentes + [t]
            return code, jeton, None

    def trouver(self, code):
        with self.verrou:
            self._purger(time.time())
            return self.salles.get(str(code).upper())

    @staticmethod
    def _est(salle, jeton):
        return bool(jeton) and secrets.compare_digest(str(salle.proprio).encode("utf-8"), str(jeton).encode("utf-8"))

    def proprio(self, salle, jeton):
        return self._est(salle, jeton)

    def supprimer(self, code, jeton):
        """Seul le jeton du créateur ferme sa salle. Rend une erreur ou None."""
        with self.verrou:
            s = self.salles.get(str(code).upper())
            if not s:
                return "Cette salle n'existe plus."
            if not self._est(s, jeton):
                return "Seule la télé qui a créé la salle peut la fermer."
            del self.salles[s.code]
            return None


SALLES = Salles()


# ───────────── Le flux d'état poussé (Server-Sent Events, GET /api/flux ou /api/s/CODE/flux) ─────────────
# Le temps du jeu n'avance qu'avec avancer(). Tant qu'au moins un flux est ouvert sur un jeu, un minuteur (un fil par jeu)
# l'appelle toutes les T_TIC_FLUX secondes et compare l'état public sérialisé (sans « maintenant ») ; s'il a changé, il
# augmente la version et réveille les flux (Condition construite sur jeu.verrou). Chaque POST (_action) réveille aussi
# tout de suite. Chaque flux recalcule alors SON état (jeton du téléphone) et ne l'envoie que s'il diffère du dernier envoyé,
# plus un battement toutes les T_BATTEMENT s (état complet, « maintenant » à neuf). Le minuteur s'arrête avec le dernier
# flux du jeu ; il ne touche jamais Salle.vu : un flux ouvert ne garde pas une salle en vie (T_INACTIF ne compte que les POST).
# Les pages gardent le sondage (/etat) en repli : refus (503 au-delà des plafonds), coupure ou flux muet.
MAX_FLUX_JEU = 30          # flux ouverts sur un même jeu (une salle) ; au-delà : 503, la page sonde
MAX_FLUX = 400             # flux ouverts sur tout le serveur
T_TIC_FLUX = 0.05          # le minuteur fait avancer le jeu toutes les 50 ms
T_BATTEMENT = 2.0          # un état complet au moins toutes les 2 s, précédé du commentaire « : ping »
T_VERIF_SALLE = 0.5        # un flux vérifie au moins aussi souvent que sa salle existe toujours
T_ECRITURE_FLUX = 10       # écriture bloquée 10 s, ou (Linux) 20 s sans accusé de réception : connexion morte, flux fermé


class Diffusion:
    """Le minuteur et la version de l'état d'un jeu, partagés par tous ses flux."""

    def __init__(self, jeu):
        self.jeu = jeu
        self.cond = threading.Condition(jeu.verrou)    # le verrou du jeu : wait() le relâche
        self.version = 0
        self.signature = None
        self.n = 0                                      # flux ouverts (sous VERROU_FLUX)


DIFFUSIONS = {}                 # jeu -> Diffusion
VERROU_FLUX = threading.Lock()
N_FLUX = [0]                    # flux ouverts, tous jeux confondus


def signature(e):
    """L'état sérialisé, sans l'heure du serveur (qui change à chaque appel)."""
    return json.dumps({k: v for k, v in e.items() if k != "maintenant"}, ensure_ascii=False, default=str)


def ouvrir_diffusion(jeu):
    """Compte un flux de plus sur ce jeu (démarre son minuteur au besoin). None si un plafond est atteint."""
    with VERROU_FLUX:
        d = DIFFUSIONS.get(jeu)
        if N_FLUX[0] >= MAX_FLUX or (d and d.n >= MAX_FLUX_JEU):
            return None
        if not d:
            d = DIFFUSIONS[jeu] = Diffusion(jeu)
            threading.Thread(target=_minuteur, args=(d,), daemon=True, name="minuteur").start()
        d.n += 1
        N_FLUX[0] += 1
        return d


def fermer_diffusion(d):
    with VERROU_FLUX:
        d.n -= 1
        N_FLUX[0] -= 1


def reveiller(jeu):
    """Après une action (le verrou du jeu est tenu) : les flux de ce jeu recalculent tout de suite."""
    d = DIFFUSIONS.get(jeu)
    if d:
        d.version += 1
        d.cond.notify_all()


def _minuteur(d):
    while True:
        with VERROU_FLUX:
            if d.n <= 0:                                # plus aucun flux : le minuteur s'arrête
                if DIFFUSIONS.get(d.jeu) is d:
                    del DIFFUSIONS[d.jeu]
                return
        try:
            with d.cond:
                d.jeu.avancer()
                sig = signature(d.jeu.etat("", ""))
                if sig != d.signature:
                    d.signature = sig
                    d.version += 1
                    d.cond.notify_all()
        except Exception as x:                          # une erreur passagère ne doit pas laisser les flux sans minuteur
            print("Minuteur du flux :", repr(x), file=sys.stderr, flush=True)
        time.sleep(T_TIC_FLUX)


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

    def _rediriger(self, ou):
        self.send_response(302)
        self.send_header("Location", ou)
        self.send_header("Content-Length", "0")
        self.end_headers()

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
        # En ligne, les voix (19 Mo) et three.js restent en cache une journée : sinon tout est retéléchargé en 4G à
        # chaque partie. Le reste (pages, scripts du jeu) n'est jamais mis en cache, pour qu'une mise à jour serve tout de suite.
        lourd = chemin.suffix in (".mp3", ".ogg", ".wav", ".png", ".jpg", ".webp") or chemin.name == "three.min.js"
        self.send_header("Cache-Control", "public, max-age=86400" if EN_LIGNE and lourd else "no-store")
        self.end_headers()
        try:
            self.wfile.write(corps)
        except ConnectionError:      # le navigateur abandonne souvent une lecture audio en route
            pass

    # ── en ligne : d'où vient la requête, et l'adresse publique pour le QR code ──
    def _ip(self):
        """Derrière Railway, le premier élément de X-Forwarded-For ; sinon l'adresse de la connexion."""
        xff = self.headers.get("X-Forwarded-For", "")
        return xff.split(",")[0].strip() or self.client_address[0]

    def _url_publique(self):
        if URL_PUBLIQUE:
            return URL_PUBLIQUE
        if os.environ.get("RAILWAY_PUBLIC_DOMAIN"):
            return "https://" + os.environ["RAILWAY_PUBLIC_DOMAIN"]
        proto = self.headers.get("X-Forwarded-Proto", "http").split(",")[0].strip() or "http"
        return "%s://%s" % (proto, self.headers.get("Host", "localhost:%d" % PORT))

    def do_GET(self):
        u = urlparse(self.path)
        if u.path.startswith("/web/"):
            return self._fichier(u.path[5:])
        if u.path == "/stats":                       # statistiques : clé QUIZ_STATS_CLE (en-tête ou formulaire), sinon 404
            return stats.page_http(self)
        if u.path == "/activite" and EN_LIGNE:
            return self._activite()
        if EN_LIGNE:
            return self._get_en_ligne(u)
        if u.path == "/":
            return self._fichier("ecran.html")
        if u.path in ("/jouer", "/jouer/"):
            return self._fichier("telephone.html")
        if u.path == "/demo":
            return self._fichier("demo.html")
        if u.path in ["/api/" + r for r in ROUTES_LECTURE]:
            jeton = (parse_qs(u.query).get("jeton") or [""])[0]
            fabriquer = lambda: self._etat(JEU, jeton, ADRESSE)
            return self._flux(JEU, fabriquer) if u.path.endswith("/flux") else self._json(fabriquer())
        self.send_error(404)

    @staticmethod
    def _etat(jeu, jeton, adresse, salle=None):
        """L'état vu par ce jeton : le même objet pour /etat et pour le flux."""
        with jeu.verrou:
            jeu.avancer()
            e = jeu.etat(jeton, adresse)
        if salle:
            e["salle"] = salle.code
        return e

    def _flux(self, jeu, fabriquer, salle=None):
        """Server-Sent Events : l'état complet dès qu'il change, et au moins toutes les T_BATTEMENT s.
        salle (en ligne) : le flux se ferme, après un dernier {"ferme": true}, dès que la salle n'existe plus.
        Jamais d'écriture sur la connexion en tenant le verrou du jeu."""
        d = ouvrir_diffusion(jeu)
        if not d:
            return self._json({"erreur": "Trop de connexions ouvertes : la page interroge le serveur à la place."}, 503)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("X-Accel-Buffering", "no")          # derrière un proxy (Railway) : pas de mise en tampon
            self.end_headers()
            self.connection.settimeout(T_ECRITURE_FLUX)
            if hasattr(socket, "TCP_USER_TIMEOUT"):           # Linux : un téléphone disparu (sans fermer) est lâché en 20 s
                self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, T_ECRITURE_FLUX * 2000)
            self.wfile.write(b"retry: 3000\n\n")
            vue, dernier, t_envoi = -1, None, -T_BATTEMENT
            while not self._raccroche():
                if salle and SALLES.trouver(salle.code) is not salle:     # fermée, expirée ou remplacée (sans toucher à vu)
                    self.wfile.write(b'data: {"ferme": true}\n\n')
                    return
                with d.cond:
                    reste = T_BATTEMENT - (time.monotonic() - t_envoi)
                    if d.version == vue and reste > 0:
                        d.cond.wait(min(reste, T_VERIF_SALLE))
                    nouvelle, vue = d.version != vue, d.version
                battement = time.monotonic() - t_envoi >= T_BATTEMENT
                if not nouvelle and not battement:
                    continue
                e = fabriquer()
                sig = signature(e)
                if sig == dernier and not battement:
                    continue
                dernier, t_envoi = sig, time.monotonic()
                corps = "data: " + json.dumps(e, ensure_ascii=False) + "\n\n"
                self.wfile.write(((": ping\n" if battement else "") + corps).encode("utf-8"))
        except OSError:                  # connexion fermée par le navigateur, ou morte (écriture bloquée T_ECRITURE_FLUX s)
            pass
        finally:
            fermer_diffusion(d)
            self.close_connection = True

    def _get_en_ligne(self, u):
        if u.path == "/":
            return self._fichier("accueil.html")
        if u.path == "/api/avis":                   # la boîte à idées est-elle ouverte ?
            return self._json({"ouverte": avis.ouverte()})
        m = re.match(r"^/([sr])/([A-Za-z0-9]{%d})/?$" % LONGUEUR_CODE, u.path)
        if m:
            code = m.group(2).upper()
            if not SALLES.trouver(code):
                return self._rediriger("/?introuvable=" + code)
            if m.group(2) != code or u.path.endswith("/"):
                return self._rediriger("/%s/%s" % (m.group(1), code))
            return self._fichier("ecran.html" if m.group(1) == "s" else "telephone.html")
        m = re.match(r"^/api/s/([A-Za-z0-9]+)/(%s)$" % "|".join(ROUTES_LECTURE), u.path)
        if m:
            s = SALLES.trouver(m.group(1))
            flux = m.group(2) == "flux"
            if not s:                                    # 200 et un drapeau : les pages retournent à l'accueil
                return self._flux_ferme() if flux else self._json({"ferme": True})
            jeton = (parse_qs(u.query).get("jeton") or [""])[0]
            adresse = "%s/r/%s" % (self._url_publique(), s.code)
            fabriquer = lambda: self._etat(s.jeu, jeton, adresse, s)
            return self._flux(s.jeu, fabriquer, s) if flux else self._json(fabriquer())
        if u.path in ("/jouer", "/jouer/"):
            return self._rediriger("/")
        self.send_error(404)

    def _raccroche(self):
        """Le navigateur a fermé la connexion du flux (il n'envoie jamais rien d'autre : lisible = fermée)."""
        try:
            return bool(select.select([self.connection], [], [], 0)[0]) and not self.connection.recv(1, socket.MSG_PEEK)
        except OSError:
            return True

    def _flux_ferme(self):
        corps = b'data: {"ferme": true}\n\n'
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _lire(self):
        # Créer une salle : la télé envoie aussi les questions déjà posées chez elle (13 octets chacune).
        n = min(int(self.headers.get("Content-Length") or 0), 400000 if self.path == "/api/salle" else 10000)
        d = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(d, dict):
            raise ValueError
        return d

    def _activite(self):
        """GET /activite (en ligne, clé QUIZ_STATS_CLE dans l'en-tête X-Quiz-Stats-Cle, sinon 404) : y a-t-il des gens en
        train de jouer ? Sert à ne jamais redéployer (git push sur main) pendant une partie : les salles sont en mémoire et
        seraient perdues. Une salle est « occupée » si un écran y est connecté (flux ouvert) et qu'elle est en pleine partie,
        ou qu'elle a eu une action depuis moins de T_ACTIVITE (des joueurs qui arrivent à l'accueil)."""
        cle = stats.cle_admin()
        donnee = self.headers.get(stats.EN_TETE_CLE, "")
        if not cle or not donnee or not secrets.compare_digest(donnee.encode("utf-8"), cle.encode("utf-8")):
            if donnee:
                time.sleep(0.5)
            self.send_error(404)
            return
        t, salles = time.time(), []
        with SALLES.verrou:
            liste = list(SALLES.salles.values())
        for s in liste:
            d = DIFFUSIONS.get(s.jeu)
            ecrans = d.n if d else 0
            phase = s.jeu.phase
            humains = sum(1 for j in s.jeu.joueurs.values() if not j["robot"])
            inactif = round(t - s.vu)
            occupee = ecrans > 0 and (phase not in ("lobby", "final") or inactif < T_ACTIVITE)
            salles.append({"phase": phase, "humains": humains, "ecrans": ecrans, "inactif_s": inactif, "occupee": occupee})
        return self._json({"occupees": sum(1 for x in salles if x["occupee"]), "salles": salles})

    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/stats":                       # formulaire de la clé (pas du JSON)
            return stats.page_http(self)
        try:
            d = self._lire()
        except (ValueError, UnicodeDecodeError):
            return self._json({"erreur": "Requête illisible."}, 400)
        if EN_LIGNE:
            return self._post_en_ligne(u, d)
        action = u.path[5:] if u.path.startswith("/api/") else ""
        if action not in ROUTES_JOUEURS + ROUTES_PILOTAGE or action == "supprimer":
            return self._json({"erreur": "Inconnu."}, 404)
        self._action(JEU, action, d)              # en local : pas de jeton d'animateur (comme toujours)

    def _post_en_ligne(self, u, d):
        jeton = self.headers.get(EN_TETE_PROPRIO, "") or str(d.get("proprio", "") or "")
        if u.path == "/api/salle":                  # créer une salle (et fermer celle que ce navigateur avait déjà)
            code, nouveau, err = SALLES.creer(self._ip(), jeton, d.get("deja"), d.get("themes_off"), d.get("vitesse"), d.get("lecture"),
                                              d.get("anecdotes"), d.get("farces"))
            if err:
                return self._json({"erreur": err}, 429 if "connexion" in err else 503)
            return self._json({"ok": True, "code": code, "proprio": nouveau})
        if u.path == "/api/avis":                   # un commentaire laissé sur l'accueil (voir avis.py)
            code, rep = avis.ajouter(d, self._ip())
            return self._json(rep, code)
        m = re.match(r"^/api/s/([A-Za-z0-9]+)/([a-z_]+)$", u.path)
        if not m or m.group(2) not in ROUTES_JOUEURS + ROUTES_PILOTAGE:
            return self._json({"erreur": "Inconnu."}, 404)
        action = m.group(2)
        if action == "supprimer":
            s = SALLES.trouver(m.group(1))
            err = SALLES.supprimer(m.group(1), jeton)
            if s and not err:
                with s.jeu.verrou:
                    reveiller(s.jeu)               # ses flux envoient {"ferme": true} tout de suite
            return self._json({"erreur": err}, 403) if err else self._json({"ok": True})
        s = SALLES.trouver(m.group(1))
        if not s:
            return self._json({"erreur": "Cette salle est fermée.", "ferme": True}, 404)
        if action in ROUTES_PILOTAGE and not SALLES.proprio(s, jeton):
            return self._json({"erreur": "Seule la télé qui a créé la salle peut la piloter."}, 403)
        if action == "rejoindre":
            nom = str(d.get("nom", ""))
            if len(nom) > NOM_ILLISIBLE:
                return self._json({"erreur": "Prénom trop long (%d lettres au plus)." % NOM_MAX}, 400)
            if nom_grossier(nom):
                return self._json({"erreur": "Ce prénom s'affiche sur la télé : choisissez-en un autre."}, 400)
            d["nom"] = nom[:NOM_MAX]
        s.vu = time.time()                          # activité : seulement les actions, jamais le sondage
        self._action(s.jeu, action, d)

    def _action(self, jeu, action, d):
        """Les mêmes actions en local et dans une salle en ligne (le contrôle du jeton est fait avant)."""
        with jeu.verrou:
            jeu.avancer()
            err, extra = None, {}
            if action == "rejoindre":
                jeton, err = jeu.rejoindre(d.get("nom", ""), d.get("jeton", ""), d.get("avatar"))
                extra = {"jeton": jeton}
            elif action == "repondre":
                err = jeu.repondre(d.get("jeton", ""), d.get("valeur", ""), d.get("ecoule"))
            elif action == "lancer":
                err = jeu.lancer(d.get("regies"))
            elif action == "config":
                err = jeu.regler(d)
            elif action == "passer":
                jeu.passer()
            elif action == "finir_manche":
                jeu.pause(False)
                jeu.finir_manche()
            elif action == "pause":
                err = jeu.pause(bool(d.get("pause")))
            elif action == "voix_finie":
                jeu.voix_finie(d.get("phase"), d.get("debut"))
            elif action == "lobby":
                jeu.retour_lobby()
            elif action == "retirer":
                err = jeu.retirer(d.get("id"))
            elif action == "robot":
                err, extra = jeu.api_robot(d)
            elif action == "memoire":
                extra = {"deja": jeu.deja}
            else:
                return self._json({"erreur": "Inconnu."}, 404)
            reveiller(jeu)                         # les flux de ce jeu recalculent sans attendre le minuteur
        if err:
            return self._json({"erreur": err}, 400)
        self._json(dict({"ok": True}, **extra))


OUVRIR_ECRAN = webbrowser.open    # lanceur.py (l'exécutable) le remplace : écran en plein écran, son sans clic


def main():
    global JEU, ADRESSE, PORT, BANQUES
    print("=" * 56)
    print("  LE GRAND QUIZ DU SALON" + ("  (en ligne)" if EN_LIGNE else ""))
    BANQUES = charger_banques()
    if ESSAI:
        print("  Essai       : droit à la remise des prix (%s)" % ESSAI if ESSAI in ESSAIS_PODIUM else
              "  Essai       : la partie commence par la surprise « %s »" % MANCHES[ESSAI]["nom"] if ESSAI in SURPRISES else
              "  Essai       : le tableau (chaton ou licorne) à la fin de la première manche" if ESSAI == "tableau" else
              "  Essai       : le pouvoir de farceur à la fin de la première manche" if ESSAI == "farceur" else
              "  Essai       : une farce à la première place, à chaque question (QCM, intrus, vrai ou faux, l'autre)" if ESSAI == "farces" else
              "  Essai       : une anecdote dès la première question de chaque manche qui en a (sauf en vitesse rapide)" if ESSAI == "anecdote" else
              "  Essai       : la partie commence par « %s »" % MANCHES[ESSAI]["nom"] if ESSAI in MANCHES else
              "  ! --essai %s : manche inconnue (%s)" % (ESSAI, ", ".join(list(MANCHES) + list(ESSAIS_PODIUM) + ["anecdote", "tableau", "farces", "farceur"])))
    base_stats = stats.configurer(stats.chemin_par_defaut(DONNEES, EN_LIGNE))
    if EN_LIGNE:
        avis.configurer(base_stats)
        PORT = int(os.environ.get("PORT") or PORT)       # Railway fournit PORT
    else:
        JEU = Jeu(BANQUES, memoire="--sans-memoire" not in sys.argv)
        ADRESSE = "http://%s:%d/jouer" % (ip_locale(), PORT)
    try:
        serveur = ThreadingHTTPServer(("0.0.0.0", PORT), Requete)
    except OSError as e:
        raise SystemExit("Impossible d'ouvrir le port %d (%s). Le jeu tourne peut-être déjà." % (PORT, e))
    serveur.daemon_threads = True
    if EN_LIGNE:
        print("  Accueil     : port %d (QR code : %s)" % (PORT, URL_PUBLIQUE or "adresse déduite de la requête"))
        print("  Salles      : %d au plus, fermées après %d h sans action" % (MAX_SALLES, T_INACTIF // 3600))
    else:
        print("  Écran télé  : http://localhost:%d/" % PORT)
        print("  Téléphones  : %s" % ADRESSE)
    print("  Statistiques: %s" % (base_stats or "désactivées"))
    print("  (fermez cette fenêtre pour arrêter le jeu)" if EMBALLE else "  (Ctrl+C pour arrêter)")
    print("=" * 56, flush=True)
    if "--sans-navigateur" not in sys.argv and not EN_LIGNE:
        threading.Timer(0.6, lambda: OUVRIR_ECRAN("http://localhost:%d/" % PORT)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nÀ bientôt !")


if __name__ == "__main__":
    main()
