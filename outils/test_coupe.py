"""La coupe du Chat (il la jette), du Chien (il l'offre à la dernière place), du Clown (il jongle), du Magicien (une pour chacun),
du Vampire, du Robot, du Pirate, de l'Astronaute, du Ninja et de la Poule (server.NUMEROS), et le tableau qu'ils ne reçoivent jamais.
    python outils/test_coupe.py"""
import collections
import json
import pathlib
import random
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import server  # noqa: E402

random.seed(7)
CHAT, CHIEN, CLOWN, MAGICIEN = server.AVATAR_CHAT, server.AVATAR_CHIEN, server.AVATAR_CLOWN, server.AVATAR_MAGICIEN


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
    for av in (CHAT, CHIEN, CLOWN, MAGICIEN, 1, *server.NUMEROS):
        jeu, ids = partie(n, av)
        p = prix(jeu)
        g = p["gag"]
        if av == 1:
            assert g is None
        elif av == CHIEN:
            assert g == {"genre": "fairplay", "issue": "fairplay", "cible": ids[-1]}, g
            assert ids[-1] in jeu.scene, "la dernière place doit être sur scène"
        elif av == CLOWN:
            assert g["genre"] == g["issue"] == "jongle" and len(set(g["objets"])) == 5, g
            assert g["objets"][1] == "ventouse" and g["objets"][3] == "canard" and set(g["objets"]) - {"ventouse", "canard"} <= set(server.OBJETS_CLOWN), g
            assert "numero.jongle" in p["voix"]
        elif av == MAGICIEN:
            assert g == {"genre": "magie", "issue": "magie", "cible": None} and "numero.magie" in p["voix"], g
        elif av in server.NUMEROS:
            genre = server.NUMEROS[av]
            assert g == {"genre": genre, "issue": genre, "cible": None}, g
            assert ("numero." + genre in p["voix"]) == (genre != "ninja"), "le Ninja a déjà disparu : rien à dire pendant"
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
for av in (CHAT, CHIEN, CLOWN, MAGICIEN, 3, *server.NUMEROS):
    recu = 0
    for _ in range(300):
        jeu, ids = partie(4, 1, [2, 5, av])
        jeu.holdup_apres = None
        jeu._apres_scores()
        recu += bool(jeu.cadeau)
    assert (recu > 0) == (av == 3), (av, recu)
# 4. chaque objet du Clown est dessiné, et les deux calculs de durée du Magicien (server.py, plateau.js) restent les mêmes
js = (server.WEB / "plateau.js").read_text(encoding="utf-8")
for nom in server.OBJETS_CLOWN + ("ventouse", "canard"):
    assert "    %s: m => {" % nom in js, "objet non dessiné : " + nom
assert "x += Math.max(0.62, 1.15 - i * 0.14)" in js and "Math.max(x, 5.2)" in js and "x += 2.0" in js, "tempsMagie a changé : revoir t_magie"
assert server.N_AVATARS == (server.WEB / "avatars.js").read_text(encoding="utf-8").count("{ nom: '"), "N_AVATARS"
# 5. les numéros : dessinés, bruités, dits, et les mêmes durées des deux côtés (à 0,02 s près)
ecran, rep = [(server.WEB / f).read_text(encoding="utf-8") for f in ("ecran.html", "repliques.js")]
for av, genre in server.NUMEROS.items():
    assert "NUMEROS.%s = {" % genre in js and "  %s: { " % genre in ecran, genre
    assert server.ESSAIS_PODIUM["podium-" + genre] == av
    for cle in ("coupe.", "numero.")[:1 if genre == "ninja" else 2]:
        assert "'%s%s': [" % (cle, genre) in rep, cle + genre
        assert sum(k.startswith(cle + genre + ".") for k in server.VOIX) == 3, "voix manquantes : " + cle + genre
if shutil.which("node"):
    d = json.loads(subprocess.run(["node", str(server.WEB.parent / "outils" / "durees_numeros.js")], capture_output=True, text=True, check=True).stdout)
    pirate = d.pop("pirate")
    assert set(d) == set(server.T_NUMEROS) and all(abs(d[k] - v) < 0.02 for k, v in server.T_NUMEROS.items()), (d, server.T_NUMEROS)
    assert len(pirate) == len(server.T_PIRATE) and all(abs(a - b) < 0.02 for a, b in zip(pirate, server.T_PIRATE)), pirate
print("OK : coupe du Chat, du Chien, du Clown, du Magicien et des numéros", dict(c))
