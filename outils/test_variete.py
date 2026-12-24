"""Variété des questions : ni le même thème, ni la même tournure à la suite (Jeu._varier).

Usage : python outils/test_variete.py
Cas : aucune famille de thèmes en double dans une manche ; ni dans les 4 dernières questions, même en changeant de manche ; tous les
thèmes sortent ; tournures ; peu de thèmes cochés (on espace au mieux, sans jamais bloquer) ; thème choisi par un joueur ; Hold-up.
"""
import io
import random
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


def manche(jeu, type_, n, theme=None):
    jeu.type, jeu.theme, jeu.themes_vus = type_, theme, set()
    return [jeu._tirer(type_) for _ in range(n)]


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    types = [t for t in ("qcm", "autre", "vf", "intrus", "menteur", "plusmoins", "chrono", "tiroir", "pesee") if t in banques]

    # 1. Des parties de manches variées : rien en double dans la manche, rien dans les RECENTS dernières questions.
    sorties = set()
    for _ in range(12):
        jeu, suite, tours = server.Jeu(banques, memoire=False), [], []
        for type_ in random.sample(types, 5):
            qs = manche(jeu, type_, 5)
            f = [set(server.familles(q)) for q in qs]
            assert all(f[a].isdisjoint(f[b]) for a in range(5) for b in range(a)), (type_, f)
            suite += f
            tours += [server.tournure(q) for q in qs]
        for i, f in enumerate(suite):
            assert all(f.isdisjoint(x) for x in suite[max(0, i - server.RECENTS):i]), (i, suite)
            sorties |= f
        assert not any(a and a == b for a, b in zip(tours, tours[1:])), tours
    assert len(sorties) >= len(server.NOMS_FAMILLES) - 2, set(server.NOMS_FAMILLES) - sorties
    print("1. 60 manches : jamais deux fois le même thème, %d thèmes sortis : ok" % len(sorties))

    # 2. Les noms bruts différents d'un même sujet comptent bien pour un seul thème, et la deuxième famille compte aussi.
    assert server.famille({"q": "x", "theme": "séries"}) == server.famille({"q": "x", "theme": "cinéma"})
    jeu = server.Jeu(banques, memoire=False)
    a = {"q": "Qui a a ?", "theme": "séries"}
    b = {"q": "Que b ?", "theme": "cinéma"}
    c = {"q": "Que c ?", "theme": "musique", "_plus": ["Cinéma et séries"]}
    d = {"q": "Que d ?", "theme": "sport"}
    assert jeu._varier([a]) is a and all(jeu._varier([b, c, d]) is d for _ in range(1))
    print("2. familles : ok")

    # 3. Tournures.
    t = lambda q, **k: server.tournure(dict(k, q=q))
    assert t("En quelle année a eu lieu ceci ?") == t("En quelle année est né cela ?") and t("Combien d'os ?") == t("Combien de pays ?")
    assert t("Quel est le plus long fleuve ?") == t("Quelle est la capitale du Pérou ?") != t("Quel animal pond ?")
    assert t("Lequel est le plus haut ?", a="x", b="y") != t("Lequel est le plus long ?", a="x", b="y")
    assert server.tournure({"bonne": "x", "fausses": []}) == ""
    print("3. tournures : ok")

    # 4. Un ou deux thèmes cochés seulement : jamais bloqué, et on alterne quand on peut.
    jeu = server.Jeu(banques, memoire=False)
    jeu.config["themes_off"] = [f for f in server.NOMS_FAMILLES if f not in ("Sport", "Musique")]
    f = [server.famille(q) for q in manche(jeu, "qcm", 10)]
    assert all(x != y for x, y in zip(f, f[1:])), f
    jeu = server.Jeu(banques, memoire=False)
    jeu.config["themes_off"] = [x for x in server.NOMS_FAMILLES if x != "Sport"]
    assert len(manche(jeu, "qcm", 12)) == 12
    f = [set(server.familles(q)) for q in manche(server.Jeu(banques, memoire=False), "qcm", 12)]
    assert all(x.isdisjoint(y) for x, y in zip(f, f[1:])), f
    print("4. peu de thèmes, longues manches : ok")

    # 5. Thème choisi par un joueur : on y reste. Hold-up : sa question compte aussi.
    jeu = server.Jeu(banques, memoire=False)
    theme = sorted(jeu._par_theme())[0]
    assert all(server.forme_theme(q["theme"]) == server.forme_theme(theme) for q in manche(jeu, "carte", 5, theme))
    n = len(jeu.derniers_themes)
    jeu._holdup_question()
    assert len(jeu.derniers_themes) == n + 1 and jeu.derniers_themes[-1].isdisjoint(jeu.derniers_themes[-2])
    print("5. thème choisi, Hold-up : ok")
    print("Variété des questions : tout est bon.")


if __name__ == "__main__":
    random.seed(8)
    main()
