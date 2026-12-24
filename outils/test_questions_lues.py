"""« Lire les questions à voix haute » (réglage « lecture ») et le défilé des candidats du générique, avec une fausse horloge.

Usage : python outils/test_questions_lues.py
Cas : décoché par défaut, impossible sans les sons ; la question reste seule le temps de la lecture, le chrono ne change pas ;
Le Menteur n'attend pas ; manches sans lecture ; décoché en pleine partie ; la régie dans le générique ; une tête par seconde
de 2 à 8 joueurs, personne au-delà ; choix retenu d'une salle à l'autre.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [5000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC


class Toutes(dict):
    """Comme si chaque question avait sa voix, de 4 secondes."""
    def __contains__(self, k): return k is not None
    def __getitem__(self, k): return 4.0
    def __bool__(self): return True


def jusqua(banques, type_, phases, lecture=True):
    jeu = server.Jeu(banques, memoire=False)
    for i in range(4):
        jeu.rejoindre("H%d" % i, "")
    assert jeu.regler({"manches": 6, "questions": 2, "lecture": lecture}) is None and jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro(type_)
    for _ in range(6000):
        if jeu.phase in phases:
            return jeu
        horloge[0] += 0.1
        jeu.avancer()
    raise AssertionError(type_)


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    assert server.CONFIG_DEFAUT["lecture"] is False
    server.LUES = {}
    jeu = jusqua(banques, "vf", ("question",))
    assert jeu.t_choix == jeu.debut and not jeu.etat(None, "x")["question"]["lue"] and not jeu.etat(None, "x")["config"]["lecture_possible"]
    server.LUES = Toutes()
    print("1. décoché par défaut ; sans les sons, rien ne change : ok")

    for type_, m in server.MANCHES.items():
        jeu = jusqua(banques, type_, ("question", "ecrire"))
        lue, attente = jeu.etat(None, "x")["question"]["lue"], (jeu.t_choix - jeu.debut) * ACC
        assert bool(lue) == (type_ in server.LISIBLES), type_
        if type_ == "menteur":
            assert jeu.phase == "ecrire" and attente == 0
            continue
        if lue:
            assert abs(attente - 4 - server.APRES_LUE) < 1e-6, (type_, attente)
        assert abs((jeu.fin - jeu.t_choix) * ACC - m["t"]) < 1e-6, type_
        assert not jusqua(banques, type_, ("question", "ecrire"), lecture=False).etat(None, "x")["question"]["lue"]
    print("2. %d manches lues, chronos inchangés : ok" % len(server.LISIBLES))

    jeu = jusqua(banques, "qcm", ("question",))
    assert jeu.regler({"lecture": False}) is None and jeu.q["lue"] and not jeu.config["lecture"]
    assert jeu.regler({"lecture": True, "manches": 3}) and jeu.config["manches"] == 6
    print("3. décoché en pleine partie : à la question suivante : ok")

    for n in range(2, 13):
        o = server.plan_presentations(n)
        tetes = n if n <= 8 else 0
        assert len(o["debuts"]) == tetes and all(abs(b - a - server.T_TETE) < 0.011 for a, b in zip(o["debuts"], o["debuts"][1:]))
        assert len(o["variantes"]) == len(set(o["variantes"])) == len(o["blagues"]) and (1 <= len(o["variantes"]) <= 2 if tetes else o["fin"] == 30.6)
        assert o["fin"] <= 30.6 + 14, (n, o)
    durees = []
    for lecture in (False, True):
        jeu = server.Jeu(banques, memoire=False)
        for i in range(3):
            jeu.rejoindre("H%d" % i, "")
        jeu.regler({"lecture": lecture})
        jeu.lancer()
        assert ("regie" in jeu.ouverture) == lecture
        durees.append((jeu.fin - jeu.debut) * ACC - jeu.ouverture["fin"])
    assert abs(durees[1] - durees[0] - jeu.ouverture["regie"]["fin"]) < 1e-6
    jeu = server.Jeu(banques, memoire=False)
    for i in range(3):
        jeu.rejoindre("H%d" % i, "")
    jeu.regler({"lecture": True})
    vus = []
    for _ in range(server.N_REGIE * 3):
        assert jeu.lancer() is None
        vus.append(jeu.ouverture["regie"]["v"])
        jeu.retour_lobby()
    n = server.N_REGIE
    assert n == 6 and all(len(set(vus[k:k + n])) == n for k in range(0, 3 * n, n)) and all(a != b for a, b in zip(vus, vus[1:])), vus
    for v in range(n):
        autre = server.Jeu(banques, memoire=False)
        for i in range(3):
            autre.rejoindre("H%d" % i, "")
        autre.regler({"lecture": True})
        assert autre.lancer([x for x in range(n) if x != v] + ["x", 99, None]) is None and autre.ouverture["regie"]["v"] == v
        plan = server.plan_regie(v)
        temps = [plan[k] for k in ("tel", "bonsoir", "coupe", "muet", "oups", "fin")]
        assert temps == sorted(temps) and temps[-1] < 35, plan
    print("4. générique : une tête par seconde, une ou deux blagues, la régie en plus si les questions sont lues : ok")

    server.BANQUES = banques
    salles = server.Salles()
    for k, (envoye, attendu) in enumerate(((True, True), (None, False), ("oui", False))):
        assert salles.trouver(salles.creer("9.9.9.%d" % k, "", None, None, None, envoye)[0]).jeu.config["lecture"] is attendu
    print("5. choix retenu d'une salle à l'autre : ok")
    print("Les questions lues : tout est bon.")


if __name__ == "__main__":
    main()
