"""Ou l'autre ? : une proposition visible, l'autre cachée. Vérifié sur la classe Jeu (fausse horloge, sans navigateur).

Usage : python outils/test_autre.py
Cas : le tri de la banque du QCM ; le côté caché et la fausse tirés au sort ; le texte caché jamais envoyé avant la révélation ;
points ; la révélation en deux temps (la carte, puis la bonne réponse) que la voix ne peut pas raccourcir ; statistiques.
"""
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402
import stats  # noqa: E402

server.ANECDOTES = {}    # une anecdote allonge la révélation : voir test_anecdotes.py

horloge = [1000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC


def nouveau(banques, n=3):
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 5, "explications": True}
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    assert jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro("autre")
    jusqua(jeu, "question")
    return jeu, jt


def jusqua(jeu, phase):
    for _ in range(4000):
        if jeu.phase == phase:
            return
        horloge[0] += 0.1
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (%s)" % (phase, jeu.phase))


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    qcm, autre = banques["qcm"], banques["autre"]

    # 1. La banque : celle du QCM, moins les questions qui n'ont pas de sens avec une seule proposition visible.
    assert "autre" in server.VOTABLES and 0.95 * len(qcm) < len(autre) < len(qcm)
    q = {"q": "Quel animal a piqué Peter Parker ?", "bonne": "Une araignée", "fausses": ["Une fourmi", "Une guêpe", "Un scorpion"]}
    assert server.va_avec_autre(q)
    for faux in (dict(q, q="Lequel de ces animaux a piqué Peter Parker ?"), dict(q, bonne="Les deux"), dict(q, fausses=["Aucun", "x", "y"])):
        assert not server.va_avec_autre(faux), faux
    jeu = server.Jeu(banques, memoire=False)
    jeu.config["themes_off"] = [server.NOMS_FAMILLES[0]]
    assert 0 < len(jeu.banques["autre"]) < len(autre) and all(server.va_avec_autre(x) for x in jeu.banques["autre"])
    print("1. banque : %d questions sur les %d du QCM : ok" % (len(autre), len(qcm)))

    # 2. La même question revient sous plusieurs formes : bonne ou fausse visible, et pas toujours la même fausse.
    jeu, jt = nouveau(banques)
    jeu._tirer = lambda type_: q
    vus = {}
    for _ in range(400):
        jeu._question()
        o, cachee = jeu.saisie["options"], jeu.q["cachee"]
        assert [x["id"] for x in o] == [0, 1] and o[1]["texte"] == "L'autre"
        paire = {o[0]["texte"], cachee}
        assert q["bonne"] in paire and len(paire & set(q["fausses"])) == 1
        assert (o[0]["texte"] if jeu.q["bonne"] == 0 else cachee) == q["bonne"]
        vus[(o[0]["texte"], cachee)] = vus.get((o[0]["texte"], cachee), 0) + 1
    assert len(vus) == 6, vus
    assert 140 < sum(n for (v, _), n in vus.items() if v == q["bonne"]) < 260, vus
    print("2. tirage : 6 formes possibles pour une même question, une fois sur deux la bonne est cachée : ok")

    # 3. Le texte caché n'est dans aucun état avant la révélation ; pendant la lecture, pas de réponse possible.
    jeu, jt = nouveau(banques)
    jeu._tirer = lambda type_: dict(q, bonne="ZZbonne", fausses=["ZZfausse"])
    jeu._question()
    assert jeu.repondre(jt[0], 0) == server.MSG_LECTURE
    cachee, bonne = jeu.q["cachee"], jeu.q["bonne"]
    horloge[0] = jeu.t_choix
    jeu.avancer()
    assert jeu.repondre(jt[0], bonne) is None and jeu.repondre(jt[1], 1 - bonne) is None
    for x in [""] + jt:
        assert cachee not in json.dumps(jeu.etat(x, "x"))
    jusqua(jeu, "reveal")
    r = jeu.etat("", "x")["resultat"]
    assert r["cachee"] == cachee and r["bonne"] == bonne
    ids = [jeu.jetons[x] for x in jt]
    attendu = int(round(server.POINTS_RAPIDE["autre"][1] * jeu.mult() / 10.0)) * 10
    assert r["gains"] == {ids[0]: attendu, ids[1]: 0, ids[2]: 0}, (r["gains"], attendu)
    assert jeu.joueurs[ids[0]]["stats"]["bonnes"] == 1 and jeu.joueurs[ids[1]]["stats"]["fausses"] == 1
    print("3. rien ne trahit la réponse cachée, points : ok")

    # 4. Deux temps : la carte se retourne, puis le verdict. La voix ne fait passer à la suite qu'après le verdict.
    debut, fin = jeu.debut, jeu.fin
    assert debut < r["t_montre"] < r["t_verdict"] < fin - 3 / ACC
    horloge[0] = r["t_verdict"] - 0.1 / ACC
    jeu.voix_finie("reveal", debut)
    assert jeu.fin == fin
    horloge[0] = r["t_verdict"] + 0.5 / ACC
    jeu.voix_finie("reveal", debut)
    assert abs(jeu.fin - debut - (server.T_AUTRE_VERDICT + 3) / ACC) < 1e-6
    print("4. révélation en deux temps : ok")

    # 5. Statistiques : ce qui a été choisi (la bonne ou quelle fausse), que ce soit visible ou caché.
    for v, j in ((bonne, ids[0]), (1 - bonne, ids[1])):
        code, texte = stats._choix_stable(jeu, jeu.joueurs[j], jeu.q["brut"])
        assert (code, texte) == (("bonne", "ZZbonne") if v == bonne else ("f0", "ZZfausse")), (code, texte)
    rep = (Path(server.__file__).parent / "web" / "repliques.js").read_text(encoding="utf-8")
    assert all("'%s':" % c in rep for c in ("intro.autre", "regle.autre", "autre.montre"))
    print("5. statistiques, répliques : ok")
    print("Ou l'autre ? : tout est bon.")


if __name__ == "__main__":
    main()
