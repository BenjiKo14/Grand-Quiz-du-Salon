"""« Question louche ? » (signalement anonyme depuis le téléphone) et prix de consolation (personne sans prix jusqu'à 8 joueurs).

Usage : python3 outils/test_signaler.py
"""
import contextlib
import json
import os
import random
import sqlite3
import tempfile

from test_depart import horloge, nouveau, server

stats = server.stats


def revelee(genre, n=3):
    jeu, jt = nouveau(n, 0)
    stats.partie_debut(jeu)
    jeu.plan, jeu.i_manche = ["qcm", "impose", "pesee"], 1
    jeu._intro(genre)
    if genre == "solo":
        while jeu.phase != "question":
            horloge[0] = max(horloge[0], jeu.fin) + 0.1
            jeu.avancer()
    else:
        jeu._question()
    if jeu.phase == "ecrire":
        while jeu.phase != "question":
            horloge[0] = max(horloge[0], jeu.fin) + 0.1
            jeu.avancer()
    assert jeu.repondre(next(iter(jt.values())), "signaler") or jeu.signalable is None, "jamais avant la réponse"
    jeu._reveler()
    return jeu, jt


def main():
    server.time.time = lambda: horloge[0]
    temporaire = tempfile.TemporaryDirectory(prefix="quiz-signaler-")      # effacé à la fin
    dossier = temporaire.name
    chemin = os.path.join(dossier, "stats.sqlite")

    stats.configurer(None)                             # en local : rien n'est enregistré, donc pas de bouton
    jeu, jt = revelee("qcm")
    x = next(iter(jt))
    assert "signale" not in jeu.etat(jt[x], "")["moi"] and jeu.repondre(jt[x], "signaler")

    with contextlib.closing(sqlite3.connect(chemin)) as c:       # une base d'avant (version 1) est mise à jour sans rien perdre
        c.executescript("CREATE TABLE version (numero INTEGER NOT NULL); INSERT INTO version VALUES (1);" + stats.MIGRATIONS[0])
        c.execute("INSERT INTO parties (id, statut) VALUES ('ancienne', 'terminee')")
        c.commit()
    avant = {k: l for k, _, _, l in stats.ouvrir_resumes(chemin)}
    assert avant["signalees"] == [] and avant["ensemble"][0] == ("Parties", 1), "la page /stats marche avant la mise à jour"
    stats.configurer(chemin)

    attendu = 0
    for genre in server.MANCHES:
        if genre == "paillettes":
            continue
        jeu, jt = revelee(genre, 4)
        a, b = sorted(jt)[:2]
        e = jeu.etat(jt[a], "")
        if genre == "qui":
            assert "signale" not in e["moi"] and jeu.repondre(jt[a], "signaler")
            continue
        points, reps = {i: j["points"] for i, j in jeu.joueurs.items()}, {i: j["reponse"] for i, j in jeu.joueurs.items()}
        assert e["moi"]["signale"] is False, genre
        for _ in range(3):                             # trois appuis : un seul signalement
            assert jeu.repondre(jt[a], "signaler") is None
        assert jeu.etat(jt[a], "")["moi"]["signale"] is True and jeu.etat(jt[b], "")["moi"]["signale"] is False
        assert "signal" not in json.dumps(jeu.etat("", "")), "la télé n'en dit rien"
        jeu.phase = "scores"
        assert jeu.repondre(jt[b], "signaler") is None
        for phase in ("annonce", "pause"):
            jeu.phase = phase
            assert "signale" not in jeu.etat(jt[a], "")["moi"]
        jeu.phase = "annonce"
        assert jeu.repondre(jt[sorted(jt)[2]], "signaler"), "pas pendant l'annonce"
        assert points == {i: j["points"] for i, j in jeu.joueurs.items()} and reps == {i: j["reponse"] for i, j in jeu.joueurs.items()}
        attendu += 2
    assert stats.attendre()
    tables = {k: (c, l) for k, _, c, l in stats.ouvrir_resumes(chemin)}
    lignes = tables["signalees"][1]
    assert sum(l[4] for l in lignes) == attendu, (lignes, attendu)
    assert all(l[0] and l[2] and l[3] and l[5] for l in lignes), lignes
    with contextlib.closing(sqlite3.connect(chemin)) as c:
        brut = json.dumps(c.execute("SELECT * FROM signalements").fetchall(), ensure_ascii=False)
    assert not any(t in brut for t in jt.values()), "aucun jeton"
    assert "Questions signalées" in stats._rapport()
    print("ok  signalement : %d, toutes les manches, un par joueur, anonyme, base de la version 1 mise à jour" % attendu)
    for l in lignes:
        print("    %-9s %s => %s" % (l[1], l[2][:60], l[3][:50]))
    stats.configurer(None)

    assert len(server.CONSOLATIONS) >= server.PALIER_SALON
    for cle, _ in server.CONSOLATIONS + server.TROPHEES:
        assert server.duree_voix("trophee." + cle, 0) > 0, "pas de voix : trophee." + cle
    for n in range(2, server.PALIER_SALON + 1):
        for _ in range(60):
            jeu, jt = nouveau(n, 0)
            jeu._prix_speciaux()
            liste = jeu.trophees["liste"]
            assert sorted(x["id"] for x in liste) == sorted(jeu.joueurs) and len({x["cle"] for x in liste}) == n, (n, liste)
    print("ok  prix spéciaux : un pour chacun de 2 à %d joueurs, même sans aucun mérite" % server.PALIER_SALON)


if __name__ == "__main__":
    random.seed()
    main()
