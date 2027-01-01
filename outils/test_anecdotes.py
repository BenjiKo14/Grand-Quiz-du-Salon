"""Les anecdotes de Clari-Minette (server.py, bloc « Les anecdotes »), avec une fausse horloge et de fausses voix.

Usage : python outils/test_anecdotes.py [--longue]     (--longue : la même télé pendant 1 500 parties, pour voir quand elles reviennent)
Cas : données bien reliées ; des centaines de parties aux trois vitesses (fréquence, place, jamais deux de suite, ni doublon ni tournure
répétée, thèmes toujours variés, aucune fuite avant la révélation) ; durées avec et sans voix, voix_finie, pause ; vitesse et case
changées en pleine partie ; choix retenu d'une salle à l'autre ; « --essai anecdote ».
"""
import collections
import io
import json
import os
import random
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [5000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC
LISTE = json.loads((server.DOSSIER_QUESTIONS / "anecdotes.json").read_text(encoding="utf-8"))
SONS = {str(a["id"]): dict({"cm": 5 + a["id"] % 7}, **({"jm": 2 + a["id"] % 3} if a["jeanmi"] else {})) for a in LISTE}


def nouveau(banques, vitesse="normale", **config):
    jeu = server.Jeu(banques, memoire=False)
    for i in range(4):
        jeu.rejoindre("H%d" % i, "")
    assert jeu.regler(dict({"vitesse": vitesse}, **config)) is None
    return jeu


def partie(jeu, fuites=True):
    """Joue une partie entière, sans réponse. Rend [(type, numéro de manche, i_q, anecdote ou None, question)] dans l'ordre."""
    assert jeu.lancer() is None
    suite, avant = [], None
    while jeu.phase not in ("prix", "final"):
        if (jeu.phase, jeu.debut) != avant:
            avant = (jeu.phase, jeu.debut)
            if jeu.phase == "reveal":
                suite.append((jeu.type, jeu.i_manche, jeu.i_q, jeu.anecdote, jeu.q["brut"]))
            if fuites:
                e = jeu.etat("", "x")
                assert (e["anecdote"] is None) if jeu.phase != "reveal" else e["anecdote"] == jeu.anecdote
                prevue = (jeu.q or {}).get("anecdote")
                if prevue and jeu.phase != "reveal":
                    assert prevue["clari"] not in json.dumps(e, ensure_ascii=False), jeu.phase
                assert jeu.phase not in server.PHASES_HOLDUP or e["anecdote"] is None
        if jeu.phase == "pause":
            jeu.passer()
        else:
            horloge[0] = max(horloge[0], jeu.fin) + 0.01
            jeu.avancer()
    jeu.retour_lobby()
    return suite


def controler(suite, maxi):
    """Les règles d'une partie ; rend {manche où c'était possible: nombre d'anecdotes}."""
    donnees = [x[3] for x in suite if x[3]]
    ids, intros = [a["id"] for a in donnees], []
    for a in donnees:
        source = next(x for x in LISTE if x["id"] == a["id"])
        if source["intro"] is not None:
            intros.append(source["intro"])
    assert len(set(ids)) == len(ids) and len(set(intros[:12])) == len(intros[:12]), (ids, intros)
    assert not any(a[3] and b[3] for a, b in zip(suite, suite[1:]))          # jamais deux de suite, même d'une manche à l'autre
    par_manche = collections.Counter()
    for type_, manche, _, a, brut in suite:
        if type_ not in server.SANS_ANECDOTE and (type_ == "menteur" or server.MANCHES[type_].get("banque", type_) == "qcm"):
            par_manche[manche] += bool(a)
        else:
            assert a is None, type_
        if a:
            assert brut["q"] in next(x for x in LISTE if x["id"] == a["id"])["questions"]
    assert all(n <= maxi for n in par_manche.values()), par_manche
    return par_manche


def reveler(banques, type_, vitesse="normale", voix=True):
    """La manche type_ jusqu'à une révélation AVEC anecdote."""
    for _ in range(400):
        jeu = nouveau(banques, vitesse, lecture=voix)
        assert jeu.lancer() is None
        jeu.i_manche = 1
        jeu._intro(type_)
        while jeu.phase not in ("vedette", "scores", "prix"):
            if jeu.phase == "reveal" and jeu.anecdote:
                return jeu
            horloge[0] = max(horloge[0], jeu.fin) + 0.001
            jeu.avancer()
    raise AssertionError(type_)


def ecart(jeu):
    return (jeu.fin - jeu.debut) * ACC


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    # 1. Les données : chaque énoncé existe tel quel dans une banque, et une seule fois.
    enonces = collections.Counter(q["q"] for qs in server.banques_distinctes(banques).values() for q in qs if isinstance(q, dict) and "q" in q)
    assert len(LISTE) == len({a["id"] for a in LISTE}) and all(enonces[t] == 1 for t in server.ANECDOTES)
    assert len(server.ANECDOTES) == sum(len(a["questions"]) for a in LISTE)
    assert server.CONFIG_DEFAUT["anecdotes"] is True
    jeu = nouveau(banques)
    types = [t for t in server.MANCHES if jeu._type_a_anecdotes(t)]
    assert set(types) == {"qcm", "menteur", "lettres", "carte", "roi", "duo", "autre"}, types
    server.SONS_ANECDOTES = {}
    assert jeu.etat("", "x")["config"]["anecdotes_possible"] is True and jeu.etat("", "x")["config"]["anecdotes"] is True    # écrites, même sans voix
    server.SONS_ANECDOTES = SONS
    assert jeu.etat("", "x")["config"]["anecdotes_possible"] is True
    print("1. %d anecdotes, %d questions reliées, manches concernées : %s : ok" % (len(LISTE), len(server.ANECDOTES), ", ".join(types)))

    # 2. Beaucoup de parties, chaque télé en jouant plusieurs.
    for vitesse, maxi, n, mini, maxi_taux in (("rapide", 0, 40, 0, 0), ("normale", 1, 200, 0.58, 0.76), ("lente", 2, 200, 1.35, 1.85)):
        total, manches, avec, places, meme, serie = 0, 0, 0, collections.Counter(), 0, 0
        for k in range(n):
            if k % 10 == 0:
                jeu = nouveau(banques, vitesse, lecture=k % 20 == 0)
            suite = partie(jeu)
            m = controler(suite, maxi)
            total, manches, avec = total + sum(m.values()), manches + len(m), avec + sum(1 for x in m.values() if x)
            places.update(x[2] for x in suite if x[3])
            sans = [not x for _, x in sorted(m.items())]
            serie += sum(a and b for a, b in zip(sans, sans[1:]))
            for i in {x[1] for x in suite}:             # la variété des thèmes tient (hors manche au thème choisi)
                f = [server.familles(x[4]) for x in suite if x[1] == i and x[0] not in ("carte", "roi", "qui", "paillettes", "flou", "solo")]
                meme += sum(bool(set(a) & set(b)) for a, b in zip(f, f[1:]))
        assert mini <= total / manches <= maxi_taux, (vitesse, total / manches)
        assert meme == 0, (vitesse, meme)
        if maxi:
            assert serie <= n * 0.05, (vitesse, serie)              # presque jamais deux manches possibles de suite sans anecdote
            assert set(places) == set(range(5)) and max(places.values()) < 0.45 * total, places
        print("2. %s, %d parties : %.2f anecdotes par partie, %.2f manches possibles sur 6, %d %% d'entre elles en ont ; places %s : ok" % (
            vitesse, n, total / n, manches / n, round(100 * avec / manches), [places[i] for i in range(5)]))

    for vitesse in ("normale", "lente"):                # case décochée : aucune, même avec « Lire les questions »
        jeu = nouveau(banques, vitesse, anecdotes=False, lecture=True)
        assert not any(x[3] for _ in range(15) for x in partie(jeu))
    print("   case « Anecdotes » décochée : aucune : ok")

    # 3. Durées. La télé dit la réaction (rep s), puis l'anecdote, puis envoie voix_finie.
    for type_ in types:
        for vitesse in ("normale", "lente"):
            plus = server.VITESSES[vitesse]
            depart = server.T_AUTRE_VERDICT if type_ == "autre" else 0
            mini = server.T_AUTRE_VERDICT + 3 if type_ == "autre" else server.T_REVEAL_MIN_LIRE.get(type_, server.T_REVEAL_MIN)
            for rep in (1.6, 4.5, 7.5):
                jeu = reveler(banques, type_, vitesse)
                a = jeu.etat("", "x")["anecdote"]
                son = SONS[str(a["id"])]
                assert a["voix"] is True and a["cm"] == son["cm"] and a["jm"] == son.get("jm", 0) and bool(a["jm"]) == bool(a["jeanmi"])
                if type_ == "menteur":
                    mini = server.T_REVEAL_MIN_LIRE["menteur"] + server.T_LIRE_MENSONGE * len(jeu.resultat["options"])
                fin_voix = depart + rep + 0.4 + (a["jm"] + 0.3 if a["jm"] else 0) + a["cm"]
                assert ecart(jeu) >= fin_voix + 0.8 - 1e-6, (type_, rep)                          # sans voix_finie : jamais coupée
                debut, fin = jeu.debut, jeu.fin
                horloge[0] = debut + (depart + rep) / ACC                                       # une fin de voix trop tôt : ignorée
                if rep < 7:
                    jeu.voix_finie("reveal", debut)
                    assert jeu.fin == fin or rep >= 0.4 + (a["jm"] + 0.3 if a["jm"] else 0) + a["cm"]
                horloge[0] = debut + fin_voix / ACC
                jeu.voix_finie("reveal", debut)
                assert abs(ecart(jeu) - max(fin_voix + 0.8, mini + plus)) < 1e-6, (type_, vitesse, rep, ecart(jeu))
                jeu.avancer()
                assert jeu.phase == "reveal"
            jeu = reveler(banques, type_, vitesse, voix=False)
            a = jeu.etat("", "x")["anecdote"]
            assert a["voix"] is False and a["jm"] == a["cm"] == 0
            if type_ == "menteur":
                depart = server.T_LIRE_MENSONGE * len(jeu.resultat["options"])
            lire = depart + 3 + len(a["jeanmi"] + a["clari"]) / 14.0
            assert abs(ecart(jeu) - max(lire, server.MANCHES[type_]["t_reveal"] + plus)) < 1e-6      # max, pas somme
            horloge[0] = max(jeu.debut + 4.0 / ACC, (jeu.resultat.get("t_verdict") or 0) + 0.1)
            jeu.voix_finie("reveal", jeu.debut)
            assert ecart(jeu) >= lire - 1e-6 and ecart(jeu) <= max(lire, server.MANCHES[type_]["t_reveal"] + plus) + 1e-6
    jeu = reveler(banques, "qcm")
    reste = jeu.fin - jeu.horloge()
    jeu.pause(True)
    horloge[0] += 500
    jeu.voix_finie("reveal", jeu.debut)
    jeu.avancer()
    jeu.pause(False)
    assert jeu.phase == "reveal" and abs(jeu.fin - jeu.horloge() - reste) < 1e-6
    server.SONS_ANECDOTES = {}
    a = reveler(banques, "qcm").anecdote
    assert a["voix"] is False and a["clari"]                            # case cochée, son absent : écrite seulement
    server.SONS_ANECDOTES = {k: {"cm": v["cm"]} for k, v in SONS.items()}
    assert all(j.anecdote["voix"] is (not j.anecdote["jeanmi"]) for j in (reveler(banques, "qcm") for _ in range(20)))   # il manque la voix de Jean-Mi
    server.SONS_ANECDOTES = SONS
    print("3. durées avec et sans voix, voix_finie, pause, sons absents : ok")

    # 4. Réglages changés en pleine partie.
    jeu = reveler(banques, "qcm", voix=False)
    assert jeu.regler({"lecture": True}) is None and jeu.anecdote["voix"] is False
    assert jeu.regler({"anecdotes": False, "manches": 3}) and jeu.config["anecdotes"] and jeu.config["manches"] == 6
    lire = jeu.fin_anecdote
    assert jeu.regler({"vitesse": "rapide"}) is None and jeu.fin == lire and not jeu.anecdotes_dues      # celle-ci finit, plus d'autres
    while jeu.phase not in ("vedette", "scores"):
        horloge[0] = max(horloge[0], jeu.fin) + 0.01
        jeu.avancer()
        assert jeu.phase != "reveal" or jeu.anecdote is None
    for k in range(80):                                                 # « rapide », ou case décochée, pendant la question : pas d'anecdote
        jeu = nouveau(banques, "lente")
        jeu.lancer()
        jeu._intro("qcm")
        while not (jeu.phase == "question" and jeu.q["anecdote"]) and jeu.phase != "vedette" and jeu.phase != "scores":
            horloge[0] = max(horloge[0], jeu.fin) + 0.01
            jeu.avancer()
        if jeu.phase == "question":
            assert jeu.regler({"vitesse": "rapide"} if k % 2 else {"anecdotes": False}) is None
            horloge[0] = jeu.fin + 0.01
            jeu.avancer()
            assert jeu.phase == "reveal" and jeu.anecdote is None and not jeu.anecdotes_dues
            assert abs(ecart(jeu) - server.MANCHES["qcm"]["t_reveal"] - jeu._t_lire()) < 1e-6
    for _ in range(150):                                                # la vitesse change n'importe quand : les règles tiennent
        jeu, vues, dernier = nouveau(banques, "rapide"), [], None
        jeu.lancer()
        jeu._intro("qcm")
        while jeu.phase not in ("vedette", "scores"):
            if random.random() < 0.4:
                jeu.regler({"vitesse": random.choice(list(server.VITESSES))})
            if jeu.phase == "reveal" and jeu.debut != dernier:
                dernier = jeu.debut
                vues.append(bool(jeu.anecdote))
            horloge[0] = max(horloge[0], jeu.fin) + 0.01
            jeu.avancer()
        assert sum(vues) <= 2 and not any(a and b for a, b in zip(vues, vues[1:])), vues
    print("4. case et vitesse changées en pleine partie : ok")

    # 5. Gardé avec les autres réglages, et d'une salle à l'autre.
    jeu = nouveau(banques, anecdotes=False)
    assert jeu.regler({"manches": 4}) is None and jeu.config["anecdotes"] is False
    server.BANQUES = banques
    salles = server.Salles()
    for k, (envoye, attendu) in enumerate(((True, True), (None, True), (False, False))):
        assert salles.trouver(salles.creer("9.9.9.%d" % k, anecdotes=envoye)[0]).jeu.config["anecdotes"] is attendu
    print("5. choix retenu : ok")

    # 6. « --essai anecdote » : la première question de chaque manche où c'est possible ; jamais compté.
    comptees, vrai = [], server.stats.partie_debut
    server.ESSAI, server.stats.partie_debut = "anecdote", lambda *a, **k: comptees.append(1)
    jeu = nouveau(banques)
    for _ in range(20):
        jeu.deja = {}
        for type_, _m, i_q, a, _b in partie(jeu):
            assert bool(a) == (i_q == 0 and type_ in types) or type_ in ("carte", "roi"), (type_, i_q)   # le thème choisi peut n'en avoir aucune
    assert not comptees
    server.ESSAI, server.stats.partie_debut = "", vrai
    jeu.lancer()
    print("6. --essai anecdote : ok")

    if "--longue" in sys.argv:
        for vitesse in ("normale", "lente"):
            jeu, sorties, par_tranche = nouveau(banques, vitesse), collections.defaultdict(list), collections.Counter()
            for k in range(1500):
                for x in partie(jeu, fuites=False):
                    if x[3]:
                        sorties[x[3]["id"]].append(k)
                        par_tranche[k // 50] += 1
            ecarts = [b - a for l in sorties.values() for a, b in zip(l, l[1:])]
            print("   %s, la même télé : %d anecdotes différentes ; par partie, par tranches de 50 : %s" % (
                vitesse, len(sorties), [round(par_tranche[i] / 50, 1) for i in range(30)]))
            print("   retour de la même : %s" % ("au plus tôt %d parties après, %d en moyenne (%d retours)" % (min(ecarts), sum(ecarts) / len(ecarts), len(ecarts)) if ecarts else "jamais"))
    print("Les anecdotes : tout est bon.")


if __name__ == "__main__":
    random.seed(25)
    main()
