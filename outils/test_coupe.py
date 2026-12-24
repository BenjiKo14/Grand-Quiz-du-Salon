"""La coupe du Chat (il la jette) et du Chien (il l'offre à la dernière place), et le tableau qu'ils ne reçoivent jamais.
    python outils/test_coupe.py"""
import collections
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import server  # noqa: E402

random.seed(7)
CHAT, CHIEN = server.AVATAR_CHAT, server.AVATAR_CHIEN


def partie(n, gagnant, avatars=None):
    """n joueurs, rangés du premier au dernier ; le premier a l'avatar « gagnant »."""
    jeu = server.Jeu({}, memoire=False)
    for k in range(n):
        erreur = jeu.rejoindre("J%d" % k, "", None)[1]
        assert not erreur, erreur
    ids = sorted(jeu.joueurs)
    for k, i in enumerate(ids):
        jeu.joueurs[i].update(points=(n - k) * 100, avatar=gagnant if k == 0 else (avatars[k - 1] if avatars else k % 20))
    jeu.plan, jeu.i_manche = ["qcm"], 0
    jeu._maj_scene()
    return jeu, ids


def prix(jeu):
    ordre = list(reversed(jeu.classement()))
    jeu._maj_scene(par_id=True)
    jeu._annoncer_prix(ordre)
    return jeu.prix


# 1. qui fait quoi, de 2 à 20 joueurs
for n in range(2, 21):
    for av in (CHAT, CHIEN, 1):
        jeu, ids = partie(n, av)
        p = prix(jeu)
        g = p["gag"]
        if av == 1:
            assert g is None
        elif av == CHIEN:
            assert g == {"genre": "fairplay", "issue": "fairplay", "cible": ids[-1]}, g
            assert ids[-1] in jeu.scene, "la dernière place doit être sur scène"
        else:
            assert g["genre"] == "jette" and g["issue"] in server.P_JETER
            assert (g["cible"] is not None) == (g["issue"] == "candidat")
        if g:
            assert "coupe." + g["issue"] in p["voix"] or not any(k.startswith("coupe.") for k in server.VOIX), "variante non tirée"
            normal = partie(n, 1)[0]
            assert p["classement"] > prix(normal)["classement"] - 1, "le classement doit attendre la fin de la scène"

# 2. les chances, les mêmes que le tableau ; jamais le Bébé, le Chat, le Chien, ni quelqu'un sur le podium
assert sorted(server.P_JETER.values()) == sorted(server.P_LANCER.values())
jeu, ids = partie(6, CHAT, [1, 2, 3, 20, CHIEN])
ordre = list(reversed(jeu.classement()))
c = collections.Counter()
for _ in range(20000):
    g = jeu._gag_coupe(ordre)
    c[g["issue"]] += 1
    assert g["cible"] in (None, ids[3])
for issue, chance in server.P_JETER.items():
    assert abs(c[issue] / 20000 - chance) < 0.02, (issue, c)
jeu, ids = partie(3, CHAT)
assert all(jeu._gag_coupe(list(reversed(ids)))["issue"] != "candidat" for _ in range(500)), "à 3, personne au pied du podium"

# 3. le tableau : jamais au Chat ni au Chien, même derniers ; toujours possible pour les autres
for av in (CHAT, CHIEN, 3):
    recu = 0
    for _ in range(300):
        jeu, ids = partie(4, 1, [2, 5, av])
        jeu.holdup_apres = None
        jeu._apres_scores()
        recu += bool(jeu.cadeau)
    assert (recu > 0) == (av == 3), (av, recu)
print("OK : coupe du Chat et du Chien", dict(c))
