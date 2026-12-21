"""« Dans la Bible, … » devant les questions bibliques hors du thème Bible (demande du propriétaire, 21 décembre 2026).
python3 outils/test_bible.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import server  # noqa: E402

B = {"_bible": True}
d = server.dans_la_bible
assert d("Jusqu'à quel âge a vécu Moïse ?", B) == "Dans la Bible, jusqu'à quel âge a vécu Moïse ?"
assert d("Moïse a-t-il vu Canaan ?", B) == "Dans la Bible, Moïse a-t-il vu Canaan ?"          # nom propre : majuscule gardée
assert d("Près de quel torrent ?", B) == "Dans la Bible, près de quel torrent ?"
assert d("Qui a vécu le plus longtemps ?", B, "Bible") == "Qui a vécu le plus longtemps ?"    # thème Bible choisi
assert d("Combien de livres compte le Nouveau Testament ?", B) == "Combien de livres compte le Nouveau Testament ?"
assert d("Dans l'ordre du récit biblique", B) == "Dans l'ordre du récit biblique"
assert d("Quelle est la capitale du Pérou ?", {"theme": "Géographie"}) == "Quelle est la capitale du Pérou ?"
print("ok  préfixe, majuscule, thème Bible, énoncé déjà biblique, question ordinaire")

banques = server.charger_banques()
n = sum(1 for qs in banques.values() for q in qs if isinstance(q, dict) and q.get("_bible"))
assert n > 300, n
assert all(server.identite(q) == server.identite({k: v for k, v in q.items() if k != "_bible"})
           for qs in banques.values() for q in qs if isinstance(q, dict) and q.get("_bible"))
print("ok  %d questions bibliques repérées (qcm, vf, pesée, plus ou moins…), identité inchangée" % n)

jeu = server.Jeu(banques, memoire=False)
for k in range(2):
    jeu.rejoindre("J%d" % k, "")
brut = next(q for q in banques["qcm"] if q.get("_bible") and not server.DEJA_BIBLIQUE.search(q["q"]))
jeu._tirer = lambda type_: brut
jeu.type, jeu.theme = "qcm", None
jeu._question()
assert jeu.q["texte"].startswith("Dans la Bible, "), jeu.q["texte"]
jeu.type, jeu.theme = "carte", "Bible"
jeu._question()
assert jeu.q["texte"] == brut["q"], jeu.q["texte"]
print("ok  dans une partie : préfixe en QCM, rien au QCM à la carte sur le thème Bible")
print("Tous les tests « Dans la Bible » sont passés.")
