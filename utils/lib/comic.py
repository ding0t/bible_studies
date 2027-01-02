"""The one-minute comic: a reusable cast, poses, scenes, speech bubbles and panel layouts.

A comic is data. utils/build_comics.py reads docs/data/comics/<slug>.toml and calls render(); this
module draws it in the same hand as the Larkin plates (lib/larkin.py: parchment, ink, the ruled
border, the serif), so a comic sits beside them as one set.

Every figure is drawn in its own units, feet at (0, 0), facing right, about 105 units tall, and
placed with translate/scale (a negative x-scale turns it to face left). Faces are left blank on
purpose: drawn-graphics.md rules out drawing the face of Jesus, and a cast where nobody has a face
keeps Him from being the one exception the eye goes looking for. Who is who is carried by costume,
colour and pose, the way a reader recognises a figure in a stained-glass window.
"""

import math
import re
from pathlib import Path

from lib import larkin
from lib.serpent import serpent_body, serpent_head
from lib.larkin import (W, INK, MUTED, PAPER, CARD, RED, GOLD, GOLD_EDGE, GOLD_TINT, esc, text, svg_open, heading, banner,
                        cloud as larkin_cloud)

# --- palette -------------------------------------------------------------------------------------

SKINS = ["#b88a62", "#a8774f", "#c39a72", "#9a6a45", "#b07f58"]
HAIR = "#3b2a1a"
HAIR_GREY = "#8a8178"
SANDAL = "#5a3d22"
WOOD = "#a67c4e"
WOOD_EDGE = "#5a3d22"
WOOD_GRAIN = "#7d5a34"
STONE = "#9a8f80"
STONE_EDGE = "#5e5547"
FOLD = "#00000030"
LITE = "#ffffff30"
GLOW = "#f6e2a0"
JESUS_ROBE = "#efe6d2"
JESUS_EDGE = "#b9ab8c"
JESUS_MANTLE = "#9b3b2c"
SHAWL = "#ece3cc"
SHAWL_STRIPE = "#2f4f7f"
SEPIA = "#a67c3d"
CLAY = "#b5704a"          # wet on the wheel
CLAY_DARK = "#8a4f33"
CLAY_LITE = "#dda37e"
FIRED = "#c98a5c"         # out of the kiln: paler and dry

# Sky gradients, top to horizon.
SKIES = {
    "day": ("#cfdbe6", "#f3e2bd"),
    "winter": ("#93a3b3", "#d6d9d8"),
    "dusk": ("#5d5a78", "#e9b27a"),
    "night": ("#1d2236", "#3e4562"),
    "dawn": ("#8fa3c0", "#f2c99a"),
    "storm": ("#4a4652", "#9a9290"),
}
GROUND = "#d9cba4"
GROUND_NEAR = "#cbb98c"
WALL = "#d8c7a3"
WALL_EDGE = "#8d7650"
WATER = "#7d9bb0"

# --- the cast ------------------------------------------------------------------------------------
#
# Each entry is a costume. robes lists alternatives, so a crowd of the same kind varies by index.
# mantle: "stole" (over one shoulder, falling behind), "shawl" (a striped prayer mantle over the
# head with tassels at its corners, Numbers 15:38), "veil" (head to hem), "hood" (a head cloth with
# a band), "helmet", or None. name is how the generated <desc> refers to the figure. beard: True is
# a short beard, "full" runs jaw to jaw past the chin. Most men wore one: the Law kept its edges
# (Leviticus 19:27), and shaving half of it was a public disgrace (2 Samuel 10:4-5). Jesus' is full,
# the beard the Servant gave to those who pulled it out (Isaiah 50:6).

CAST = {
    "jesus": dict(name="Jesus", robes=[JESUS_ROBE], edge=JESUS_EDGE, mantle="stole",
                  mantle_fill=JESUS_MANTLE, hair="long", beard="full", glow=True),
    "authority": dict(name="an authority", robes=["#3d4a63", "#4a3a28", "#3a3550", "#55603f", "#6b2c2c"],
                      mantle="shawl", mantle_fill=SHAWL, stripe=SHAWL_STRIPE, beard=True,
                      phylactery=True),
    "priest": dict(name="a priest", robes=["#f4f0e6"], edge="#b9ab8c", mantle="hood",
                   mantle_fill="#f4f0e6", band="#2f4f7f", beard=True),
    "man": dict(name="a man", robes=["#7a5a3a", "#5c6b4a", "#6e4a4a", "#4f5d70", "#8a7350"],
                mantle="hood", mantle_fill="#d8c9a6", band="#6b2c2c", beard=True),
    "woman": dict(name="a woman", robes=["#6e4a5a", "#4f5d70", "#7a5a3a", "#5c6b4a"],
                  mantle="veil", mantle_fill="#cdbf9e", beard=False),
    "disciple": dict(name="a disciple", robes=["#6b5a3e", "#4f5d70", "#5c6b4a", "#7a5a3a"],
                     mantle="stole", mantle_fill="#8d7650", hair="short", beard=True),
    "beggar": dict(name="the man born blind", robes=["#a68b62"], mantle=None, hair="short",
                   beard=True, ragged=True),
    "healed": dict(name="the healed man", robes=["#a68b62"], mantle="stole", mantle_fill="#c9b48a",
                   hair="short", beard=True),
    "soldier": dict(name="a soldier", robes=["#8b1e1e"], mantle="helmet", mantle_fill="#9a8f80",
                    beard=False, short=True),
    "witness": dict(name="a witness", robes=["#4a4238", "#5a4c3c"], mantle=None, hair="short",
                    beard=True, coarse=True, belt="#2a2016"),
    "child": dict(name="a child", robes=["#c9b48a", "#8a9a6a", "#b98a7a"], mantle=None,
                  hair="short", beard=False, child=True),
    # The robe "washed... white in the blood of the Lamb" (Revelation 7:14; Isaiah 61:10): brighter
    # than the priest's linen and with no head cloth, so it reads as the gift and not an office.
    # The Bride of the Lamb as Revelation pictures her, in "fine linen, bright and pure" (19:8).
    "bride": dict(name="the Bride", robes=["#fffdf8"], edge="#b9ab8c", mantle="veil", mantle_fill="#fbf6ea",
                  beard=False),
    # The harlot as John sees her, "arrayed in purple and scarlet, and adorned with gold" (Revelation
    # 17:4): a city pictured as a woman (17:18), so captions say it is John's picture. A royal purple
    # unlike Ezekiel's violet or Mary Magdalene's plum, a scarlet veil and a gold girdle.
    "harlot": dict(name="the harlot", robes=["#4a1f5a"], edge="#2a1030", mantle="veil", mantle_fill="#a3202a",
                   belt=GOLD, beard=False),
    # An Egyptian woman of rank, for Potiphar's wife (Genesis 39:7), whom Scripture does not name.
    # Background, not Scripture: the pleated white linen sheath, the black shoulder-length wig and the
    # gold broad collar of Egypt's wealthy households in tomb paintings. Genesis gives Egypt's fine
    # linen and gold at Joseph's own rise (41:42). Bare-headed, set apart from the veiled cast.
    "egyptian": dict(name="an Egyptian woman", robes=["#f6f1e2"], edge="#a99f88", mantle=None, hair="wig",
                     hair_color="#15110d", collar=True, pleated=True, beard=False),
    # A king in one of Jesus' parables (Matthew 18:23; 22:2), unnamed and generic: a gold circlet over
    # short hair and a full beard, a slate-indigo robe and a purple stole, the colour of kings' dress
    # (Judges 8:26). The parables give no detail of his dress, so it is a fixed choice, kept apart from
    # Nebuchadnezzar's tall Babylonian cap and every reserved tunic colour.
    "king": dict(name="a king", robes=["#3a3f6e"], mantle="stole", mantle_fill="#6b2d6b", hair="short",
                 beard="full", circlet=True, belt=GOLD),
    "robed": dict(name="a believer in a white robe", robes=["#fdfbf5", "#f9f6ee"], edge="#a99f88",
                  mantle="stole", mantle_fill="#f4ecd6", hair="short", beard=True),
    # The master of a house in Jesus' parable of the vineyard (Matthew 20:1), generic. Matthew gives no
    # detail of his dress: a brick tunic, a cream stole and a dark beard are a fixed choice, kept apart
    # from the workers' head cloths, the king's circlet and every reserved tunic colour.
    "master": dict(name="the master", robes=["#a4583a"], mantle="stole", mantle_fill="#efe3c4", hair="short",
                   beard="full", belt="#4a3a28"),
    # The father and the younger son of Luke 15:11-32, people in a story Jesus told, so generic. Luke
    # gives no detail of the father's dress: a wheat-gold tunic, a dark stole, grey hair and a full beard
    # are a fixed choice. The son is ragged and barefoot in the far country, because his father calls for
    # "the best robe" and "shoes on his feet" (15:22); found_son is the same young man wearing them, with
    # the ring. Give found_son tone = 4 so his skin matches lost_son at tone 0. The robe's blue is a choice.
    "father": dict(name="the father", robes=["#d3a84c"], mantle="stole", mantle_fill="#5a2e2a", hair="short",
                   hair_color=HAIR_GREY, beard="full", belt="#5a2e2a"),
    # The potter Jeremiah watched (Jeremiah 18:3), a workman and generic: bare-headed, a work tunic and a
    # leather apron streaked with clay. Scripture gives no dress, so it is a fixed choice. He is the man at
    # the wheel; where God is the Potter (Isaiah 64:8) no figure is drawn, only light on the wheel.
    "potter": dict(name="the potter", robes=["#9c8f78"], mantle=None, hair="short", beard=True, apron="#6e4b32"),
    "lost_son": dict(name="the younger son", robes=["#8f8474"], mantle=None, hair="short", beard=False,
                     ragged=True, barefoot=True),
    "found_son": dict(name="the younger son in the best robe", robes=["#3f6fb0"], mantle="stole",
                      mantle_fill="#f0dfae", hair="short", beard=False, belt=GOLD, ring=True),
}

# --- reserved figures ----------------------------------------------------------------------------
#
# A biblical figure is drawn the same way in every comic, so a reader who met Peter in one knows him
# in the next. Each is reserved here once: the study that introduces him, and in `why` the Scripture
# behind any detail of his dress (what Scripture does not give is a fixed choice, recorded so it is
# never re-decided). No generic role above wears a reserved figure's tunic colour, and no two
# reserved figures share one. Jesus is reserved by the entry above.

FIGURES = {
    "peter": dict(name="Peter", study="biblical-figures/peter.md", robes=["#2f5f6a"], mantle="stole",
                  mantle_fill="#a0522d", hair="short", hair_color="#4a4038", beard=True, build=1.12,
                  belt="#c9b48a",
                  why="A fisherman (Matthew 4:18): broad-built, a rope belt, a deep teal work tunic and a "
                      "sienna outer garment, the one he put on to throw himself into the sea (John 21:7)."),
    "andrew": dict(name="Andrew", study="biblical-figures/andrew.md", robes=["#7d6a3a"], mantle="stole",
                   mantle_fill="#8a8178", hair="short", beard=True, belt="#c9b48a",
                   why="Peter's brother, fishing from the same boat (Matthew 4:18): Peter's rope belt, "
                       "a mustard tunic and a grey cloak."),
    "pilate": dict(name="Pilate", study="last-things/two-witnesses.md", robes=["#b59a6a"], mantle="stole",
                   mantle_fill="#7a1f2b", hair="short", beard=False,
                   why="The Roman prefect (Luke 3:1): a red military cloak over a tan tunic, and clean-shaven "
                       "in the Roman manner of the day, so he reads apart from every bearded Judean round him."),
    "john": dict(name="John", study="christian-life/test-the-spirits.md", robes=["#2e4a7a"], mantle="stole",
                 mantle_fill="#e6dcc4", hair="short", beard=True, belt="#c9b48a",
                 why="A fisherman with his brother James (Matthew 4:21), so the fishermen's rope belt; a deep "
                     "blue tunic and a cream mantle are a fixed choice. Scripture gives no detail of his dress."),
    "paul": dict(name="Paul", study="christian-life/test-the-spirits.md", robes=["#8a4a2a"], mantle="stole",
                 mantle_fill="#3e3a36", hair="short", beard=True, belt="#5a3d22",
                 why="A travelling tentmaker (Acts 18:3): a rust tunic under a charcoal travelling cloak and a "
                     "leather belt, a fixed choice. Scripture gives no detail of his dress or looks."),
    "elijah": dict(name="Elijah", study="christian-life/when-love-grows-cold.md", robes=["#6d5233"], mantle="stole",
                   mantle_fill="#3f3226", hair="short", hair_color="#5a4a3a", beard="full", coarse=True,
                   belt="#3a2614",
                   why="\"He wore a garment of hair, with a belt of leather about his waist\" (2 Kings 1:8): a coarse "
                       "brown hair garment and a dark leather belt, and the cloak he wrapped his face in and later cast "
                       "on Elisha (1 Kings 19:13, 19), drawn dark brown. A full beard; short hair, so he never reads as "
                       "Jesus, whose hair is long."),
    "james": dict(name="James", study="last-things/they-were-given-white-robes.md", robes=["#2d4f2d"], mantle="stole",
                  mantle_fill="#b8a888", hair="short", beard=True, belt="#c9b48a",
                  why="John's brother, a fisherman in his father's boat (Matthew 4:21): the fishermen's rope belt; a deep "
                      "forest-green tunic and a sand mantle are a fixed choice, kept apart from John's blue and Peter's teal. "
                      "Scripture gives no detail of his dress."),
    "ezekiel": dict(name="Ezekiel", study="last-things/judgment-seat-of-christ.md", robes=["#5e4f7a"], mantle="hood",
                    mantle_fill="#ece6d6", band="#5e4f7a", beard="full",
                    why="\"Ezekiel the priest, the son of Buzi\" among the exiles by the Chebar canal (Ezekiel 1:1-3): a priest's "
                        "pale head cloth, with no temple vestments since he served in exile, over a muted violet tunic, a fixed "
                        "choice. A full beard; Ezekiel 5:1 has him shave it later, a sign-act this costume does not show."),
    "adam": dict(name="Adam", study="last-things/they-were-given-white-robes.md", robes=["#c49a6c"], mantle=None,
                 hair="short", beard=True, short=True, hide=True, edge="#5a3d22",
                 why="\"The LORD God made for Adam and for his wife garments of skins and clothed them\" (Genesis 3:21): a "
                     "knee-length tunic of hide, mottled so it reads as skin and never as cloth. Drawn only after 3:21; "
                     "before it the comic shows the fig leaves on the ground (3:7) and no figure."),
    "eve": dict(name="Eve", study="last-things/they-were-given-white-robes.md", robes=["#cfa77a"], mantle=None,
                hair="long", beard=False, hide=True, edge="#5a3d22",
                why="Genesis 3:21's garments of skins: a full-length hide tunic, mottled like Adam's, and her hair uncovered."),
    "moses": dict(name="Moses", study="spiritual-beings/those-called-gods.md", robes=["#5f7f99"], mantle="hood",
                  mantle_fill="#d9cdb0", band="#5f7f99", hair_color=HAIR_GREY, beard="full",
                  why="A shepherd of Jethro's flock with the staff God made a sign (Exodus 3:1; 4:2-4), so he carries a staff; "
                      "eighty years old when he spoke to Pharaoh (Exodus 7:7), so grey-haired and full-bearded. A dusty "
                      "blue tunic and a pale head cloth are a fixed choice. Scripture gives no detail of his dress."),
    "daniel": dict(name="Daniel", study="spiritual-beings/those-called-gods.md", robes=["#b07a2a"], mantle="stole",
                   mantle_fill="#e6d6a8", hair="short", beard=True,
                   why="An official of the Babylonian and Persian courts (Daniel 2:48; 6:1-3): a saffron courtier's tunic and "
                       "a cream mantle, a fixed choice, kept brighter than Andrew's mustard. Scripture gives no detail of his dress."),
    "joseph": dict(name="Joseph", study="sin/sexual-immorality.md", robes=["#3a8a7a"], mantle=None,
                   hair="short", beard=False, belt="#c9b48a",
                   why="A young man, \"handsome in form and appearance\" (Genesis 39:6), drawn clean-shaven as he "
                       "shaved to stand before Pharaoh (Genesis 41:14). A jade tunic and no outer garment: the "
                       "garment he is remembered by was left in Potiphar's wife's hand (Genesis 39:12), drawn by "
                       "the `garment` prop in sand gold."),
    "magdalene": dict(name="Mary Magdalene", study="jesus/jesus-and-women.md", robes=["#8a3b5c"], mantle="veil",
                      mantle_fill="#e7d3c4", beard=False,
                      why="A woman of means from Magdala who provided for Jesus and the Twelve (Luke 8:2-3), so a dyed plum-rose robe "
                          "and a pale veil, a fixed choice kept apart from the generic women's robes. Scripture gives no detail of her dress."),
    "david": dict(name="David", study="jesus/the-heavenly-pattern/table.md", robes=["#c06a2a"], mantle="stole",
                  mantle_fill="#efe4c8", hair="short", hair_color="#8a3e22", beard=True,
                  why="\"He was ruddy and had beautiful eyes and was handsome\" (1 Samuel 16:12): auburn hair, a young man's "
                      "short beard. A burnt-orange tunic and a cream mantle are a fixed choice, brighter than Paul's rust. "
                      "Scripture gives no detail of his dress."),
    "nebuchadnezzar": dict(name="Nebuchadnezzar", study="last-things/the-image-and-the-kingdoms.md", robes=["#2b1f4f"],
                           mantle="royal", mantle_fill="#e8d9b0", belt=GOLD, collar=True, beard="full",
                           why="King of Babylon (Daniel 1:1; 2:1). Scripture gives no detail of his dress. Background, not Scripture: "
                               "the tall rounded cap and long belted robe of a Neo-Babylonian king, as Nabonidus is shown on his stelae, "
                               "with a gold collar. Deep indigo is a fixed choice, kept apart from the harlot's purple and Ezekiel's violet."),
    "balaam": dict(name="Balaam", study="biblical-figures/the-donkey-and-her-prophet.md", robes=["#46423d"], mantle="stole",
                   mantle_fill="#b08a4a", hair="short", hair_color=HAIR_GREY, beard="full",
                   why="Balaam son of Beor, a diviner hired from Pethor by the Euphrates (Numbers 22:5, 7; Joshua 13:22). "
                       "Scripture gives no detail of his dress or age: a charcoal tunic and an ochre stole are a fixed "
                       "choice, kept apart from every other tunic colour; grey hair and a full beard are a fixed choice."),
    "nathan": dict(name="Nathan", study="christian-life/first-take-the-log-out.md", robes=["#7f8a34"], mantle="stole",
                   mantle_fill="#4a3a28", hair="short", hair_color=HAIR_GREY, beard="full",
                   why="Nathan the prophet, sent by the LORD to David (2 Samuel 12:1). Scripture gives no detail of his "
                       "dress or age: an olive tunic and a dark brown stole are a fixed choice, kept apart from every other "
                       "tunic colour; grey hair and a full beard are a fixed choice, so he reads older than the king."),
    "melchizedek": dict(name="Melchizedek", study="jesus/melchizedek-priesthood.md", robes=["#7a2040"], mantle="stole",
                        mantle_fill="#e8d9b0", hair="short", hair_color=HAIR_GREY, beard="full",
                        why="King of Salem and priest of God Most High (Genesis 14:18). Scripture does not describe his "
                            "dress or age, so a deep wine tunic and a cream stole are a fixed choice, kept apart from every "
                            "other tunic colour and from the harlot's purple and gold (Revelation 17:4). No priest's head "
                            "cloth, since his priesthood is not Levi's (Hebrews 7:6). Grey hair and a full beard are a fixed "
                            "choice; short hair, so he never reads as Jesus, whom he is made like and is not (Hebrews 7:3)."),
    "abram": dict(name="Abram", study="jesus/melchizedek-priesthood.md", robes=["#6a8a5a"], mantle="hood",
                  mantle_fill="#e2d6b8", band="#e2d6b8", hair_color=HAIR_GREY, beard="full",
                  why="Abram the Hebrew (Genesis 14:13), past seventy-five (Genesis 12:4), so grey-haired and "
                      "full-bearded; a herdsman \"very rich in livestock\" who lived in tents (Genesis 13:2-3). A sage "
                      "green tunic and a plain pale head cloth are a fixed choice: the band is left off, so the cloth "
                      "never reads as the priest's blue-banded one. Abraham from Genesis 17:5: tag him with the name "
                      "the passage uses."),
    "zechariah": dict(name="Zechariah", study="israel-and-church/the-priestly-blessing.md", robes=["#f4f0e6"],
                      edge="#b9ab8c", mantle="hood", mantle_fill="#f4f0e6", band="#2f4f7f",
                      hair_color=HAIR_GREY, beard="full",
                      why="A priest of the division of Abijah, serving in the temple when he was chosen to burn incense "
                          "(Luke 1:5, 8-9), so he wears the priest's linen and banded head cloth: the one reserved figure "
                          "who shares the generic priest's colours, because the dress is his office's (Exodus 28:40-42). "
                          "Told apart by grey hair and a full beard: \"I am an old man\" (Luke 1:18)."),
    "apollos": dict(name="Apollos", study="christian-life/is-christ-divided.md", robes=["#9a9aac"], mantle="stole",
                    mantle_fill="#4a3a2c", hair="short", beard=True, belt="#5a3d22",
                    why="\"A Jew named Apollos, a native of Alexandria ... an eloquent man\" (Acts 18:24). Scripture gives "
                        "no detail of his dress or looks, so a cool grey-lilac tunic under a dark brown stole is a fixed "
                        "choice, kept apart from Paul's rust and charcoal so the two servants of 1 Corinthians 3:6 "
                        "never read as one man."),
    "zacchaeus": dict(name="Zacchaeus", study="salvation/justified.md", robes=["#c98872"], mantle="stole",
                      mantle_fill="#2f4a3a", hair="short", beard=True, belt=GOLD,
                      why="\"A chief tax collector and was rich\" (Luke 19:2), so a gold belt; \"small in stature\" (Luke 19:3), "
                          "so the comic file draws him at a smaller scale than anyone he stands beside. A terracotta-rose tunic "
                          "and a dark green stole are a fixed choice, kept apart from every other tunic colour."),
    "jehoshaphat": dict(name="Jehoshaphat", study="salvation/faith.md", robes=["#a63d4a"], mantle="stole",
                        mantle_fill="#e3cf9a", hair="short", beard="full", circlet=True, belt=GOLD,
                        why="King of Judah (2 Chronicles 20:31), who sat \"arrayed\" in his royal robes (2 Chronicles "
                            "18:9): a crimson robe, a pale gold stole and a plain gold circlet. The colours are a fixed "
                            "choice, kept apart from the slate and purple of the parables' king."),
    "jeremiah": dict(name="Jeremiah", study="salvation/the-potter-and-the-clay.md", robes=["#94708a"], mantle="stole",
                     mantle_fill="#3c4048", hair="short", beard="full", belt="#efe8d8",
                     why="Jeremiah son of Hilkiah, of the priests in Anathoth (Jeremiah 1:1). Scripture gives no detail of "
                         "his looks. A pale linen belt, for the linen waistcloth the LORD told him to buy and wear "
                         "(Jeremiah 13:1); a dusty mauve tunic and a slate stole are a fixed choice, kept apart from every "
                         "other tunic colour. Bare-headed, so he never reads as Ezekiel, the other prophet from a priest's "
                         "house. Dark hair: he was called young (Jeremiah 1:6) and Jeremiah 18 is not dated."),
    "isaiah": dict(name="Isaiah", study="salvation/made-holy.md", robes=["#8fbab4"], mantle="stole",
                   mantle_fill="#4a3f38", hair="short", beard=True, belt="#6b5d49",
                   why="Isaiah the son of Amoz (Isaiah 1:1). He wore sackcloth at his waist (Isaiah 20:2), so a coarse "
                       "goat-hair belt. He saw the Lord in the year Uzziah died and prophesied on into Hezekiah's reign "
                       "(Isaiah 1:1; 6:1), so he is drawn dark-haired, a younger man. A pale sea-green tunic and a dark umber "
                       "stole are a fixed choice, kept apart from every other tunic colour."),
    "habakkuk": dict(name="Habakkuk", study="christian-life/even-if-he-does-not.md", robes=["#2f7a4a"], mantle="stole",
                     mantle_fill="#dcc48c", hair="short", beard="full", belt="#6b4a2a",
                     why="Habakkuk the prophet (Habakkuk 1:1; 3:1). Scripture gives no family, age or dress. An emerald tunic, a "
                         "sand stole, dark hair and a full beard are a fixed choice, kept apart from every other tunic colour."),
    "shadrach": dict(name="Shadrach", study="christian-life/even-if-he-does-not.md", robes=["#8a5fb0"], mantle="turban",
                     mantle_fill="#f1ead8", beard=True, belt="#e6d6a8",
                     why="Hananiah, set over the affairs of the province of Babylon (Daniel 1:7; 2:49). The three went into the "
                         "furnace in \"robes, trousers, turbans, and other clothes\" (Daniel 3:21, BSB), so each has a turban and a "
                         "courtier's bright robe. The colours, lilac for him, are a fixed choice."),
    "meshach": dict(name="Meshach", study="christian-life/even-if-he-does-not.md", robes=["#2c86a0"], mantle="turban",
                    mantle_fill="#f1ead8", beard=True, belt="#e6d6a8",
                    why="Mishael (Daniel 1:7), with Shadrach and Abednego in all he does. Turbaned like them (Daniel 3:21); his "
                        "turquoise robe is a fixed choice."),
    "abednego": dict(name="Abednego", study="christian-life/even-if-he-does-not.md", robes=["#c8553d"], mantle="turban",
                     mantle_fill="#f1ead8", beard=True, belt="#e6d6a8",
                     why="Azariah (Daniel 1:7), with Shadrach and Meshach in all he does. Turbaned like them (Daniel 3:21); his "
                         "vermilion robe is a fixed choice."),
}
CAST.update(FIGURES)

# --- poses ---------------------------------------------------------------------------------------
#
# (elbow, hand) for the near arm and the far arm, facing right. A pose is chosen by name in the
# comic file; add one here and every comic can use it.

POSES = {
    "stand":  {"near": ((10, -54), (10, -34)), "far": ((-10, -54), (-10, -34))},
    "point":  {"near": ((22, -72), (40, -76)), "far": ((-10, -54), (-10, -34))},
    "open":   {"near": ((22, -64), (36, -72)), "far": ((-20, -64), (-32, -72))},
    "praise": {"near": ((16, -96), (20, -118)), "far": ((-6, -96), (-4, -118))},
    "raise":  {"near": ((14, -96), (8, -120)), "far": ((16, -62), (28, -62))},
    "shout":  {"near": ((18, -94), (14, -114)), "far": ((22, -72), (40, -76))},
    "hold":   {"near": ((14, -56), (20, -44)), "far": ((-10, -54), (-10, -34))},
    "grope":  {"near": ((22, -66), (38, -64)), "far": ((18, -62), (34, -58))},
    "beg":    {"near": ((18, -58), (32, -56)), "far": ((-10, -54), (-10, -34))},
    "fold":   {"near": ((12, -60), (-4, -58)), "far": ((-12, -60), (6, -60))},
    "look_up": {"near": ((18, -90), (30, -110)), "far": ((-10, -54), (-10, -34))},
    "turn":   {"near": ((4, -56), (-14, -48)), "far": ((-14, -60), (-26, -52))},
    "heart":  {"near": ((14, -58), (4, -70)), "far": ((-10, -54), (-10, -34))},
    "run":    {"near": ((18, -60), (30, -74)), "far": ((-18, -60), (-28, -46))},
    "offer":  {"near": ((20, -60), (36, -58)), "far": ((-10, -54), (-10, -34))},
    "embrace": {"near": ((20, -58), (36, -52)), "far": ((20, -68), (36, -66))},
    # Both hands round a vessel on the wheel: kneel a figure and set a wheel 42 units in front of him.
    "shape":  {"near": ((18, -56), (30, -60)), "far": ((28, -78), (55, -66))},
}

# Where a figure's head sits, in its own units, by stance. The bubble tail aims here.
HEAD = {"stand": (2, -90), "walk": (2, -90), "run": (16, -89), "kneel": (2, -66), "sit": (2, -50), "lie": (90, -16)}
SPEAKER_NAMES = {k: v["name"] for k, v in CAST.items()}


def _arm(shoulder, elbow, hand, fill, edge, skin):
    pts = f"M{shoulder[0]} {shoulder[1]} L{elbow[0]} {elbow[1]} L{hand[0]} {hand[1]}"
    return (f'<path d="{pts}" fill="none" stroke="{edge}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{pts}" fill="none" stroke="{fill}" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{hand[0]}" cy="{hand[1]}" r="4.3" fill="{skin}" stroke="{edge}" stroke-width="0.8"/>')


def _stone(x, y, r=6):
    return (f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r * 0.8:.1f}" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="0.9"/>'
            f'<ellipse cx="{x - r * 0.3:.1f}" cy="{y - r * 0.3:.1f}" rx="{r * 0.35:.1f}" ry="{r * 0.22:.1f}" fill="#c4bbad"/>')


def _prop(kind, hand):
    hx, hy = hand
    if kind == "stone":
        return _stone(hx + 2, hy - 6)
    if kind == "staff":
        return f'<path d="M{hx + 2} {hy - 44} L{hx + 6} 0" stroke="#6b4a2a" stroke-width="3.2" stroke-linecap="round"/>'
    if kind == "scroll":
        return (f'<rect x="{hx - 3}" y="{hy - 14}" width="16" height="12" fill="{CARD}" stroke="{WALL_EDGE}" stroke-width="0.9"/>'
                f'<rect x="{hx - 5}" y="{hy - 16}" width="4" height="16" rx="2" fill="#8d7650"/>'
                f'<rect x="{hx + 13}" y="{hy - 16}" width="4" height="16" rx="2" fill="#8d7650"/>')
    if kind == "spear":
        return (f'<path d="M{hx} {hy + 40} L{hx} {hy - 70}" stroke="#6b4a2a" stroke-width="3"/>'
                f'<path d="M{hx - 4} {hy - 68} L{hx} {hy - 84} L{hx + 4} {hy - 68} Z" fill="{STONE}" stroke="{STONE_EDGE}"/>')
    if kind == "jar":
        return prop_jar(hx, hy + 4, 0.9)
    if kind == "gift":
        return prop_gift(hx, hy + 4, 0.8)
    if kind == "loaf":
        return prop_loaf(hx, hy + 2, 1.0)
    if kind == "load":
        # Carried on the back, whatever the hand does; the hand grips the strap.
        return prop_load(-20, -58, 1.0) + f'<path d="M-10 -84 L{hx} {hy}" stroke="#5a3d22" stroke-width="2"/>'
    if kind == "yoke":
        return prop_yoke(hx + 4, hy + 6, 0.7)
    if kind == "robe":
        # A white robe held out folded over the hand, the gift before any work is weighed (Isaiah 61:10).
        return (f'<path d="M{hx - 6} {hy - 4} H{hx + 22} L{hx + 26} {hy + 30} Q{hx + 10} {hy + 36} {hx - 4} {hy + 28} Z" '
                f'fill="#fdfbf5" stroke="#a99f88" stroke-width="1"/>'
                f'<path d="M{hx + 4} {hy} L{hx + 6} {hy + 30} M{hx + 14} {hy} L{hx + 17} {hy + 32}" stroke="#d8d0bc" stroke-width="1"/>')
    if kind == "crown":
        return prop_crown(hx + 6, hy + 2, 0.8)
    if kind == "palm":
        # A palm branch held up (Revelation 7:9; John 12:13).
        out = [f'<path d="M{hx} {hy + 6} Q{hx + 4} {hy - 30} {hx + 2} {hy - 58}" fill="none" stroke="#5a7a3a" stroke-width="2.4"/>']
        for k in range(7):
            yy = hy - 14 - k * 7
            out.append(f'<path d="M{hx + 3} {yy} q-14 -2 -18 6 M{hx + 3} {yy} q14 -2 18 6" fill="none" stroke="#6f9a45" stroke-width="2.2"/>')
        return "".join(out)
    if kind == "shofar":
        # A ram's-horn trumpet raised to the lips (Ezekiel 33:3).
        return (f'<path d="M{hx - 2} {hy} Q{hx - 6} {hy - 16} {hx - 14} {hy - 22} Q{hx + 4} {hy - 30} {hx + 14} {hy - 12} '
                f'Q{hx + 8} {hy - 12} {hx + 4} {hy - 2} Z" fill="#d9c08a" stroke="#7a6326" stroke-width="1"/>')
    if kind == "coin":
        # One denarius (Matthew 20:2, 9), a small silver coin, drawn far larger than life so it reads.
        return (f'<circle cx="{hx + 4}" cy="{hy - 6}" r="6" fill="#d9dbe0" stroke="#6d7078" stroke-width="1.2"/>'
                f'<circle cx="{hx + 4}" cy="{hy - 6}" r="3.8" fill="none" stroke="#8d9199" stroke-width="0.8"/>')
    if kind == "pearl":
        # The "one pearl of great value" (Matthew 13:46), held up between finger and thumb: one white
        # pearl with a sheen and a soft glow, drawn large enough to read at panel size.
        return (f'<circle cx="{hx + 3}" cy="{hy - 9}" r="11" fill="{GLOW}" opacity="0.6"/>'
                f'<circle cx="{hx + 3}" cy="{hy - 9}" r="5.6" fill="#f8f5ee" stroke="#a9a091" stroke-width="0.9"/>'
                f'<circle cx="{hx + 1.4}" cy="{hy - 10.8}" r="1.8" fill="#ffffff"/>'
                f'<path d="M{hx - 1} {hy - 6} q4 3 8 -1" fill="none" stroke="#d9d0e4" stroke-width="1"/>')
    if kind == "garment":
        # Joseph's garment, caught and left in her hand (Genesis 39:12): a cloth hanging from the fist.
        return (f'<path d="M{hx - 4} {hy - 4} Q{hx + 8} {hy - 8} {hx + 10} {hy} Q{hx + 16} {hy + 22} {hx + 8} {hy + 40} '
                f'Q{hx - 2} {hy + 44} {hx - 8} {hy + 36} Q{hx - 2} {hy + 18} {hx - 4} {hy - 4} Z" '
                f'fill="#d9b26a" stroke="#8d7650" stroke-width="1"/>'
                f'<path d="M{hx + 2} {hy + 2} Q{hx + 6} {hy + 20} {hx + 2} {hy + 38}" fill="none" stroke="#b8935a" stroke-width="1.2"/>')
    if kind == "cup":
        # The "golden cup" in the harlot's hand (Revelation 17:4; Jeremiah 51:7).
        return (f'<path d="M{hx - 7} {hy - 18} H{hx + 9} Q{hx + 8} {hy - 6} {hx + 1} {hy - 4} Q{hx - 6} {hy - 6} {hx - 7} {hy - 18} Z" '
                f'fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.9"/>'
                f'<path d="M{hx + 1} {hy - 4} V{hy + 3} M{hx - 4} {hy + 3} H{hx + 6}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>')
    if kind == "supper_cup":
        # The cup of the Last Supper (Luke 22:20). The Gospels do not describe it, so it is plain
        # fired clay, distinct from the harlot's golden cup.
        return (f'<path d="M{hx - 7} {hy - 17} H{hx + 9} Q{hx + 8} {hy - 5} {hx + 1} {hy - 3} Q{hx - 6} {hy - 5} {hx - 7} {hy - 17} Z" '
                f'fill="#a8714a" stroke="#6b4a2a" stroke-width="0.9"/>'
                f'<path d="M{hx - 6} {hy - 15} H{hx + 8}" stroke="#7a2e2a" stroke-width="2"/>'
                f'<path d="M{hx + 1} {hy - 3} V{hy + 2} M{hx - 4} {hy + 2} H{hx + 6}" stroke="#6b4a2a" stroke-width="1.8"/>')
    if kind == "lamp":
        return (f'<path d="M{hx - 8} {hy - 4} Q{hx} {hy + 4} {hx + 10} {hy - 4} Z" fill="#b5835a" stroke="#6b4a2a" stroke-width="0.8"/>'
                f'<path d="M{hx + 9} {hy - 5} q2 -8 -1 -12 q-1 6 -3 8 z" fill="{GOLD}"/>')
    return ""


def _eye(kind, length=1.0):
    """What is in a figure's eye, in figure units (the eye at (10, -93), facing right). "beam" is
    the δοκός of Matthew 7:3-5, a roof timber jutting from the eye; `length` scales it, and at the
    default it runs past the edge of most panels, which is the joke Jesus told. "speck" is the
    κάρφος, a splinter too small to see, so a faint dashed ring shows where it is."""
    if kind == "beam":
        L = 230 * length
        out = [f'<path d="M6 -97 L{L:.0f} -104 L{L + 2:.0f} -88 L6 -90 Z" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="1"/>']
        for k, yy in enumerate((-95, -92.5)):
            out.append(f'<path d="M{20 + k * 14} {yy} Q{L * 0.4:.0f} {yy - 2.5} {L * (0.7 + k * 0.2):.0f} {yy - 3 + k * 2}" '
                       f'fill="none" stroke="{WOOD_GRAIN}" stroke-width="0.8"/>')
        out.append(f'<ellipse cx="{L + 1:.0f}" cy="-96" rx="3" ry="8" fill="#c79b67" stroke="{WOOD_EDGE}" stroke-width="0.8"/>'
                   f'<ellipse cx="{L + 1:.0f}" cy="-96" rx="1.4" ry="4" fill="none" stroke="{WOOD_GRAIN}" stroke-width="0.6"/>')
        return "".join(out)
    if kind == "speck":
        return (f'<circle cx="11" cy="-93" r="5.5" fill="none" stroke="{RED}" stroke-width="0.9" stroke-dasharray="1.6 1.4"/>'
                f'<path d="M10 -94 L12.5 -92.4" stroke="{WOOD_EDGE}" stroke-width="1.1" stroke-linecap="round"/>')
    return ""


def figure(who, x, y, s=1.0, face=1, pose="stand", stance="stand", holds=None, tone=0, eye=None, beam=1.0, bow=False):
    """One cast member. (x, y) is the feet; face 1 looks right, -1 left; tone picks a robe. `eye`
    puts a beam or a speck in the eye (Matthew 7:3-5); `beam` scales the beam's length. `bow` tips the
    head forward, for one who "would not even lift up his eyes to heaven" (Luke 18:13)."""
    c = CAST[who]
    robe = c["robes"][tone % len(c["robes"])]
    edge = c.get("edge", "#2a2016")
    skin = SKINS[(tone + len(who)) % len(SKINS)]
    p = POSES[pose]
    if c.get("child"):
        s *= 0.72
    kneel = stance == "kneel"
    sit = stance == "sit"
    up = {"kneel": 24, "sit": 40}.get(stance, 0)
    if stance == "lie":
        # Laid on the ground, head toward the side the figure faces (Revelation 11:8).
        g = [f'<g transform="translate({x:.1f} {y - 16 * s:.1f}) rotate({90 * face}) scale({s * c.get("build", 1):.3f} {s:.3f})">']
    else:
        g = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s * face * c.get("build", 1):.3f} {s:.3f})">']
    if stance == "run":
        g.append('<g transform="rotate(9)">')
    if c.get("glow"):
        g.append(f'<ellipse cx="0" cy="{-52 + up}" rx="46" ry="70" fill="url(#comic-glow)"/>')

    upper = [f'<g transform="translate(0 {up})">'] if up else []
    # Far arm and the far side of a mantle sit behind the body.
    if c.get("mantle") == "stole" and not up:
        upper.append(f'<path d="M-12 -76 Q-24 -44 -21 -8 L-13 -10 Q-14 -44 -6 -76 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.8"/>')
    upper.append(_arm((-5, -74), *p["far"], _shade(robe), edge, skin))
    if up:
        upper.append('</g>')
    g += upper

    # Feet and robe.
    if sit:
        # Cross-legged on the ground: the robe spreads into a low mound around the knees.
        g.append(f'<path d="M-13 -38 Q0 -42 13 -38 Q15 -22 24 -10 Q28 -2 22 2 H-22 Q-28 -2 -24 -10 '
                 f'Q-15 -22 -13 -38 Z" fill="{robe}" stroke="{edge}" stroke-width="1"/>'
                 f'<path d="M-16 -8 Q0 -14 18 -8" fill="none" stroke="{FOLD}" stroke-width="1.2"/>')
    elif kneel:
        g.append(f'<ellipse cx="-14" cy="-1" rx="7" ry="3" fill="{SANDAL}"/>')
        g.append(f'<path d="M-13 -54 Q0 -59 13 -54 Q16 -30 14 -20 Q24 -16 26 -5 Q26 0 21 0 H-12 '
                 f'Q-19 -2 -17 -12 Q-16 -30 -13 -54 Z" fill="{robe}" stroke="{edge}" stroke-width="1"/>')
        g.append(f'<path d="M-6 -40 Q-4 -24 -8 -6 M6 -44 Q10 -30 8 -18" fill="none" stroke="{FOLD}" stroke-width="1.2"/>')
        if c.get("apron"):
            g.append(f'<path d="M-8 -48 H11 Q15 -28 14 -20 Q22 -14 22 -4 H-8 Q-12 -26 -8 -48 Z" fill="{c["apron"]}" stroke="{edge}" stroke-width="0.8"/>'
                     f'<path d="M-2 -32 l5 9 M8 -24 l4 8" stroke="{CLAY}" stroke-width="2.4" stroke-linecap="round" opacity="0.8"/>')
    elif stance == "run":
        # Running, for the father of Luke 15:20 (δραμών): the body leans into it (the rotation on the
        # group), the robe streams behind and the legs stride below it.
        shoe = skin if c.get("barefoot") else SANDAL
        g.append(f'<path d="M-5 -34 L-19 -20 L-35 -21" fill="none" stroke="{edge}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<path d="M-5 -34 L-19 -20 L-35 -21" fill="none" stroke="{skin}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<ellipse cx="-38" cy="-18" rx="3.2" ry="7" fill="{shoe}"/>'
                 f'<path d="M7 -34 L21 -21 L21 -4" fill="none" stroke="{edge}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<path d="M7 -34 L21 -21 L21 -4" fill="none" stroke="{skin}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<ellipse cx="24" cy="-2" rx="7.5" ry="3" fill="{shoe}"/>'
                 f'<path d="M-13 -78 Q-17 -50 -33 -25 Q-24 -20 -16 -23 Q-6 -16 4 -19 Q14 -15 23 -24 Q18 -46 13 -78 Q0 -83 -13 -78 Z" '
                 f'fill="{robe}" stroke="{edge}" stroke-width="1"/>'
                 f'<path d="M-7 -60 Q-12 -40 -21 -25 M2 -60 Q0 -38 -5 -21 M10 -54 Q13 -38 14 -21" fill="none" stroke="{FOLD}" stroke-width="1.2"/>')
    else:
        spread = 12 if stance == "walk" else 7
        hem = 21 if stance == "walk" else 19
        if c.get("short"):
            g.append(f'<path d="M-6 -30 V-2 M7 -30 V-2" stroke="{skin}" stroke-width="5"/>')
        shoe = skin if c.get("barefoot") else SANDAL
        g.append(f'<ellipse cx="{-spread}" cy="0" rx="7" ry="3" fill="{shoe}"/>'
                 f'<ellipse cx="{spread + 2}" cy="0" rx="7" ry="3" fill="{shoe}"/>')
        bottom = -28 if c.get("short") else -2
        ragged = ""
        if c.get("ragged"):
            ragged = " ".join(f"L{-hem + i * hem / 4:.1f} {bottom + (3 if i % 2 else -2)}" for i in range(9))
        hemline = ragged if ragged else f"Q0 {bottom + 5} {hem} {bottom}"
        start = f"M-13 -78 Q-17 -40 {-hem} {bottom}"
        g.append(f'<path d="{start} {hemline} L{hem} {bottom} Q17 -40 13 -78 Q0 -83 -13 -78 Z" '
                 f'fill="{robe}" stroke="{edge}" stroke-width="1"/>')
        g.append(f'<path d="M-7 -60 Q-9 -30 -10 {bottom - 2} M4 -62 Q6 -30 5 {bottom} M12 -50 Q15 -30 15 {bottom - 2}" '
                 f'fill="none" stroke="{FOLD}" stroke-width="1.2"/>'
                 f'<path d="M-2 -66 Q-1 -36 -3 {bottom - 2}" fill="none" stroke="{LITE}" stroke-width="1.6"/>')
        if c.get("coarse"):
            # Sackcloth: goat's hair, coarsely woven, the dress of mourning (Revelation 11:3).
            g.append('<path d="M-9 -74 V-6 M-3 -76 V-4 M3 -76 V-4 M9 -74 V-6 M14 -60 V-8" stroke="#00000040" '
                     'stroke-width="1" stroke-dasharray="2 2.5"/>'
                     '<path d="M-15 -62 H15 M-17 -36 H17 M-18 -16 H18" stroke="#ffffff22" stroke-width="1" stroke-dasharray="3 2"/>')
        if c.get("hide"):
            # Skins (Genesis 3:21): darker blotches, so the tunic reads as hide.
            g.append('<g fill="#00000026"><ellipse cx="-7" cy="-62" rx="4" ry="3"/><ellipse cx="6" cy="-40" rx="5" ry="3.5"/>'
                     '<ellipse cx="-9" cy="-24" rx="3.5" ry="2.5"/><ellipse cx="9" cy="-66" rx="3" ry="2"/></g>')
        if c.get("pleated"):
            g.append('<path d="M-10 -40 L-13 -4 M-5 -42 L-6 -2 M0 -43 V-2 M5 -42 L6 -2 M10 -40 L13 -4" '
                     'stroke="#00000018" stroke-width="0.9"/>')
        if c.get("apron"):
            g.append(f'<path d="M-8 -70 H10 L14 -14 Q2 -10 -11 -14 Z" fill="{c["apron"]}" stroke="{edge}" stroke-width="0.8"/>'
                     f'<path d="M-4 -40 l5 9 M5 -32 l4 8" stroke="{CLAY}" stroke-width="2.4" stroke-linecap="round" opacity="0.8"/>')
        if c.get("ragged"):
            g.append(f'<rect x="-11" y="-30" width="7" height="6" fill="{_shade(robe)}" transform="rotate(-8 -8 -27)"/>'
                     f'<rect x="6" y="-58" width="6" height="5" fill="{_shade(robe)}"/>')

    top = [f'<g transform="translate(0 {up})">'] if up else []
    # Belt.
    top.append(f'<path d="M-14 -48 Q0 -44 15 -48 L15 -43 Q0 -39 -15 -43 Z" fill="{c.get("belt", "#00000035")}"/>')
    m = c.get("mantle")
    if m == "stole" and up:
        # Kneeling, the robe ends at the waist line, so the stole is cut to the torso.
        top.append(f'<path d="M-13 -78 Q-6 -81 -2 -80 L12 -50 L5 -46 Q0 -60 -13 -70 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.8"/>')
    elif m == "stole":
        top.append(f'<path d="M-13 -78 Q-6 -81 -2 -80 L19 -28 L12 -22 Q2 -44 -13 -70 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.8"/>'
                   f'<path d="M-6 -74 L12 -32" stroke="{FOLD}" stroke-width="1.2"/>')
    # Head.
    if bow:
        top.append('<g transform="rotate(24 1 -78)">')
    top.append(f'<rect x="-2" y="-82" width="7" height="6" fill="{skin}"/>')
    top.append(f'<circle cx="2" cy="-90" r="12" fill="{skin}" stroke="{edge}" stroke-width="0.8"/>')
    hair = HAIR_GREY if who == "authority" and tone % 3 == 2 else c.get("hair_color", HAIR)
    if c.get("hair") == "long":
        top.append(f'<path d="M-10 -94 Q-6 -105 6 -103 Q13 -101 14 -95 Q5 -97 -1 -93 Q-3 -84 -6 -72 '
                   f'Q-12 -72 -14 -76 Q-12 -84 -10 -94 Z" fill="{hair}"/>')
    elif c.get("hair") == "wig":
        # A shoulder-length Egyptian wig, squared off at the jaw.
        top.append(f'<path d="M-12 -94 Q-8 -106 4 -105 Q15 -103 15 -94 L15 -86 Q9 -92 6 -95 Q2 -93 0 -90 '
                   f'L0 -76 L-14 -76 Q-15 -86 -12 -94 Z" fill="{hair}"/>')
    elif c.get("hair") == "short":
        top.append(f'<path d="M-10 -93 Q-6 -105 6 -103 Q13 -101 14 -95 Q5 -97 -1 -93 Q-3 -86 -7 -82 '
                   f'Q-11 -86 -10 -93 Z" fill="{hair}"/>')
    if m == "shawl":
        top.append(f'<path d="M13 -99 Q2 -113 -12 -98 Q-17 -86 -16 -78 Q-23 -64 -22 -46 Q0 -42 19 -48 '
                   f'Q20 -66 14 -78 Q8 -84 9 -92 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.9"/>')
        for off in (0, 5):
            top.append(f'<path d="M-22 {-52 - off} Q0 {-48 - off} 19 {-54 - off}" fill="none" stroke="{c["stripe"]}" stroke-width="2"/>')
        for tx, ty in ((-21, -46), (18, -48)):
            top.append(f'<path d="M{tx - 2} {ty} v9 M{tx} {ty} v11 M{tx + 2} {ty} v9" stroke="{c["stripe"]}" stroke-width="1"/>')
        top.append(f'<path d="M-6 -104 Q-10 -90 -14 -70 M4 -86 Q0 -70 4 -52" fill="none" stroke="{FOLD}" stroke-width="1.1"/>')
    elif m == "hood":
        top.append(f'<path d="M13 -98 Q2 -112 -12 -98 Q-16 -86 -18 -70 L-8 -70 Q-4 -82 9 -92 Z" '
                   f'fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.9"/>'
                   f'<path d="M-11 -100 Q2 -108 13 -99" fill="none" stroke="{c["band"]}" stroke-width="3"/>')
    elif m == "turban":
        # A wound cloth, for the three men bound "in their... turbans" (Daniel 3:21).
        top.append(f'<path d="M-12 -94 Q-17 -108 -4 -112 Q8 -116 16 -107 Q20 -99 15 -95 Q2 -101 -12 -94 Z" '
                   f'fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.9"/>'
                   f'<path d="M-13 -99 Q2 -108 17 -101 M-11 -105 Q2 -113 13 -109 M-8 -96 Q4 -112 6 -113" fill="none" stroke="{FOLD}" stroke-width="1.2"/>')
    elif m == "veil" and up:
        # Kneeling or seated, the upper body is lowered by `up`; a full-length veil would hang below the floor.
        b = -6 - up
        top.append(f'<path d="M13 -98 Q2 -113 -12 -98 Q-18 -84 -19 {b} L-12 {b - 2} '
                   f'Q-11 -60 -6 -74 Q2 -84 9 -92 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.9"/>')
    elif m == "veil":
        top.append(f'<path d="M13 -98 Q2 -113 -12 -98 Q-18 -80 -20 -40 Q-21 -16 -18 -6 L-12 -8 '
                   f'Q-12 -40 -6 -74 Q2 -84 9 -92 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.9"/>')
    elif m == "royal":
        # A tall rounded royal cap, banded at the brow (Babylonian background; see FIGURES["nebuchadnezzar"]).
        top.append(f'<path d="M-11 -96 Q-12 -122 2 -124 Q16 -122 15 -96 Z" fill="{c["mantle_fill"]}" stroke="{edge}" stroke-width="0.9"/>'
                   f'<path d="M-11 -97 Q2 -101 15 -97" fill="none" stroke="{GOLD_EDGE}" stroke-width="3"/>'
                   f'<path d="M-6 -104 Q2 -107 10 -104 M-4 -112 Q2 -114 8 -112" fill="none" stroke="{GOLD_EDGE}" stroke-width="1" opacity="0.8"/>')
    elif m == "helmet":
        top.append(f'<path d="M-11 -92 Q-10 -106 3 -106 Q15 -105 15 -93 Z" fill="{c["mantle_fill"]}" stroke="{STONE_EDGE}" stroke-width="1"/>'
                   f'<path d="M-6 -106 Q2 -118 12 -106" fill="none" stroke="{RED}" stroke-width="4"/>'
                   f'<path d="M-11 -92 L-12 -80" stroke="{STONE_EDGE}" stroke-width="3"/>')
    if c.get("collar"):
        # A broad collar of gold and coloured beads across the shoulders.
        top.append(f'<path d="M-13 -78 Q2 -66 15 -78 L15 -73 Q2 -60 -13 -73 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.8"/>'
                   f'<path d="M-11 -75 Q2 -66 13 -75" fill="none" stroke="#2f6f8f" stroke-width="1.4"/>')
    if c.get("circlet"):
        # A plain gold circlet with three low points, for a parable's king.
        top.append(f'<path d="M-11 -99 L-11 -104 L-6 -101 L2 -108 L10 -101 L15 -104 L15 -98 Q2 -95 -11 -99 Z" '
                   f'fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.9"/>')
    if c.get("phylactery"):
        top.append(f'<rect x="7" y="-106" width="7" height="6" fill="#1f1810" transform="rotate(18 10 -103)"/>')
    if c.get("beard") == "full":
        # Jaw to jaw and past the chin, with a moustache; the face above it stays blank.
        top.append(f'<path d="M-3 -88 Q-5 -78 1 -72 Q7 -66 13 -69 Q17 -73 16 -86 Q14 -84 10 -85 '
                   f'Q5 -86 3 -83 Q1 -86 -3 -88 Z" fill="{hair}"/>'
                   f'<path d="M7 -86 Q11 -89 15.5 -86.5 Q15 -81 8 -82 Z" fill="{hair}"/>')
    elif c.get("beard"):
        top.append(f'<path d="M7 -84 Q10 -81 14 -85 Q14 -77 9 -74 Q5 -75 5 -80 Z" fill="{hair}"/>')
    if eye:
        top.append(_eye(eye, beam))
    if bow:
        top.append('</g>')
    # Near arm, then whatever the hand holds.
    near_elbow, near_hand = p["near"]
    top.append(_arm((7, -74), near_elbow, near_hand, robe, edge, skin))
    if c.get("ring"):
        top.append(f'<circle cx="{near_hand[0]}" cy="{near_hand[1]}" r="2.6" fill="none" stroke="{GOLD}" stroke-width="2"/>')
    if holds:
        top.append(_prop(holds, near_hand))
    if up:
        top.append('</g>')
    g += top
    if stance == "run":
        g.append('</g>')
    g.append('</g>')
    hx, hy = HEAD.get(stance, HEAD["stand"])
    return "".join(g), (x + hx * s * face, y + hy * s, s)


def _shade(hexcol, k=0.82):
    r, g_, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return f"#{int(r * k):02x}{int(g_ * k):02x}{int(b * k):02x}"


# --- scenes --------------------------------------------------------------------------------------
#
# A scene draws a panel's background in panel coordinates (0, 0)-(w, h); the ground line is at
# GROUND_AT * h. Add a scene here and every comic can name it.

GROUND_AT = 0.86


def _sky(w, h, kind, gid):
    top, low = SKIES[kind]
    return [f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
            f'<stop offset="1" stop-color="{low}"/></linearGradient></defs>',
            f'<rect width="{w}" height="{h}" fill="url(#{gid})"/>']


def _floor(w, h, fill=GROUND, near=GROUND_NEAR):
    gy = h * GROUND_AT
    return [f'<rect x="0" y="{gy - 26:.1f}" width="{w}" height="{h - gy + 26:.1f}" fill="{fill}"/>',
            f'<path d="M0 {gy + 4:.1f} Q{w / 2:.1f} {gy - 6:.1f} {w} {gy + 6:.1f} V{h} H0 Z" fill="{near}"/>']


def _paving(w, h):
    gy = h * GROUND_AT
    out = [f'<rect x="0" y="{gy - 26:.1f}" width="{w}" height="{h - gy + 26:.1f}" fill="#d7ccb2"/>']
    for i in range(1, 4):
        yy = gy - 26 + i * (h - gy + 26) / 4
        out.append(f'<path d="M0 {yy:.1f} H{w}" stroke="#b8aa8a" stroke-width="1"/>')
    for i in range(-6, 16):
        x0 = i * w / 10
        out.append(f'<path d="M{w / 2 + (x0 - w / 2) * 0.55:.1f} {gy - 26:.1f} L{x0:.1f} {h}" stroke="#c4b796" stroke-width="0.8"/>')
    return out


def _column(x, top, bottom, wd=18):
    return (f'<rect x="{x - wd / 2:.1f}" y="{top:.1f}" width="{wd}" height="{bottom - top:.1f}" fill="#e6dcc4" stroke="{WALL_EDGE}" stroke-width="1"/>'
            f'<path d="M{x - wd / 2 + 5:.1f} {top + 8:.1f} V{bottom - 8:.1f} M{x + wd / 2 - 5:.1f} {top + 8:.1f} V{bottom - 8:.1f}" stroke="#cbbd9c" stroke-width="1"/>'
            f'<rect x="{x - wd / 2 - 4:.1f}" y="{top:.1f}" width="{wd + 8}" height="7" fill="#e6dcc4" stroke="{WALL_EDGE}" stroke-width="1"/>'
            f'<rect x="{x - wd / 2 - 4:.1f}" y="{bottom - 7:.1f}" width="{wd + 8}" height="7" fill="#e6dcc4" stroke="{WALL_EDGE}" stroke-width="1"/>')


def scene_colonnade(w, h, sky, gid):
    """A covered portico: a row of columns under a roof beam, paving underfoot (John 10:23)."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    out.append(f'<rect x="0" y="{gy - 60:.1f}" width="{w}" height="40" fill="{WALL}" stroke="{WALL_EDGE}" stroke-width="0.8"/>')
    out += _paving(w, h)
    beam = h * 0.07
    out.append(f'<rect x="0" y="0" width="{w}" height="{beam + 16:.1f}" fill="#d9ccae"/>'
               f'<path d="M0 {beam + 16:.1f} H{w}" stroke="{WALL_EDGE}" stroke-width="1.5"/>'
               f'<path d="M0 {beam + 6:.1f} H{w}" stroke="{WALL_EDGE}" stroke-width="0.8"/>')
    n = max(3, int(w // 110) + 1)
    for i in range(n):
        out.append(_column(24 + i * (w - 48) / (n - 1), beam + 16, gy - 20))
    return out


def scene_temple(w, h, sky, gid):
    """Temple courts: Herodian ashlar with drafted margins, the sanctuary beyond."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    out.append(f'<rect x="{w * 0.55:.1f}" y="{h * 0.18:.1f}" width="{w * 0.3:.1f}" height="{gy - h * 0.18:.1f}" fill="#efe6cf" stroke="{WALL_EDGE}"/>'
               f'<rect x="{w * 0.65:.1f}" y="{h * 0.3:.1f}" width="{w * 0.1:.1f}" height="{h * 0.22:.1f}" fill="{GOLD}" stroke="{GOLD_EDGE}"/>')
    top = gy - h * 0.34
    out.append(f'<rect x="0" y="{top:.1f}" width="{w}" height="{gy - top:.1f}" fill="{WALL}"/>')
    rows = 4
    for r in range(rows):
        yy = top + r * (gy - top) / rows
        off = 0 if r % 2 else 30
        for i in range(-1, int(w // 60) + 2):
            out.append(f'<rect x="{i * 60 + off + 3:.1f}" y="{yy + 3:.1f}" width="54" height="{(gy - top) / rows - 6:.1f}" '
                       f'fill="none" stroke="{WALL_EDGE}" stroke-width="0.8"/>')
    out += _paving(w, h)
    return out


def scene_sanctuary(w, h, sky, gid):
    """Inside Solomon's temple, as Isaiah saw it filled with smoke (Isaiah 6:1, 4): walls of carved cedar
    overlaid with gold, palm trees between the panels, a gold floor (1 Kings 6:18, 21-22, 29-30)."""
    gy = h * GROUND_AT - 26
    out = [f'<rect width="{w}" height="{h}" fill="#7c5a2f"/>']
    n = max(3, round(w / 92))
    pw = w / n
    for i in range(n):
        x = i * pw
        out.append(f'<rect x="{x + 5:.1f}" y="-4" width="{pw - 10:.1f}" height="{gy - 6:.1f}" fill="#96703a" stroke="#5f4422" stroke-width="1.4"/>'
                   f'<rect x="{x + 11:.1f}" y="-4" width="{pw - 22:.1f}" height="{gy - 14:.1f}" fill="none" stroke="#c39a4e" stroke-width="1" opacity="0.7"/>')
        cx, cy = x + pw / 2, gy - 20
        out.append(f'<g stroke="#c9a257" fill="none" stroke-linecap="round" opacity="0.75"><path d="M{cx:.1f} {cy:.1f} V{cy - 62:.1f}" stroke-width="4"/>'
                   + "".join(f'<path d="M{cx:.1f} {cy - 62:.1f} q{d * 0.6:.1f} {-16 + abs(d) * 0.2:.1f} {d} {-8 + abs(d) * 0.75:.1f}" stroke-width="2.4"/>'
                             for d in (-26, -17, -7, 7, 17, 26)) + '</g>')
    out.append(f'<rect x="0" y="{gy:.1f}" width="{w}" height="{h - gy:.1f}" fill="#a67f3f"/>'
               f'<path d="M0 {gy:.1f} H{w}" stroke="#5f4422" stroke-width="2"/>')
    for i in range(-2, n + 3):
        out.append(f'<path d="M{w / 2 + (i - n / 2) * pw * 0.8:.1f} {gy:.1f} L{w / 2 + (i - n / 2) * pw * 1.6:.1f} {h}" stroke="#7c5a2f" stroke-width="1" opacity="0.6"/>')
    # The smoke that filled the house (6:4): soft banks, thickest at the top.
    out.append(f'<defs><radialGradient id="{gid}s"><stop offset="0" stop-color="#efe6d6" stop-opacity="0.62"/>'
               '<stop offset="1" stop-color="#efe6d6" stop-opacity="0"/></radialGradient></defs>')
    for k in range(9):
        out.append(f'<ellipse cx="{w * ((k * 0.37) % 1):.1f}" cy="{h * (0.02 + 0.17 * (k % 4)):.1f}" rx="{120 + 22 * (k % 3)}" ry="{38 + 8 * (k % 2)}" fill="url(#{gid}s)"/>')
    return out


def scene_synagogue(w, h, sky, gid):
    """A street with a synagogue, its door dark (John 9:22, 34)."""
    out = _sky(w, h, sky, gid)
    out += _floor(w, h)
    gy = h * GROUND_AT
    bx, bw, bt = w * 0.08, w * 0.42, h * 0.22
    out.append(f'<path d="M{bx:.1f} {gy - 20:.1f} V{bt + 30:.1f} L{bx + bw / 2:.1f} {bt:.1f} L{bx + bw:.1f} {bt + 30:.1f} V{gy - 20:.1f} Z" '
               f'fill="{WALL}" stroke="{WALL_EDGE}" stroke-width="1.2"/>')
    for i in range(4):
        cx = bx + bw * (0.14 + i * 0.24)
        out.append(f'<rect x="{cx - 4:.1f}" y="{bt + 36:.1f}" width="8" height="{gy - bt - 56:.1f}" fill="#fffdf7" stroke="{WALL_EDGE}" stroke-width="0.6"/>')
    dx = bx + bw / 2
    out.append(f'<path d="M{dx - 18:.1f} {gy - 20:.1f} V{gy - 70:.1f} Q{dx:.1f} {gy - 88:.1f} {dx + 18:.1f} {gy - 70:.1f} V{gy - 20:.1f} Z" fill="#3e3122"/>')
    return out


def scene_pool(w, h, sky, gid):
    """Steps down to a pool (Siloam, John 9:7)."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    out.append(f'<rect x="0" y="{gy - 26:.1f}" width="{w}" height="{h - gy + 26:.1f}" fill="{WALL}"/>')
    for i in range(4):
        yy = gy - 26 + i * 9
        out.append(f'<path d="M0 {yy:.1f} H{w}" stroke="{WALL_EDGE}" stroke-width="0.9"/>')
    out.append(f'<rect x="0" y="{gy + 10:.1f}" width="{w}" height="{h - gy:.1f}" fill="{WATER}"/>')
    for i in range(6):
        xx = (i + 0.5) * w / 6
        out.append(f'<path d="M{xx - 14:.1f} {gy + 22:.1f} q7 -4 14 0 t14 0" fill="none" stroke="#ffffff66" stroke-width="1.2"/>')
    return out


def scene_hills(w, h, sky, gid):
    """Open country: two ridges and a field."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    out.append(f'<path d="M0 {gy - 60:.1f} Q{w * 0.25:.1f} {gy - 110:.1f} {w * 0.5:.1f} {gy - 70:.1f} Q{w * 0.75:.1f} {gy - 40:.1f} {w} {gy - 90:.1f} V{h} H0 Z" fill="#c7b78f"/>')
    out += _floor(w, h)
    return out


def scene_plain(w, h, sky, gid):
    out = _sky(w, h, sky, gid)
    out += _floor(w, h)
    return out


def scene_room(w, h, sky, gid):
    """An interior: plastered wall, a lamp niche, beaten-earth floor."""
    gy = h * GROUND_AT
    out = [f'<rect width="{w}" height="{h}" fill="#e3d6b8"/>',
           f'<path d="M{w * 0.7:.1f} {h * 0.42:.1f} v-24 q14 -16 28 0 v24 z" fill="#c9b893" stroke="{WALL_EDGE}" stroke-width="0.8"/>',
           _prop("lamp", (w * 0.7 + 12, h * 0.42 - 2))]
    out.append(f'<rect x="0" y="{gy - 20:.1f}" width="{w}" height="{h - gy + 20:.1f}" fill="#bfa982"/>')
    return out


def scene_shore(w, h, sky, gid):
    """A lake shore: water to the far hills, a fishing boat drawn up, shingle underfoot (John 21)."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    hz = gy - 70
    out.append(f'<path d="M0 {hz - 14:.1f} Q{w * 0.3:.1f} {hz - 34:.1f} {w * 0.6:.1f} {hz - 16:.1f} Q{w * 0.85:.1f} {hz - 6:.1f} {w} {hz - 22:.1f} V{hz} H0 Z" fill="#9aa48a"/>')
    out.append(f'<rect x="0" y="{hz:.1f}" width="{w}" height="{gy - hz:.1f}" fill="{WATER}"/>')
    for i in range(7):
        xx, yy = (i + 0.5) * w / 7, hz + 14 + (i % 3) * 14
        out.append(f'<path d="M{xx - 16:.1f} {yy:.1f} q8 -4 16 0 t16 0" fill="none" stroke="#ffffff55" stroke-width="1.2"/>')
    bx, by = w * 0.84, gy - 22
    out.append(f'<path d="M{bx - 54:.1f} {by - 14:.1f} H{bx + 54:.1f} Q{bx + 46:.1f} {by + 6:.1f} {bx + 30:.1f} {by + 8:.1f} H{bx - 34:.1f} Q{bx - 50:.1f} {by + 4:.1f} {bx - 54:.1f} {by - 14:.1f} Z" '
               f'fill="#7a5a3a" stroke="#3e3122" stroke-width="1.2"/>'
               f'<path d="M{bx - 50:.1f} {by - 8:.1f} H{bx + 50:.1f}" stroke="#3e3122" stroke-width="0.8"/>'
               f'<path d="M{bx - 6:.1f} {by - 14:.1f} V{by - 90:.1f}" stroke="#3e3122" stroke-width="3"/>')
    out.append(f'<path d="M0 {gy - 16:.1f} Q{w / 2:.1f} {gy - 26:.1f} {w} {gy - 12:.1f} V{h} H0 Z" fill="#cdbb94"/>')
    for i in range(18):
        out.append(f'<ellipse cx="{(i * 37.3) % w:.1f}" cy="{gy + 4 + (i * 13) % (h - gy - 8):.1f}" rx="4" ry="2.4" fill="#b3a07a"/>')
    return out


def scene_courtyard(w, h, sky, gid):
    """A walled courtyard at night, a lit doorway in the wall (Matthew 26:69, 71)."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    top = gy - h * 0.42
    out.append(f'<rect x="0" y="{top:.1f}" width="{w}" height="{gy - top:.1f}" fill="#6e5c44"/>')
    for r in range(5):
        yy = top + r * (gy - top) / 5
        off = 0 if r % 2 else 24
        for i in range(-1, int(w // 48) + 2):
            out.append(f'<rect x="{i * 48 + off + 2:.1f}" y="{yy + 2:.1f}" width="44" height="{(gy - top) / 5 - 4:.1f}" fill="none" stroke="#5a4a36" stroke-width="0.8"/>')
    out.append(f'<rect x="0" y="{top - 6:.1f}" width="{w}" height="8" fill="#5a4a36"/>')
    dx = w * 0.14
    out.append(f'<path d="M{dx - 20:.1f} {gy - 20:.1f} V{gy - 84:.1f} Q{dx:.1f} {gy - 104:.1f} {dx + 20:.1f} {gy - 84:.1f} V{gy - 20:.1f} Z" fill="#e8b860" opacity="0.85"/>')
    out.append(f'<rect x="0" y="{gy - 26:.1f}" width="{w}" height="{h - gy + 26:.1f}" fill="#4e4234"/>')
    return out


def scene_street(w, h, sky, gid):
    """A city street: flat-roofed houses, doors and windows."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    x, i = 0.0, 0
    while x < w:
        bw, bh = 90 + (i * 37) % 50, 70 + (i * 53) % 60
        out.append(f'<rect x="{x:.1f}" y="{gy - 20 - bh:.1f}" width="{bw}" height="{bh}" fill="{WALL if i % 2 else "#e3d6b8"}" stroke="{WALL_EDGE}" stroke-width="1"/>'
                   f'<rect x="{x - 2:.1f}" y="{gy - 24 - bh:.1f}" width="{bw + 4}" height="6" fill="#bfa982" stroke="{WALL_EDGE}" stroke-width="0.8"/>'
                   f'<rect x="{x + bw * 0.6:.1f}" y="{gy - 20 - bh * 0.55:.1f}" width="14" height="{bh * 0.55:.1f}" fill="#5a4a36"/>'
                   f'<rect x="{x + bw * 0.2:.1f}" y="{gy - 20 - bh * 0.8:.1f}" width="10" height="10" fill="#5a4a36"/>')
        x += bw
        i += 1
    out += _floor(w, h)
    return out


GRASS = "#9db06a"
GRASS_NEAR = "#86a055"
DRY = "#d6bd8c"
DRY_NEAR = "#c9ab74"


def scene_grassland(w, h, sky, gid):
    """Spring on a Galilean hillside above the lake: much green grass (Mark 6:39; John 6:10)."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    hz = gy - h * 0.36
    out.append(f'<path d="M0 {hz - 10:.1f} Q{w * 0.4:.1f} {hz - 30:.1f} {w * 0.75:.1f} {hz - 12:.1f} Q{w * 0.9:.1f} {hz - 6:.1f} {w} {hz - 16:.1f} V{hz} H0 Z" fill="#8e9b86"/>')
    out.append(f'<rect x="0" y="{hz:.1f}" width="{w}" height="22" fill="{WATER}"/>')
    out.append(f'<path d="M0 {hz + 18:.1f} Q{w * 0.3:.1f} {hz + 4:.1f} {w * 0.6:.1f} {hz + 14:.1f} Q{w * 0.85:.1f} {hz + 22:.1f} {w} {hz + 10:.1f} V{h} H0 Z" fill="{GRASS}"/>')
    out.append(f'<path d="M0 {gy - 10:.1f} Q{w / 2:.1f} {gy - 22:.1f} {w} {gy - 6:.1f} V{h} H0 Z" fill="{GRASS_NEAR}"/>')
    for i in range(int(w // 16)):
        xx = i * 16 + (i * 7) % 11
        yy = hz + 30 + (i * 37) % int(h - hz - 34)
        out.append(f'<path d="M{xx:.1f} {yy:.1f} l-2 -6 M{xx + 2:.1f} {yy:.1f} l0 -8 M{xx + 4:.1f} {yy:.1f} l2 -6" stroke="#6f8a44" stroke-width="1.1"/>')
    return out


def scene_decapolis(w, h, sky, gid):
    """Dry hill country east of the lake, a Greek city on the far ridge (Mark 7:31): the crowd sat
    "on the ground" (Mark 8:6). The city is the region's name drawn: the Decapolis, ten Greek cities."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    ridge = gy - h * 0.34
    out.append(f'<path d="M0 {ridge + 10:.1f} Q{w * 0.25:.1f} {ridge - 14:.1f} {w * 0.55:.1f} {ridge - 4:.1f} Q{w * 0.8:.1f} {ridge + 6:.1f} {w} {ridge - 10:.1f} V{h} H0 Z" fill="#c7ad80"/>')
    cx, cy = w * 0.68, ridge - 4
    out.append(f'<rect x="{cx - 46:.1f}" y="{cy - 14:.1f}" width="92" height="14" fill="#e3d6b8" stroke="{WALL_EDGE}" stroke-width="0.8"/>')
    for k in range(6):
        out.append(f'<rect x="{cx - 22 + k * 8:.1f}" y="{cy - 34:.1f}" width="3" height="20" fill="#f1e9d6" stroke="{WALL_EDGE}" stroke-width="0.4"/>')
    out.append(f'<path d="M{cx - 26:.1f} {cy - 34:.1f} L{cx + 1:.1f} {cy - 46:.1f} L{cx + 28:.1f} {cy - 34:.1f} Z" fill="#e3d6b8" stroke="{WALL_EDGE}" stroke-width="0.8"/>')
    for k in range(5):
        out.append(f'<rect x="{cx - 44 + k * 20:.1f}" y="{cy - 22 - (k * 5) % 9:.1f}" width="12" height="{8 + (k * 5) % 9:.1f}" fill="#dccdae" stroke="{WALL_EDGE}" stroke-width="0.4"/>')
    out.append(f'<path d="M0 {gy - 18:.1f} Q{w * 0.5:.1f} {gy - 34:.1f} {w} {gy - 14:.1f} V{h} H0 Z" fill="{DRY}"/>')
    out.append(f'<path d="M0 {gy - 4:.1f} Q{w / 2:.1f} {gy - 14:.1f} {w} {gy:.1f} V{h} H0 Z" fill="{DRY_NEAR}"/>')
    for i in range(9):
        rx_, ry_ = (i * 71.3) % w, gy - 20 + (i * 29) % int(h - gy + 14)
        out.append(f'<ellipse cx="{rx_:.1f}" cy="{ry_:.1f}" rx="{5 + i % 3 * 2}" ry="3.5" fill="#a89070"/>')
    return out


def scene_hall(w, h, sky, gid):
    """Inside a synagogue: ashlar walls, a colonnade, stone benches along the wall (John 6:59)."""
    gy = h * GROUND_AT
    out = [f'<rect width="{w}" height="{h}" fill="#e3d6b8"/>']
    for r in range(6):
        yy = r * (gy - 30) / 6
        off = 0 if r % 2 else 30
        for i in range(-1, int(w // 60) + 2):
            out.append(f'<rect x="{i * 60 + off + 2:.1f}" y="{yy + 2:.1f}" width="56" height="{(gy - 30) / 6 - 4:.1f}" fill="none" stroke="#cbbd9c" stroke-width="0.8"/>')
    out.append(f'<rect x="0" y="{gy - 44:.1f}" width="{w}" height="14" fill="#cbbd9c" stroke="{WALL_EDGE}" stroke-width="0.8"/>')
    out.append(f'<rect x="0" y="{gy - 30:.1f}" width="{w}" height="{h - gy + 30:.1f}" fill="#bfa982"/>')
    n = max(3, int(w // 140) + 1)
    for i in range(n):
        out.append(_column(30 + i * (w - 60) / (n - 1), 10, gy - 30, 16))
    return out


def scene_lake(w, h, sky, gid):
    """Open water: the boat itself is the `hull` prop, drawn in front of whoever stands in it."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    hz = gy - h * 0.38
    out.append(f'<path d="M0 {hz - 12:.1f} Q{w * 0.3:.1f} {hz - 30:.1f} {w * 0.6:.1f} {hz - 14:.1f} Q{w * 0.85:.1f} {hz - 4:.1f} {w} {hz - 18:.1f} V{hz} H0 Z" fill="#9aa48a"/>')
    out.append(f'<rect x="0" y="{hz:.1f}" width="{w}" height="{h - hz:.1f}" fill="{WATER}"/>')
    for i in range(int(w // 50)):
        xx, yy = i * 50 + 20, hz + 16 + (i * 23) % int(h - hz - 20)
        out.append(f'<path d="M{xx - 14:.1f} {yy:.1f} q7 -4 14 0 t14 0" fill="none" stroke="#ffffff55" stroke-width="1.2"/>')
    return out


def scene_vista(w, h, sky, gid, horizon=0.5):
    """Open land running to a horizon set by the panel (`horizon`, a fraction of its height), drawn
    in perspective: a hazy far ridge on the line, ground darkening toward the viewer, a track and
    tufts that shrink toward the vanishing point. Figures placed with `depth` stand on this ground.
    A low horizon gives a lone figure the whole sky; a high one fills the panel with land and people."""
    out = _sky(w, h, sky, gid)
    hz = h * horizon
    far, near = ("#cdbd96", GROUND_NEAR) if sky not in ("night", "storm") else ("#5c5a5c", "#4a463e")
    out.append(f'<path d="M0 {hz + 1:.1f} Q{w * 0.2:.1f} {hz - 16:.1f} {w * 0.42:.1f} {hz - 6:.1f} Q{w * 0.7:.1f} {hz - 20:.1f} '
               f'{w} {hz - 4:.1f} V{hz + 1:.1f} Z" fill="{SKIES[sky][1]}" stroke="#00000018"/>')
    out.append(f'<defs><linearGradient id="{gid}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{far}"/>'
               f'<stop offset="1" stop-color="{near}"/></linearGradient></defs>'
               f'<rect x="0" y="{hz:.1f}" width="{w}" height="{h - hz:.1f}" fill="url(#{gid}g)"/>')
    vx = w * 0.56
    out.append(f'<path d="M{vx - 2:.1f} {hz:.1f} L{w * 0.30:.1f} {h} H{w * 0.46:.1f} L{vx + 2:.1f} {hz:.1f} Z" fill="#00000010"/>')
    for k in range(1, 9):
        t = (k / 9) ** 2
        yy = hz + (h - hz) * t
        for j in range(5):
            xx = (j * 0.23 + (k * 0.37) % 0.2) * w
            sz = 1 + 5 * t
            out.append(f'<path d="M{xx:.1f} {yy:.1f} l{-sz * 0.4:.1f} {-sz:.1f} M{xx + sz * 0.3:.1f} {yy:.1f} l0 {-sz * 1.3:.1f} '
                       f'M{xx + sz * 0.6:.1f} {yy:.1f} l{sz * 0.4:.1f} {-sz:.1f}" stroke="#7d6c4e" stroke-width="{0.5 + t:.2f}"/>')
    return out


def scene_cave(w, h, sky, gid):
    """A mountainside of bare rock with a cave mouth, for Horeb (1 Kings 19:8-9, 13): "he came to a
    cave and lodged in it", and later "stood at the entrance of the cave"."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    out.append(f'<path d="M0 {h * 0.08:.1f} L{w * 0.18:.1f} {h * 0.02:.1f} L{w * 0.42:.1f} {h * 0.2:.1f} L{w * 0.58:.1f} {gy - 30:.1f} '
               f'L{w * 0.58:.1f} {h} H0 Z" fill="#a4977e" stroke="#6e6250" stroke-width="1.4"/>')
    for k in range(6):
        y0 = h * (0.16 + k * 0.11)
        out.append(f'<path d="M{w * 0.03:.1f} {y0:.1f} l{w * (0.1 + (k % 3) * 0.06):.1f} {6 + k % 2 * 5}" stroke="#7d705c" stroke-width="1.2"/>')
    cx = w * 0.27
    out.append(f'<path d="M{cx - w * 0.15:.1f} {gy:.1f} Q{cx - w * 0.16:.1f} {gy - h * 0.46:.1f} {cx:.1f} {gy - h * 0.5:.1f} '
               f'Q{cx + w * 0.16:.1f} {gy - h * 0.46:.1f} {cx + w * 0.15:.1f} {gy:.1f} Z" fill="#2a2016"/>')
    out.append(f'<path d="M{w * 0.58:.1f} {gy - 30:.1f} Q{w * 0.8:.1f} {gy - 50:.1f} {w} {gy - 34:.1f} V{h} H{w * 0.58:.1f} Z" fill="#b9ab8c"/>')
    out.append(f'<path d="M0 {gy - 6:.1f} Q{w / 2:.1f} {gy - 16:.1f} {w} {gy - 4:.1f} V{h} H0 Z" fill="#a89a7e"/>')
    for i in range(12):
        out.append(f'<ellipse cx="{(i * 61.7) % w:.1f}" cy="{gy + 6 + (i * 17) % max(1, int(h - gy - 10)):.1f}" rx="5" ry="3" fill="#8a7d64"/>')
    return out


EDEN_LEAF = "#5f8f3e"
EDEN_LEAF_DARK = "#3f6a2a"
EDEN_GRASS = "#8fb35e"
EDEN_GRASS_NEAR = "#76a04a"


def _canopy(cx, cy, r, fill, edge):
    """A round tree crown built of overlapping lobes, so it reads as foliage at any scale."""
    lobes = ((0, 0, 1.0), (-0.62, 0.18, 0.7), (0.62, 0.16, 0.72), (-0.3, -0.42, 0.66), (0.34, -0.4, 0.64))
    return "".join(f'<circle cx="{cx + dx * r:.1f}" cy="{cy + dy * r:.1f}" r="{k * r:.1f}" fill="{fill}" stroke="{edge}" stroke-width="1"/>'
                   for dx, dy, k in lobes)


def scene_eden(w, h, sky, gid):
    """The garden in Eden: "every tree that is pleasant to the sight and good for food" (Genesis 2:9),
    and "a river flowed out of Eden to water the garden" (Genesis 2:10). Far trees on the skyline, the
    river winding toward the viewer, green ground. Put the near trees in as `fruit_tree` props, so a
    panel can place the one in the middle."""
    out = _sky(w, h, sky, gid)
    gy = h * GROUND_AT
    hz = gy - h * 0.34
    dark = sky in ("dusk", "night", "storm")
    far = "#6f8a62" if not dark else "#4a5a52"
    out.append(f'<rect x="0" y="{hz - 8:.1f}" width="{w}" height="{gy - hz + 8:.1f}" fill="{far}"/>')
    for i in range(int(w // 34) + 2):
        cx = i * 34 + (i * 13) % 17
        out.append(_canopy(cx, hz - 10 - (i * 7) % 12, 16 + (i * 5) % 8, far, _shade(far, 0.8)))
    out.append(f'<path d="M0 {hz + 10:.1f} Q{w * 0.4:.1f} {hz - 2:.1f} {w} {hz + 8:.1f} V{h} H0 Z" fill="{EDEN_GRASS}"/>')
    rx = w * 0.62
    out.append(f'<path d="M{rx - 6:.1f} {hz + 8:.1f} Q{rx - 50:.1f} {hz + 40:.1f} {rx + 10:.1f} {gy - 40:.1f} Q{rx + 70:.1f} {gy - 14:.1f} '
               f'{rx + 40:.1f} {h} H{rx + 110:.1f} Q{rx + 120:.1f} {gy - 20:.1f} {rx + 40:.1f} {gy - 44:.1f} Q{rx - 20:.1f} {hz + 40:.1f} {rx + 6:.1f} {hz + 8:.1f} Z" '
               f'fill="{WATER}" stroke="#5d7d92" stroke-width="0.8"/>')
    out.append(f'<path d="M0 {gy - 8:.1f} Q{w / 2:.1f} {gy - 20:.1f} {w} {gy - 4:.1f} V{h} H0 Z" fill="{EDEN_GRASS_NEAR}" opacity="0.85"/>')
    for i in range(int(w // 22)):
        xx = i * 22 + (i * 7) % 13
        yy = hz + 20 + (i * 37) % int(h - hz - 24)
        col = ("#e8d36a", "#f2efe4", "#d98a8a")[i % 3]
        out.append(f'<path d="M{xx:.1f} {yy:.1f} l-2 -6 M{xx + 2:.1f} {yy:.1f} l0 -8 M{xx + 4:.1f} {yy:.1f} l2 -6" stroke="#5d8a3a" stroke-width="1"/>'
                   + (f'<circle cx="{xx + 2:.1f}" cy="{yy - 9:.1f}" r="1.8" fill="{col}"/>' if i % 2 else ""))
    return out


# Scenes that take the panel's `horizon`.
HORIZON_SCENES = {"vista"}


# --- panel props ---------------------------------------------------------------------------------
#
# Things standing in a scene rather than held; (x, y) is where the prop meets the ground.

def prop_fire(x, y, s):
    """A charcoal fire: a ring of stones, glowing coals, low flames (John 18:18; 21:9)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<ellipse cx="0" cy="-20" rx="70" ry="60" fill="url(#comic-fire)"/>',
           '<ellipse cx="0" cy="-2" rx="22" ry="6" fill="#3e3122"/>']
    for k in range(7):
        a = math.pi * k / 6
        out.append(f'<ellipse cx="{-22 * math.cos(a):.1f}" cy="{-1 + 3 * math.sin(a):.1f}" rx="5" ry="4" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="0.8"/>')
    out.append('<path d="M-14 -4 Q-10 -26 -4 -14 Q0 -36 6 -16 Q12 -28 14 -4 Z" fill="#e8873a"/>'
               '<path d="M-8 -4 Q-4 -18 0 -10 Q4 -22 8 -4 Z" fill="#f6d36a"/>'
               '<ellipse cx="0" cy="-3" rx="16" ry="3" fill="#c0392b"/>')
    out.append('</g>')
    return "".join(out)


def prop_burning(x, y, s):
    """A building of wood and straw burning on a foundation of dressed stone (1 Corinthians 3:11-13)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<ellipse cx="0" cy="-70" rx="120" ry="100" fill="url(#comic-fire)"/>']
    for k in range(6):
        out.append(f'<rect x="{-72 + 24 * k}" y="-14" width="24" height="14" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1"/>')
    out.append('<path d="M-64 -14 V-84 M-30 -14 V-90 M6 -14 V-92 M40 -14 V-86 M66 -14 V-80" stroke="#6b4a2a" stroke-width="6"/>'
               '<path d="M-70 -84 L0 -128 L72 -80" fill="none" stroke="#6b4a2a" stroke-width="6"/>'
               '<path d="M-78 -82 L0 -134 L80 -78 L60 -74 L0 -112 L-58 -78 Z" fill="#d9b85c" stroke="#9c7f2e" stroke-width="1"/>'
               '<path d="M-60 -14 Q-70 -60 -44 -96 Q-40 -70 -26 -82 Q-20 -120 4 -146 Q8 -110 22 -122 Q30 -90 46 -104 Q66 -70 60 -14 Z" fill="#e8873a" opacity="0.92"/>'
               '<path d="M-40 -14 Q-46 -50 -26 -70 Q-18 -52 -6 -66 Q2 -96 14 -100 Q18 -70 30 -76 Q44 -46 40 -14 Z" fill="#f6d36a" opacity="0.95"/>'
               '<path d="M-20 -150 Q-30 -170 -10 -186 M18 -158 Q10 -178 30 -196" fill="none" stroke="#8a8278" stroke-width="5" stroke-linecap="round" opacity="0.6"/>')
    out.append('</g>')
    return "".join(out)


def prop_refined(x, y, s):
    """A building of gold, silver and precious stones standing in the fire on the same stone
    foundation, whole when the flames have passed (1 Corinthians 3:12-14)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<ellipse cx="0" cy="-70" rx="120" ry="100" fill="url(#comic-fire)"/>']
    for k in range(6):
        out.append(f'<rect x="{-72 + 24 * k}" y="-14" width="24" height="14" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1"/>')
    for row in range(4):
        for k in range(5):
            fill = ("#d9ad3c", "#c9ccd1")[(row + k) % 2]
            out.append(f'<rect x="{-64 + 26 * k + (row % 2) * 4}" y="{-32 - 18 * row}" width="24" height="18" fill="{fill}" stroke="#7a6326" stroke-width="0.9"/>')
    out.append('<path d="M-70 -86 L0 -128 L72 -86 Z" fill="#e3bc4c" stroke="#7a6326" stroke-width="1.2"/>'
               '<circle cx="-36" cy="-56" r="5" fill="#2a7f9e" stroke="#174a5e"/><circle cx="20" cy="-74" r="5" fill="#9b2c5c" stroke="#5a1834"/>'
               '<circle cx="0" cy="-106" r="6" fill="#2f8a5a" stroke="#1a4f33"/><circle cx="44" cy="-40" r="4.5" fill="#2a7f9e" stroke="#174a5e"/>'
               '<path d="M-84 -14 Q-80 -40 -66 -30 Q-60 -52 -50 -14 Z M50 -14 Q58 -46 68 -30 Q78 -44 84 -14 Z" fill="#e8873a" opacity="0.9"/>'
               '<path d="M-10 -138 l4 -10 l4 10 l-4 -4 z M30 -120 l3 -8 l3 8 l-3 -3 z M-46 -100 l3 -8 l3 8 l-3 -3 z" fill="#fff6d0"/>')
    out.append('</g>')
    return "".join(out)


def prop_figleaves(x, y, s):
    """Fig leaves sewn together into loincloths and cast off (Genesis 3:7), lying on the ground."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for k, (dx, rot) in enumerate(((-16, -20), (-4, 10), (9, -8), (20, 24))):
        out.append(f'<g transform="translate({dx} -4) rotate({rot})"><path d="M0 0 Q-9 -4 -10 -10 Q-4 -9 -3 -14 Q0 -9 3 -14 '
                   f'Q4 -9 10 -10 Q9 -4 0 0 Z" fill="#5f8a3a" stroke="#34501f" stroke-width="0.8"/>'
                   f'<path d="M0 0 V-10" stroke="#34501f" stroke-width="0.6"/></g>')
    out.append('<path d="M-22 -6 Q-10 -2 2 -6 Q14 -10 26 -4" fill="none" stroke="#c9b48a" stroke-width="1" stroke-dasharray="2 2"/>')
    out.append('</g>')
    return "".join(out)


def prop_hand(x, y, s):
    """"A hand was stretched out to me, and behold, a scroll of a book was in it" (Ezekiel 2:9): an arm
    of light reaching down from above the panel, the scroll in the hand. (x, y) is the hand; give the
    prop a `y` well above the ground."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="-30" cy="-120" rx="40" ry="140" fill="url(#comic-glow)"/>'
            '<path d="M-60 -420 L-14 -6 L10 -10 L-34 -420 Z" fill="#f4ead2" stroke="#b9ab8c" stroke-width="1.2"/>'
            '<path d="M-14 -6 Q-12 6 0 8 Q12 6 12 -4 L10 -10 Z" fill="#c39a72" stroke="#7d5a3a" stroke-width="0.9"/>'
            f'<rect x="-2" y="2" width="30" height="20" fill="{CARD}" stroke="{WALL_EDGE}" stroke-width="1"/>'
            '<rect x="-6" y="-1" width="6" height="26" rx="3" fill="#8d7650"/><rect x="26" y="-1" width="6" height="26" rx="3" fill="#8d7650"/>'
            '<path d="M4 8 H22 M4 12 H22 M4 16 H18" stroke="#8d7650" stroke-width="0.8"/></g>')


def prop_wall(x, y, s):
    """A city wall with battlements, for a watchman (Ezekiel 33:2-6). Its walkway is 70 units up, so a
    figure standing on it takes dy = -0.303 * s."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<rect x="-90" y="-70" width="180" height="70" fill="{WALL}" stroke="{WALL_EDGE}" stroke-width="1.4"/>']
    for k in range(7):
        out.append(f'<rect x="{-90 + k * 28}" y="-86" width="16" height="16" fill="{WALL}" stroke="{WALL_EDGE}" stroke-width="1.2"/>')
    for row in range(3):
        for k in range(6):
            out.append(f'<path d="M{-90 + k * 30 + (row % 2) * 15} {-70 + row * 23} v23" stroke="{WALL_EDGE}" stroke-width="0.6"/>')
        out.append(f'<path d="M-90 {-47 + row * 23} H90" stroke="{WALL_EDGE}" stroke-width="0.6"/>')
    out.append('</g>')
    return "".join(out)


def prop_bema(x, y, s):
    """A βῆμα: a raised stone tribunal with steps up its front, the seat a judge spoke from (2 Corinthians
    5:10; Acts 18:12). Its top is 36 units up, so a figure standing on it takes dy = -0.156 * s."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<rect x="-64" y="-36" width="128" height="36" fill="{WALL}" stroke="{WALL_EDGE}" stroke-width="1.4"/>',
           f'<rect x="-70" y="-42" width="140" height="7" fill="#e6d8b6" stroke="{WALL_EDGE}" stroke-width="1.2"/>']
    for k in range(3):
        out.append(f'<rect x="{-26 + 4 * k}" y="{-12 * (k + 1)}" width="{52 - 8 * k}" height="12" fill="#cdbb94" stroke="{WALL_EDGE}" stroke-width="0.9" transform="translate(0 0)"/>')
    out.append(f'<path d="M-56 -30 V-6 M56 -30 V-6" stroke="{WALL_EDGE}" stroke-width="1"/>')
    out.append('</g>')
    return "".join(out)


def prop_throne(x, y, s):
    """A throne in heaven with the one seated on it drawn as light (Revelation 4:2-3; 20:11): Revelation
    gives His presence, from which earth and sky fled, and no form to draw."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="-96" rx="120" ry="110" fill="url(#comic-white)"/>'
            '<rect x="-60" y="-18" width="120" height="18" fill="#f2efe8" stroke="#a9a090" stroke-width="1.2"/>'
            '<rect x="-48" y="-36" width="96" height="18" fill="#f7f5f0" stroke="#a9a090" stroke-width="1.2"/>'
            '<path d="M-40 -36 V-150 Q0 -176 40 -150 V-36 Z" fill="#fbfaf6" stroke="#a9a090" stroke-width="1.4"/>'
            '<path d="M-52 -36 V-82 H-40 M52 -36 V-82 H40" fill="none" stroke="#a9a090" stroke-width="5" stroke-linecap="round"/>'
            '<ellipse cx="0" cy="-84" rx="30" ry="46" fill="#ffffff" opacity="0.95"/>'
            '<ellipse cx="0" cy="-84" rx="18" ry="30" fill="#fffbe6"/></g>')


def prop_high_throne(x, y, s):
    """The throne of Isaiah 6:1, "high and lifted up; and the train of his robe filled the temple". Isaiah
    gives the throne and the robe's train and describes no form, so the Lord is drawn as light, the train
    flowing from the light down the steps and across the floor. John says whose glory it was (John 12:41)."""
    steps = "".join(f'<rect x="{-96 + 13 * k}" y="{-18 * (k + 1)}" width="{192 - 26 * k}" height="18" fill="{"#f2efe8" if k % 2 else "#e9e3d5"}" '
                    'stroke="#a9a090" stroke-width="1"/>' for k in range(4))
    folds = "".join(f'<path d="M{a * 0.16:.1f} -118 C{a * 0.22:.1f} -70 {a * 0.5:.1f} -34 {a} {8 - abs(a) * 0.02:.1f}" fill="none" stroke="#d3bf92" stroke-width="1.4" opacity="0.8"/>'
                    for a in (-190, -140, -92, -50, -16, 16, 50, 92, 140, 190))
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="-150" rx="190" ry="165" fill="url(#comic-white)"/>' + steps +
            '<path d="M-42 -72 V-206 Q0 -236 42 -206 V-72 Z" fill="#fbfaf6" stroke="#a9a090" stroke-width="1.4"/>'
            '<path d="M-54 -72 V-122 H-42 M54 -72 V-122 H42" fill="none" stroke="#a9a090" stroke-width="5" stroke-linecap="round"/>'
            '<path d="M-26 -122 C-34 -72 -110 -34 -224 2 Q-240 14 -206 16 Q-150 10 -100 18 Q-40 8 0 18 Q48 8 104 18 Q154 10 208 16 Q240 14 224 2 '
            'C110 -34 34 -72 26 -122 Z" fill="#fdf8ea" stroke="#c9b07a" stroke-width="1.3"/>' + folds +
            '<ellipse cx="0" cy="-138" rx="36" ry="56" fill="#ffffff" opacity="0.96"/>'
            '<ellipse cx="0" cy="-138" rx="22" ry="38" fill="#fffbe6"/></g>')


SERAPH = "#f7dca0"
SERAPH_PALE = "#fdf0cf"
SERAPH_EDGE = "#a9682a"


def _wing(x, y, angle, length, width, fill=SERAPH, bend=1):
    """One long feathered wing from its root at (x, y), pointing along `angle` degrees (0 is right)."""
    ln, wd = length, width * bend
    barbs = "".join(f'<path d="M{ln * f:.1f} {-wd * 0.32:.1f} Q{ln * (f + 0.12):.1f} {wd * 0.1:.1f} {ln * (f + 0.13):.1f} {wd * (0.62 - f * 0.3):.1f}" '
                    f'fill="none" stroke="{SERAPH_EDGE}" stroke-width="0.8" opacity="0.7"/>' for f in (0.2, 0.36, 0.52, 0.68))
    return (f'<g transform="translate({x} {y}) rotate({angle})">'
            f'<path d="M0 0 Q{ln * 0.3:.1f} {-wd * 0.75:.1f} {ln} {-wd * 0.1:.1f} Q{ln * 0.93:.1f} {wd * 0.28:.1f} {ln * 0.82:.1f} {wd * 0.3:.1f} '
            f'Q{ln * 0.74:.1f} {wd * 0.55:.1f} {ln * 0.62:.1f} {wd * 0.5:.1f} Q{ln * 0.52:.1f} {wd * 0.74:.1f} {ln * 0.4:.1f} {wd * 0.62:.1f} '
            f'Q{ln * 0.22:.1f} {wd * 0.72:.1f} 0 0 Z" fill="{fill}" stroke="{SERAPH_EDGE}" stroke-width="1"/>{barbs}</g>')


def prop_seraph(x, y, s, coal=False):
    """A seraph (שָׂרָף, Isaiah 6:2): six wings, "with two he covered his face, and with two he covered his
    feet, and with two he flew". The wings hide the rest, so nothing else is drawn. Facing right, about
    150 units tall. coal=True puts out the hand of 6:6-7 with the burning coal in it."""
    hand = ""
    if coal:
        hand = (_arm((6, -92), (30, -84), (54, -88), SERAPH_PALE, SERAPH_EDGE, "#e9b98a")
                + '<circle cx="60" cy="-91" r="15" fill="url(#comic-fire)"/>'
                '<path d="M54 -91 L57 -97 L64 -97 L67 -91 L63 -86 L56 -86 Z" fill="#d8401f" stroke="#5e1d10" stroke-width="1"/>'
                '<path d="M57 -92 L60 -95 L64 -92 L61 -88 Z" fill="#f8b13c"/>')
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="-80" rx="80" ry="92" fill="url(#comic-fire)" opacity="0.55"/>'
            + _wing(-5, -98, -142, 92, 30, SERAPH, -1) + _wing(5, -98, -38, 92, 30)
            + f'<path d="M-12 -104 Q-18 -60 -13 -12 H13 Q18 -60 12 -104 Q0 -112 -12 -104 Z" fill="{SERAPH_PALE}" stroke="{SERAPH_EDGE}" stroke-width="1"/>'
            f'<circle cx="0" cy="-117" r="12" fill="{SERAPH_PALE}" stroke="{SERAPH_EDGE}" stroke-width="1"/>'
            + _wing(-7, -78, 80, 80, 21, SERAPH, -1) + _wing(7, -78, 100, 80, 21) + hand
            + _wing(-12, -92, -66, 46, 19, SERAPH, -1) + _wing(12, -92, -114, 46, 19) + '</g>')


def prop_seraph_coal(x, y, s):
    """The seraph who flew to Isaiah "having in his hand a burning coal" (Isaiah 6:6)."""
    return prop_seraph(x, y, s, coal=True)


def prop_altar(x, y, s):
    """The altar the coal came from (Isaiah 6:6), its coals burning and the tongs laid across it. Isaiah
    does not say which altar, so it is a plain horned block (Exodus 27:2; 30:2)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="-70" rx="52" ry="38" fill="url(#comic-fire)"/>'
            f'<rect x="-30" y="-52" width="60" height="52" fill="#c9a04e" stroke="#6b4a1e" stroke-width="1.4"/>'
            f'<path d="M-36 -52 V-64 L-28 -58 H28 L36 -64 V-52 Z" fill="#ddb865" stroke="#6b4a1e" stroke-width="1.4"/>'
            '<path d="M-24 -40 H24 V-10 H-24 Z" fill="none" stroke="#8a6428" stroke-width="1.2"/>'
            + "".join(f'<ellipse cx="{cx}" cy="{cy}" rx="6.5" ry="4.5" fill="{c}" stroke="#5e1d10" stroke-width="0.8"/>'
                      for cx, cy, c in ((-18, -60, "#c9351c"), (-7, -62, "#e8662a"), (5, -61, "#c9351c"), (16, -60, "#e8662a"), (-1, -67, "#f0903a"), (10, -66, "#d8401f")))
            + '<path d="M-14 -70 q-5 -12 2 -20 q3 9 7 5 q2 -12 9 -18 q0 13 7 17 q4 8 -2 16 z" fill="#f2a53c" opacity="0.85"/>'
            '<path d="M22 -56 L52 -48 M22 -59 L52 -54" stroke="#4a4038" stroke-width="2.2" stroke-linecap="round"/></g>')


def prop_seat(x, y, s):
    """A seat at the throne's height, in the throne's white stone and with no light of its own, for one
    seated "at the right hand of the throne" (Hebrews 8:1; Revelation 3:21). Its top is 36 units up, as
    the throne's seat and the bema's are, so a figure seated on it takes dy = -0.156 * s."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<rect x="-46" y="-18" width="92" height="18" fill="#f2efe8" stroke="#a9a090" stroke-width="1.2"/>'
            '<rect x="-38" y="-36" width="76" height="18" fill="#f7f5f0" stroke="#a9a090" stroke-width="1.2"/></g>')


def prop_books(x, y, s):
    """An opened book on the ground (Revelation 20:12: "books were opened")."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M0 -4 L-22 -10 L-22 -26 L0 -20 Z" fill="#f4ecd6" stroke="#6b4a2a" stroke-width="1"/>'
            '<path d="M0 -4 L22 -10 L22 -26 L0 -20 Z" fill="#efe5cc" stroke="#6b4a2a" stroke-width="1"/>'
            '<path d="M-18 -14 L-4 -10 M-18 -19 L-4 -15 M4 -10 L18 -14 M4 -15 L18 -19" stroke="#8d7650" stroke-width="0.8"/>'
            '<path d="M-24 -8 L0 -2 L24 -8 L24 -4 L0 2 L-24 -4 Z" fill="#7a1f2b"/></g>')


def prop_crown(x, y, s):
    """A victor's wreath in gold, the στέφανος (1 Corinthians 9:25; Revelation 4:4, 10): a ring of
    leaves stood on its edge, so it reads as a wreath at any size."""
    out = [f'<g transform="translate({x:.1f} {y - 11 * s:.1f}) scale({s:.3f})">',
           f'<circle r="9" fill="none" stroke="{GOLD_EDGE}" stroke-width="2.2"/>']
    for k in range(14):
        a = 2 * math.pi * k / 14
        lx, ly = 9 * math.cos(a), 9 * math.sin(a)
        out.append(f'<ellipse cx="{lx:.1f}" cy="{ly:.1f}" rx="3.6" ry="1.7" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.6" '
                   f'transform="rotate({math.degrees(a) + 90 + (35 if k % 2 else -35):.0f} {lx:.1f} {ly:.1f})"/>')
    out.append('</g>')
    return "".join(out)


def prop_rooster(x, y, s):
    """A rooster standing, head up (Matthew 26:74)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-2 -2 L-4 -12 M4 -2 L4 -12" stroke="#c9a040" stroke-width="2"/>'
            '<path d="M-14 -24 Q-22 -34 -16 -46 Q-10 -36 -10 -30 Q-2 -14 12 -18 Q18 -22 16 -34 L20 -40 Q24 -42 24 -36 L26 -34 L22 -32 Q24 -22 18 -14 Q4 -6 -8 -12 Q-14 -16 -14 -24 Z" fill="#6b2c2c" stroke="#2a2016" stroke-width="1"/>'
            '<path d="M19 -41 q1 -6 4 -4 q2 -4 3 1" fill="#c0392b"/>'
            '<path d="M-16 -46 Q-26 -40 -22 -28 M-14 -42 Q-20 -30 -14 -24" fill="none" stroke="#2f4f3f" stroke-width="3"/>'
            '</g>')


def prop_kophinos(x, y, s):
    """A κόφινος: the small wicker basket a traveller carried his food in, full of broken pieces."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-7 -14 Q0 -26 7 -14" fill="none" stroke="#6b4a2a" stroke-width="1.6"/>'
            '<circle cx="-3" cy="-14" r="3" fill="#d9b679"/><circle cx="3" cy="-15" r="3.4" fill="#c9a060"/>'
            '<path d="M-8 -13 H8 L6 0 H-6 Z" fill="#b5895a" stroke="#6b4a2a" stroke-width="1"/>'
            '<path d="M-7 -8 H7 M-6.5 -4 H6.5" stroke="#8d6a3e" stroke-width="0.8"/>'
            '</g>')


def prop_spyris(x, y, s):
    """A σπυρίς: the large plaited hamper, big enough to lower a man down a wall in (Acts 9:25)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<circle cx="-7" cy="-26" r="5" fill="#d9b679"/><circle cx="1" cy="-28" r="5.5" fill="#c9a060"/>'
            '<circle cx="8" cy="-25" r="4.5" fill="#d9b679"/>'
            '<path d="M-14 -24 Q0 -28 14 -24 L12 0 Q0 3 -12 0 Z" fill="#a8824e" stroke="#5e4224" stroke-width="1.1"/>'
            '<path d="M-13 -17 Q0 -20 13 -17 M-12.5 -10 Q0 -13 12.5 -10 M-12 -4 Q0 -6 12 -4" fill="none" stroke="#7d5c32" stroke-width="0.9"/>'
            '<path d="M-6 -25 V1 M6 -25 V1" stroke="#7d5c32" stroke-width="0.7"/>'
            '</g>')


def prop_hull(x, y, s, span=200):
    """A fishing boat's hull from x across span, drawn in front: whoever stands at its line is in the
    boat, seen from the waist up."""
    x0, x1, t = x, x + span, 36 * s
    return (f'<path d="M{x0 - 10:.1f} {y - t:.1f} H{x1 + 18:.1f} Q{x1 + 4:.1f} {y - 4 * s:.1f} {x1 - 24:.1f} {y:.1f} H{x0 + 20:.1f} '
            f'Q{x0 - 4:.1f} {y - 6 * s:.1f} {x0 - 10:.1f} {y - t:.1f} Z" fill="#7a5a3a" stroke="#3e3122" stroke-width="1.4"/>'
            f'<path d="M{x0 - 6:.1f} {y - t * 0.66:.1f} H{x1 + 12:.1f} M{x0:.1f} {y - t * 0.33:.1f} H{x1 + 4:.1f}" stroke="#5a4028" stroke-width="1"/>'
            f'<rect x="{x0 - 10:.1f}" y="{y - t - 4 * s:.1f}" width="{span + 28:.1f}" height="{5 * s:.1f}" fill="#5a4028"/>')


def prop_loaf(x, y, s):
    """A round flat loaf, for a hand or a boat (Mark 8:14)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="-5" rx="9" ry="5" fill="#d9a85e" stroke="#8d6a3e" stroke-width="1"/>'
            '<path d="M-4 -7 L-1 -3 M2 -8 L5 -4" stroke="#8d6a3e" stroke-width="0.8"/></g>')


def prop_gift(x, y, s):
    """A wrapped present (Revelation 11:10)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<rect x="-8" y="-14" width="16" height="14" fill="#8b1e1e" stroke="#4a1010" stroke-width="0.9"/>'
            f'<path d="M0 -14 V0 M-8 -7 H8" stroke="{GOLD}" stroke-width="2"/>'
            f'<path d="M0 -14 q-7 -8 -7 -2 q0 3 7 2 q7 1 7 -2 q0 -6 -7 2" fill="none" stroke="{GOLD}" stroke-width="1.6"/></g>')


def prop_crosses(x, y, s):
    """Three crosses on a rise outside the city (Luke 23:33). The figures on them are not drawn."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-90 0 Q-40 -34 0 -38 Q40 -34 90 0 Z" fill="#a8946a"/>']
    for dx, hgt in ((-40, 70), (0, 92), (40, 70)):
        top = -30 - hgt
        out.append(f'<rect x="{dx - 2.5}" y="{top}" width="5" height="{hgt}" fill="#4a3826"/>'
                   f'<rect x="{dx - 16}" y="{top + 14}" width="32" height="5" fill="#4a3826"/>')
    out.append('</g>')
    return "".join(out)


def prop_tomb(x, y, s):
    """A tomb cut in the rock, open, its round stone rolled back (Mark 16:4)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-70 0 V-60 Q-60 -96 0 -98 Q60 -96 70 -60 V0 Z" fill="#b8a888" stroke="#7d6c4e" stroke-width="1.2"/>'
            '<path d="M-20 0 V-40 Q0 -58 20 -40 V0 Z" fill="#2a2016"/>'
            '<circle cx="46" cy="-24" r="24" fill="#a39274" stroke="#6e5f44" stroke-width="1.4"/>'
            '<circle cx="46" cy="-24" r="16" fill="none" stroke="#8a7a5e" stroke-width="1"/></g>')


def prop_tomb_sealed(x, y, s):
    """A tomb cut in the rock, the stone rolled against its entrance (Mark 15:46)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-70 0 V-60 Q-60 -96 0 -98 Q60 -96 70 -60 V0 Z" fill="#b8a888" stroke="#7d6c4e" stroke-width="1.2"/>'
            '<path d="M-20 0 V-40 Q0 -58 20 -40 V0 Z" fill="#2a2016"/>'
            '<circle cx="2" cy="-26" r="26" fill="#a39274" stroke="#6e5f44" stroke-width="1.4"/>'
            '<circle cx="2" cy="-26" r="18" fill="none" stroke="#8a7a5e" stroke-width="1"/></g>')


def prop_jar(x, y, s):
    """A small jar of spices or ointment (Mark 16:1; Luke 23:56)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-5 -16 H5 V-13 Q9 -10 9 -5 Q9 0 0 0 Q-9 0 -9 -5 Q-9 -10 -5 -13 Z" fill="#e8dcc0" stroke="#8d7650" stroke-width="0.9"/>'
            '<rect x="-4" y="-19" width="8" height="3" fill="#8d7650"/></g>')


def prop_lampstand(x, y, s):
    """A household lampstand, λυχνία (Matthew 5:15): a turned wooden stand with a small clay oil lamp
    burning on top, about 75 units tall so the flame sits near a standing figure's shoulder. Its light
    is drawn as a soft halo because the lamp "gives light to all in the house"."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<circle cx="2" cy="-84" r="34" fill="{GLOW}" opacity="0.45"/>'
            '<path d="M-12 0 H12 L6 -5 H-6 Z" fill="#8a6440" stroke="#5a3d22" stroke-width="0.9"/>'
            '<path d="M-2 -5 V-70 H2 V-5 Z" fill="#9a7048" stroke="#5a3d22" stroke-width="0.8"/>'
            '<ellipse cx="0" cy="-40" rx="4" ry="2" fill="#8a6440" stroke="#5a3d22" stroke-width="0.7"/>'
            '<path d="M-9 -70 H9 L7 -73 H-7 Z" fill="#8a6440" stroke="#5a3d22" stroke-width="0.8"/>'
            '<path d="M-8 -74 Q0 -66 10 -74 Z" fill="#b5835a" stroke="#6b4a2a" stroke-width="0.8"/>'
            f'<path d="M9 -75 q2 -8 -1 -12 q-1 6 -3 8 z" fill="{GOLD}"/></g>')


def prop_golden_lampstand(x, y, s):
    """One of the "seven golden lampstands" (Revelation 1:12), λυχνία as in Matthew 5:15. John gives
    seven stands and no shape for any of them. Each is drawn as a single gold stand with one flame so
    that seven read as seven at comic scale; the seven-branched lampstand was the common Jewish symbol
    (Cultural Backgrounds Study Bible on Revelation 1:12), so a comic using this prop says in its
    `note` that the shape is not given. About 80 units tall."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<circle cx="1" cy="-88" r="22" fill="{GLOW}" opacity="0.5"/>'
            f'<path d="M-13 0 H13 L6 -7 H-6 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1"/>'
            f'<path d="M-2 -7 V-74 H2 V-7 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.8"/>'
            f'<ellipse cx="0" cy="-30" rx="5" ry="2.4" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.7"/>'
            f'<ellipse cx="0" cy="-54" rx="4" ry="2" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.7"/>'
            f'<path d="M-9 -74 Q0 -82 9 -74 Q0 -70 -9 -74 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.9"/>'
            f'<path d="M1 -78 q3 -9 -1 -14 q-1 7 -3 9 z" fill="#e8742a"/></g>')


def prop_cloud(x, y, s):
    """A cloud to be taken up in (Acts 1:9; Revelation 11:12); its flat base sits on y."""
    return "".join(larkin_cloud(x, y, 120 * s, fill="#fbf7ee", stroke="#c9c2b0"))


def prop_ruin(x, y, s):
    """A building breaking: a cracked wall leaning, blocks falling, the ground split (Revelation 11:13)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<g transform="rotate(9 0 0)"><rect x="-34" y="-96" width="60" height="96" fill="{WALL}" stroke="{WALL_EDGE}" stroke-width="1.2"/>'
            '<path d="M-4 -96 L4 -70 L-6 -48 L6 -22 L-2 0" fill="none" stroke="#3e3122" stroke-width="2"/>'
            '<rect x="-20" y="-80" width="10" height="12" fill="#5a4a36"/></g>'
            '<rect x="30" y="-120" width="14" height="10" fill="#cbbd9c" stroke="#8d7650" transform="rotate(24 37 -115)"/>'
            '<rect x="46" y="-84" width="12" height="9" fill="#cbbd9c" stroke="#8d7650" transform="rotate(-18 52 -80)"/>'
            '<rect x="38" y="-46" width="10" height="8" fill="#cbbd9c" stroke="#8d7650" transform="rotate(40 43 -42)"/>'
            '<path d="M-70 4 L-40 0 L-30 8 L-6 2 L10 10 L40 2 L70 8" fill="none" stroke="#3e3122" stroke-width="2.2"/></g>')


def prop_breath(x, y, s):
    """The breath of life from God entering a body: gold currents turning in on it (Revelation 11:11)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})" fill="none" stroke="{GOLD}" stroke-width="2.4" stroke-linecap="round" opacity="0.9">']
    for k, (dx, dy) in enumerate(((-34, -110), (30, -96), (-30, -50), (34, -40))):
        sx = 1 if dx < 0 else -1
        out.append(f'<path d="M{dx} {dy} q{14 * sx} -10 {22 * sx} 4 q{6 * sx} 12 {-6 * sx} 14"/>')
    out.append('</g>')
    return "".join(out)


def flame_jet(x0, y0, x1, y1, s):
    """Fire from a mouth to a foe (Revelation 11:5): a tongue of flame that swells, then tapers."""
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length, dx / length
    def tongue(width):
        left, right = [], []
        for k in range(13):
            t = k / 12
            wv = width * s * math.sin(math.pi * min(t * 1.15, 1)) ** 0.8 * (1.25 if k % 2 else 0.85)
            cx_, cy_ = x0 + dx * t, y0 + dy * t
            left.append(f"{cx_ + nx * wv:.1f},{cy_ + ny * wv:.1f}")
            right.append(f"{cx_ - nx * wv:.1f},{cy_ - ny * wv:.1f}")
        return " ".join(left + right[::-1])
    return (f'<polygon points="{tongue(11)}" fill="#e8873a" stroke="#a5421f" stroke-width="1" stroke-linejoin="round"/>'
            f'<polygon points="{tongue(5)}" fill="#f6d36a"/>')


def prop_sheep(x, y, s):
    """A sheep facing right, in its fleece (John 10:3-4, 27); a flock is a counted row of them."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-12 -2 V-12 M-6 0 V-12 M8 -2 V-12 M14 0 V-12" stroke="#3b2f22" stroke-width="2.4" stroke-linecap="round"/>'
            '<path d="M-20 -14 q-4 -10 4 -14 q2 -8 10 -6 q6 -6 12 -1 q8 -3 11 4 q7 2 4 10 q2 7 -6 9 h-30 q-8 -1 -5 -2 z" '
            'fill="#f1ead8" stroke="#a89a7a" stroke-width="1"/>'
            '<ellipse cx="22" cy="-24" rx="6" ry="4.5" fill="#3b2f22" transform="rotate(25 22 -24)"/>'
            '<ellipse cx="18" cy="-27" rx="3" ry="1.6" fill="#3b2f22" transform="rotate(-30 18 -27)"/></g>')


def prop_pig(x, y, s):
    """A pig facing right, its snout down among the carob pods (Luke 15:16); unclean under the Law
    (Leviticus 11:7). Dark and bristled, like the lean herded pigs of the ancient world."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="0" rx="30" ry="3" fill="#00000022"/>'
            '<path d="M-17 -12 V-1 M-10 -12 V-1 M10 -12 V-1 M16 -12 V-1" stroke="#4a3a34" stroke-width="4.4" stroke-linecap="round"/>'
            '<path d="M-24 -24 q-8 -4 -5 -10 q3 -4 5 0" fill="none" stroke="#4a3a34" stroke-width="1.6"/>'
            '<path d="M-25 -20 Q-25 -35 -6 -35 Q14 -37 22 -28 L33 -14 Q37 -9 34 -6 L29 -6 Q22 -9 18 -12 Q0 -6 -18 -10 Q-25 -13 -25 -20 Z" '
            'fill="#8a6a5c" stroke="#4a3a34" stroke-width="1.1"/>'
            '<path d="M-18 -34 l2 -4 l3 3 l3 -4 l3 4 l3 -5 l3 4 l4 -4 l2 4 l4 -3 l2 4" fill="none" stroke="#4a3a34" stroke-width="1.2"/>'
            '<path d="M15 -31 L24 -32 L21 -21 Z" fill="#6f5247" stroke="#4a3a34" stroke-width="0.9"/>'
            '<ellipse cx="32.5" cy="-8" rx="3.6" ry="3" fill="#b08c7c" stroke="#4a3a34" stroke-width="0.8"/>'
            '<path d="M34 -1 q5 -5 11 -2 M42 2 q5 -4 10 0 M28 2 q5 3 10 1" fill="none" stroke="#5a3018" stroke-width="2.6" stroke-linecap="round"/></g>')


def prop_house(x, y, s):
    """A farmer's flat-roofed house with its door standing open and lit, for the father's house (Luke
    15:25); the outside stair and parapet are the common house of the land (Mark 2:4; Deuteronomy 22:8)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<rect x="-62" y="-92" width="124" height="92" fill="#e3d6b8" stroke="{WALL_EDGE}" stroke-width="1.2"/>'
            f'<rect x="-66" y="-102" width="132" height="12" fill="#cdb98e" stroke="{WALL_EDGE}" stroke-width="1.2"/>'
            f'<path d="M-18 0 V-46 Q0 -62 18 -46 V0 Z" fill="#f3c766" stroke="#5a4a36" stroke-width="2.4"/>'
            f'<rect x="-48" y="-70" width="15" height="16" fill="#f3c766" stroke="#5a4a36" stroke-width="1.6"/>'
            f'<rect x="33" y="-70" width="15" height="16" fill="#f3c766" stroke="#5a4a36" stroke-width="1.6"/>'
            f'<path d="M62 0 H112 V-14 H100 V-28 H88 V-42 H76 V-56 H62 Z" fill="#d2c099" stroke="{WALL_EDGE}" stroke-width="1.2"/>'
            f'<path d="M-56 -30 h14 M-52 -14 h12 M34 -34 h16 M40 -16 h12 M-30 -80 h14 M14 -82 h12" stroke="{WALL_EDGE}" stroke-width="0.8" opacity="0.5"/></g>')


def prop_sprout(x, y, s):
    """A young plant in a mound of tilled earth, for "I planted, Apollos watered, but God gave the
    growth" (1 Corinthians 3:6). No species: Paul names none."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-26 0 Q-14 -10 0 -11 Q14 -10 26 0 Z" fill="#7a5a3a" stroke="#4e3822" stroke-width="1"/>'
            '<path d="M-14 -4 q3 -2 6 0 M4 -5 q3 -2 6 0" fill="none" stroke="#4e3822" stroke-width="0.8"/>'
            '<path d="M0 -10 C1 -20 -1 -28 0 -36" fill="none" stroke="#4f7a2e" stroke-width="2.4" stroke-linecap="round"/>'
            '<path d="M0 -26 C-6 -32 -15 -32 -18 -27 C-12 -22 -5 -23 0 -26 Z" fill="#6f9a3e" stroke="#3f6a2a" stroke-width="0.8"/>'
            '<path d="M0 -33 C6 -40 15 -40 18 -35 C12 -29 5 -30 0 -33 Z" fill="#6f9a3e" stroke="#3f6a2a" stroke-width="0.8"/>'
            '<path d="M0 -36 C-3 -41 -2 -45 0 -47 C2 -45 3 -41 0 -36 Z" fill="#8fb35e" stroke="#3f6a2a" stroke-width="0.7"/></g>')


def prop_hoard(x, y, s):
    """Treasure found in a field (Matthew 13:44): a storage jar in a freshly dug hole, the earth heaped
    beside it, gold glinting at the mouth. Matthew does not say what the treasure was; a jar in the
    ground is how stores were kept in a field (Jeremiah 41:8), so the comic's `note` says so."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<ellipse cx="0" cy="-6" rx="34" ry="16" fill="{GLOW}" opacity="0.55"/>'
            '<path d="M22 0 Q30 -14 42 -12 Q52 -10 56 0 Z" fill="#8a6a46" stroke="#4e3822" stroke-width="1"/>'
            '<ellipse cx="0" cy="0" rx="24" ry="6" fill="#4e3822"/>'
            '<path d="M-10 -2 Q-14 -20 -8 -28 H8 Q14 -20 10 -2 Z" fill="#b5835a" stroke="#6b4a2a" stroke-width="1"/>'
            '<path d="M-8 -28 Q-9 -31 -6 -32 H6 Q9 -31 8 -28 Z" fill="#9a6a44" stroke="#6b4a2a" stroke-width="0.9"/>'
            '<circle cx="-3" cy="-32" r="2.6" fill="#e0b84a" stroke="#8d6a1a" stroke-width="0.6"/>'
            '<circle cx="3" cy="-33" r="2.6" fill="#e0b84a" stroke="#8d6a1a" stroke-width="0.6"/>'
            '<circle cx="0" cy="-35" r="2.6" fill="#e9c75a" stroke="#8d6a1a" stroke-width="0.6"/>'
            '<path d="M-14 -40 l2 -6 l2 6 l6 2 l-6 2 l-2 6 l-2 -6 l-6 -2 Z" fill="#fff6d0" opacity="0.9"/>'
            '<path d="M12 -44 l1.4 -4 l1.4 4 l4 1.4 l-4 1.4 l-1.4 4 l-1.4 -4 l-4 -1.4 Z" fill="#fff6d0" opacity="0.9"/></g>')


def prop_water(x, y, s):
    """Water poured from a jar, falling as a short stream of drops; x, y is where the stream starts,
    and it falls down and to the right."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<path d="M0 0 Q10 8 14 26" fill="none" stroke="{WATER}" stroke-width="2.2" stroke-linecap="round" opacity="0.85"/>']
    for dx, dy in ((15, 34), (12, 42), (17, 48)):
        out.append(f'<path d="M{dx} {dy - 4} q2.5 4 0 6 q-2.5 -2 0 -6 Z" fill="{WATER}" opacity="0.85"/>')
    out.append('</g>')
    return "".join(out)


def prop_load(x, y, s):
    """A bundle tied with cord, the load put on the heavy-laden (Matthew 11:28; 23:4); its base sits on y."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-17 0 Q-21 -18 -14 -34 Q0 -42 14 -34 Q21 -18 17 0 Z" fill="#a08660" stroke="#5a4630" stroke-width="1.1"/>'
            '<path d="M-19 -14 Q0 -8 19 -14 M-2 -38 Q2 -18 -1 0" fill="none" stroke="#5a3d22" stroke-width="2"/>'
            '<path d="M-12 -30 Q-6 -22 -10 -8" fill="none" stroke="#00000025" stroke-width="1.4"/></g>')


def prop_yoke(x, y, s):
    """A wooden yoke: a beam with two bows that go round the necks of a pair (Matthew 11:29)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-30 -16 Q0 -24 30 -16 L30 -10 Q0 -18 -30 -10 Z" fill="#9c7246" stroke="#5a3d22" stroke-width="1.1"/>'
            '<path d="M-22 -11 Q-22 4 -12 4 Q-4 4 -4 -14 M4 -14 Q4 4 12 4 Q22 4 22 -11" fill="none" stroke="#6b4a2a" stroke-width="2.4"/></g>')


def prop_vine(x, y, s):
    """A grapevine on a low trellis, fruit hanging from its branches (John 15:1-5); its foot sits on y."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-60 -92 H60 M-50 -92 V0 M50 -92 V0" stroke="#8a6a44" stroke-width="3" fill="none"/>',
           '<path d="M-3 0 Q-9 -30 2 -52 Q10 -70 -2 -90" stroke="#5a3d22" stroke-width="7" fill="none" stroke-linecap="round"/>',
           '<path d="M-1 -88 Q-30 -100 -58 -90 M-1 -88 Q30 -102 58 -90 M2 -60 Q-22 -66 -40 -58 M4 -62 Q26 -70 44 -60" '
           'stroke="#5a3d22" stroke-width="3" fill="none" stroke-linecap="round"/>']
    for lx, ly, r in ((-50, -96, 0), (-30, -102, 20), (-12, -98, -15), (14, -104, 10), (34, -100, -20), (54, -94, 15),
                      (-36, -64, 10), (-18, -70, -10), (24, -72, 20), (42, -64, -5)):
        out.append(f'<path d="M{lx} {ly} q-9 -4 -9 -11 q6 2 9 -3 q3 5 9 3 q0 7 -9 11 z" fill="#5c8a3a" stroke="#3f6526" '
                   f'stroke-width="0.8" transform="rotate({r} {lx} {ly})"/>')
    for gx, gy in ((-40, -86), (-8, -84), (24, -88), (48, -84), (-28, -56), (34, -54)):
        for i, (dx, dy) in enumerate(((0, 0), (-4, 6), (4, 6), (-2, 12), (2, 12), (0, 18), (-5, 1), (5, 1))):
            out.append(f'<circle cx="{gx + dx}" cy="{gy + dy}" r="3.6" fill="{"#5b2a5e" if i % 2 else "#6e3570"}"/>')
    out.append('</g>')
    return "".join(out)


def prop_well(x, y, s):
    """A well with a low stone parapet, like Jacob's well at Sychar (John 4:6)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<path d="M-40 0 V-30 H40 V0 Z" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.2"/>',
           f'<ellipse cx="0" cy="-30" rx="40" ry="8" fill="#b5ab9b" stroke="{STONE_EDGE}" stroke-width="1.2"/>',
           '<ellipse cx="0" cy="-30" rx="28" ry="4.5" fill="#2e2a24"/>']
    for k, row in enumerate((-20, -10)):
        for bx in range(-40 + 10 * (k % 2), 40, 20):
            out.append(f'<path d="M{bx} {row} h20 M{bx} {row - 10} v10" stroke="{STONE_EDGE}" stroke-width="0.8" opacity="0.7"/>')
    out.append('</g>')
    return "".join(out)


def prop_shaft(x, y, s):
    """A shaft sunk through rock to water far below, with a rope and a jar let down: φρέαρ, the
    woman's word for Jacob's well (John 4:11-12). Base on y, about 66 units tall."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-44 -66 H44 V0 H-44 Z" fill="#b9a27c" stroke="#7a6446" stroke-width="1"/>'
            '<path d="M-44 -46 Q-20 -42 0 -46 T44 -44 M-44 -24 Q-14 -20 8 -25 T44 -22" fill="none" stroke="#8f7a58" stroke-width="1"/>'
            '<path d="M-10 -66 V-6 H10 V-66 Z" fill="#3a2f24"/>'
            '<path d="M-10 -12 H10 V-6 H-10 Z" fill="#5b88a8"/>'
            '<path d="M-16 -70 H-10 V-64 H-16 Z M10 -70 H16 V-64 H10 Z" fill="#9a8f80" stroke="#5e5547" stroke-width="0.8"/>'
            '<path d="M0 -76 V-30" stroke="#d8c8a0" stroke-width="1.2"/>'
            '<path d="M-4 -30 H4 L3 -22 H-3 Z" fill="#b5835a" stroke="#6b4a2a" stroke-width="0.7"/>'
            '<path d="M-6 -76 H6" stroke="#6b4a2a" stroke-width="2.4"/></g>')


def prop_spring(x, y, s):
    """Water rising on its own out of the rock and running over: πηγή, the narrator's word for
    Jacob's well and Jesus' word for what He gives (John 4:6, 14). Base on y, about 66 units tall."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-46 0 Q-40 -16 -24 -18 Q-14 -26 0 -20 Q14 -27 26 -18 Q42 -16 46 0 Z" fill="#9a8f80" stroke="#5e5547" stroke-width="1"/>'
            '<path d="M-3 -20 Q-6 -46 0 -62 Q6 -46 3 -20 Z" fill="#7fb3d5" stroke="#3f7298" stroke-width="1"/>'
            '<path d="M0 -58 Q-18 -60 -26 -36 Q-30 -24 -34 -14 M0 -58 Q18 -60 26 -36 Q30 -24 34 -14" fill="none" stroke="#5b9cc8" stroke-width="3" stroke-linecap="round"/>'
            '<path d="M-2 -50 Q-12 -50 -16 -36 M2 -50 Q12 -50 16 -36" fill="none" stroke="#a9d1ea" stroke-width="2" stroke-linecap="round"/>'
            '<path d="M-44 -4 Q-30 -10 -14 -6 Q0 -2 14 -6 Q30 -10 44 -4 L46 0 H-46 Z" fill="#7fb3d5" stroke="#3f7298" stroke-width="0.8"/>'
            '<circle cx="-36" cy="-20" r="1.6" fill="#a9d1ea"/><circle cx="37" cy="-22" r="1.6" fill="#a9d1ea"/></g>')


def prop_idol(x, y, s):
    """A carved god on a plinth with an altar smoking before it: what the nations worshipped, "worthless
    idols" (Psalm 96:5) with demons behind the sacrifice (Deuteronomy 32:17; 1 Corinthians 10:20). The
    statue is grey stone and faceless, like every figure in the comics."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<rect x="-26" y="-34" width="52" height="34" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
            f'<rect x="-30" y="-40" width="60" height="7" fill="#b3a897" stroke="{STONE_EDGE}" stroke-width="1"/>'
            f'<path d="M-12 -40 L-9 -88 Q0 -94 9 -88 L12 -40 Z" fill="#a39886" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
            f'<path d="M-9 -84 L-22 -104 M9 -84 L16 -64" stroke="#a39886" stroke-width="5" stroke-linecap="round"/>'
            f'<circle cx="0" cy="-100" r="9" fill="#a39886" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
            f'<path d="M-6 -108 L0 -118 L6 -108" fill="none" stroke="{STONE_EDGE}" stroke-width="1.4"/>'
            f'<rect x="38" y="-20" width="26" height="20" fill="#cdbb94" stroke="{WALL_EDGE}" stroke-width="1"/>'
            '<path d="M51 -22 Q44 -36 52 -46 Q60 -56 50 -70" fill="none" stroke="#8a8178" stroke-width="2.4" opacity="0.7"/></g>')


def prop_ark(x, y, s):
    """The ark side-on, riding the water: a box with a roof, not a ship's hull. Genesis 6:14-16 gives
    300 cubits by 30, three decks, a door in its side and a roof finished a cubit above, so the hull is
    drawn ten times as long as it is high, with no prow and no mast. Waterline on y, 220 units long."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-110 -4 H110 V-26 H-110 Z" fill="#8a6440" stroke="#4a3420" stroke-width="1.4"/>',
           '<path d="M-114 -26 L-104 -34 H104 L114 -26 Z" fill="#6e4e30" stroke="#4a3420" stroke-width="1.2"/>',
           '<path d="M-104 -30 H104" stroke="#d8c7a3" stroke-width="1.6" stroke-dasharray="6 5"/>']
    for dy in (-11, -18):
        out.append(f'<path d="M-110 {dy} H110" stroke="#4a3420" stroke-width="0.8" opacity="0.7"/>')
    for bx in range(-100, 110, 20):
        out.append(f'<path d="M{bx} -4 V-26" stroke="#4a3420" stroke-width="0.5" opacity="0.45"/>')
    out.append('<rect x="34" y="-24" width="12" height="16" fill="#3a2a1a" stroke="#4a3420" stroke-width="0.8"/>')
    out.append(f'<path d="M-130 0 Q-110 -6 -90 0 T-50 0 T-10 0 T30 0 T70 0 T110 0 T150 0" fill="none" stroke="{WATER}" stroke-width="3"/>')
    out.append('</g>')
    return "".join(out)


def prop_tower(x, y, s):
    """Babel's tower: stepped courses of baked brick (Genesis 11:3), the top left unfinished because
    they "left off building the city" (11:8). Base on y, about 150 units tall."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    tiers = ((-64, 64, 0, -38), (-50, 50, -38, -72), (-36, 36, -72, -104), (-22, 22, -104, -132))
    for k, (x0, x1, y0, y1) in enumerate(tiers):
        out.append(f'<path d="M{x0} {y0} H{x1} V{y1} H{x0} Z" fill="{_shade("#c9a97a", 1 - 0.05 * k)}" stroke="#7a5a36" stroke-width="1.2"/>')
        for ry in range(y0 - 8, y1, -8):
            out.append(f'<path d="M{x0} {ry} H{x1}" stroke="#7a5a36" stroke-width="0.5" opacity="0.6"/>')
    out.append('<path d="M-64 0 L-12 -38 M64 0 L12 -38" stroke="#7a5a36" stroke-width="1" opacity="0.5"/>')
    out.append('<path d="M-14 -132 V-150 M14 -132 V-146 M-14 -142 H14" stroke="#5a3d22" stroke-width="2"/>')
    out.append('</g>')
    return "".join(out)


def prop_tablets(x, y, s):
    """The two tablets of the testimony, stone, written on both sides (Exodus 31:18; 32:15). Scripture
    gives no shape, so they are plain slabs, and the writing is ruled lines: no numerals, no letters.
    Base on y, about 60 units tall."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for tx in (-44, 4):
        out.append(f'<rect x="{tx}" y="-60" width="40" height="60" rx="3" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.4"/>')
        for ly in range(-50, -6, 7):
            out.append(f'<path d="M{tx + 7} {ly} H{tx + 33}" stroke="{STONE_EDGE}" stroke-width="1" opacity="0.75"/>')
    out.append('</g>')
    return "".join(out)


def prop_rainbow(x, y, s):
    """The bow in the cloud, the sign of the covenant never again to flood the earth (Genesis 9:13-15).
    Its feet stand on y either side of x; about 300 units across."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})" fill="none" opacity="0.85">']
    for k, col in enumerate(("#c0392b", "#e67e22", "#f1c40f", "#27ae60", "#2e86c1", "#6c3483")):
        r = 150 - k * 7
        out.append(f'<path d="M{-r} 0 A{r} {r * 0.82:.0f} 0 0 1 {r} 0" stroke="{col}" stroke-width="7"/>')
    out.append('</g>')
    return "".join(out)


# Nebuchadnezzar's image (Daniel 2:31-33) is the figure sculpted for the Daniel's kingdoms chart
# (utils/build_statue.py), so a reader meets one image across the site. It has a stern face, unlike the
# cast: it is a thing of metal and "its appearance was frightening" (2:31). The colours below are its own
# metals at mid-tone, for the pieces of it.
STATUE = Path(__file__).resolve().parents[2] / "docs" / "data" / "chart-statue.svg"
STATUE_GOLD, STATUE_SILVER, STATUE_BRONZE = "#d8a430", "#acb5bc", "#b06d37"
STATUE_IRON, STATUE_CLAY = "#545d66", "#a57c66"


def with_statue(svg):
    """The sculpted image is 120 KB of traced bands, so it is written once in the drawing's defs, and only
    in a comic that uses it."""
    if "#daniel-2-image" not in svg:
        return svg
    figure_ = f'<defs><g id="daniel-2-image">{STATUE.read_text(encoding="utf-8").strip()}</g></defs>'
    return svg.replace(DEFS, DEFS + figure_, 1)


def stone_body():
    """The stone cut out by no human hand (Daniel 2:34, 45), in its own 40-unit box."""
    return ('<path d="M8 22 Q6 10 18 6 Q30 2 34 14 Q38 26 26 32 Q12 36 8 22 Z" fill="#b3a897" stroke="#5e5547" stroke-width="1.6"/>'
            '<path d="M16 14 l6 3 M24 22 l5 -2 M14 24 l4 3" stroke="#5e5547" stroke-width="1"/>')


def prop_statue(x, y, s):
    """Nebuchadnezzar's image standing on y, about 160 units tall at s = 1 (Daniel 2:31-33)."""
    k = s * 0.5
    return f'<use href="#daniel-2-image" transform="translate({x - 60 * k:.1f} {y - 300 * k:.1f}) scale({k:.3f})"/>'


def prop_stone(x, y, s):
    """The stone in flight, with speed lines behind it (Daniel 2:34). Centred on (x, y)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-60 -16 H-26 M-66 -4 H-24 M-58 8 H-26" stroke="#5e5547" stroke-width="2" stroke-linecap="round" opacity="0.6"/>'
            f'<g transform="translate(-20 -20)">{stone_body()}</g></g>')


def prop_chaff(x, y, s):
    """The image broken "all together" and blowing away "like the chaff of the summer threshing floors"
    (Daniel 2:35): fragments of each metal and the clay, carried off by the wind. Base on y."""
    bits = ((STATUE_GOLD, -40, -60, 20), (STATUE_SILVER, -10, -40, -15), (STATUE_BRONZE, 20, -70, 35),
            (STATUE_IRON, 50, -30, -25), (STATUE_CLAY, 75, -55, 10), (STATUE_GOLD, 95, -20, 40),
            (STATUE_SILVER, 30, -12, 60), (STATUE_IRON, -25, -10, -40), (STATUE_BRONZE, 110, -45, -10),
            (STATUE_CLAY, 5, -95, 25), (STATUE_IRON, 70, -90, 50), (STATUE_SILVER, 125, -75, -30))
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-70 -50 Q0 -70 70 -55 T160 -60 M-60 -20 Q20 -36 90 -24 T170 -30 M-50 -85 Q30 -100 110 -88" '
           'fill="none" stroke="#8a8178" stroke-width="1.6" stroke-linecap="round" opacity="0.6"/>']
    for col, bx, by, r in bits:
        out.append(f'<path d="M{bx} {by} l9 -4 l5 7 l-8 5 Z" fill="{col}" stroke="#2b2f33" stroke-width="0.6" transform="rotate({r} {bx} {by})"/>')
    out.append('</g>')
    return "".join(out)


def prop_mountain(x, y, s):
    """The stone become "a great mountain" that "filled the whole earth" (Daniel 2:35): a mountain of the
    stone's own grey, wider than the panel. Base on y."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-260 0 Q-170 -60 -90 -120 Q-30 -170 0 -176 Q40 -168 100 -112 Q180 -50 260 0 Z" fill="#b3a897" stroke="#5e5547" stroke-width="1.6"/>'
            '<path d="M-40 -150 Q-10 -130 -30 -90 M30 -140 Q60 -100 40 -60 M-120 -70 Q-90 -50 -110 -20 M120 -70 Q150 -40 130 -10" '
            'fill="none" stroke="#8a8070" stroke-width="1.4"/>'
            '<path d="M-16 -170 Q0 -178 18 -168 Q6 -160 -16 -170 Z" fill="#d8d0c0"/></g>')


def prop_bed(x, y, s):
    """A king's couch, low and wooden with a cushion, for "as you lay in bed" (Daniel 2:28-29). A figure
    lying on it takes dy = -0.07 * s. About 130 units long."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<rect x="-66" y="-22" width="132" height="12" rx="3" fill="#7a5230" stroke="#4a3018" stroke-width="1.2"/>'
            '<path d="M-60 -10 V0 M60 -10 V0" stroke="#4a3018" stroke-width="5"/>'
            '<rect x="-64" y="-30" width="128" height="9" rx="4" fill="#d8c9a6" stroke="#8d7650" stroke-width="1"/>'
            '<path d="M-66 -22 Q-72 -40 -60 -44 L-56 -24 Z" fill="#7a5230" stroke="#4a3018" stroke-width="1"/>'
            f'<ellipse cx="-50" cy="-34" rx="14" ry="6" fill="#a03a2a" stroke="#5a1f15" stroke-width="0.8"/></g>')


def prop_fruit_tree(x, y, s):
    """A fruit tree in Eden, "pleasant to the sight and good for food" (Genesis 2:9). Genesis names no
    kind of fruit, so the fruit is drawn as plain round fruit of no species. The forbidden tree is
    drawn as this same tree, because to the woman it looked like the others: "good for food" and
    "to be desired" (Genesis 3:6). About 150 units tall; its foot sits on y."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-7 0 Q-5 -40 -9 -70 L-2 -74 Q4 -40 8 0 Z" fill="#6b4a2a" stroke="#3e2a16" stroke-width="1.1"/>',
           '<path d="M-6 -60 Q-22 -78 -34 -84 M2 -66 Q18 -82 30 -88" stroke="#6b4a2a" stroke-width="4" fill="none" stroke-linecap="round"/>',
           _canopy(0, -108, 40, EDEN_LEAF, EDEN_LEAF_DARK),
           '<path d="M-28 -118 q8 -6 14 0 M6 -132 q8 -6 14 0 M14 -96 q8 -6 14 0" stroke="#ffffff30" stroke-width="2" fill="none"/>']
    for fx, fy in ((-30, -96), (-14, -120), (4, -100), (22, -118), (30, -90), (-6, -136), (-38, -122), (12, -80), (-20, -84)):
        out.append(f'<circle cx="{fx}" cy="{fy}" r="4.6" fill="#d0612e" stroke="#8a3a18" stroke-width="0.8"/>'
                   f'<circle cx="{fx - 1.4}" cy="{fy - 1.6}" r="1.3" fill="#ffffff70"/>')
    out.append('</g>')
    return "".join(out)


def prop_thicket(x, y, s):
    """Dense shrubs low enough to hide in: "the man and his wife hid themselves from the presence of the
    LORD God among the trees of the garden" (Genesis 3:8). Nobody is drawn behind it; a hidden speaker's
    bubble takes `from` aimed into it. About 70 units tall, 150 wide."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for dx, dy, r, fill in ((-52, -26, 30, EDEN_LEAF_DARK), (52, -24, 30, EDEN_LEAF_DARK), (-22, -40, 36, EDEN_LEAF),
                            (24, -42, 36, EDEN_LEAF), (0, -24, 34, "#4f7d34")):
        out.append(_canopy(dx, dy, r * 0.62, fill, "#2f4f1f"))
    for lx, ly, rot in ((-40, -48, -20), (-6, -62, 10), (30, -58, -10), (52, -36, 25), (-60, -30, -35)):
        out.append(f'<path d="M{lx} {ly} q-9 -4 -10 -10 q6 1 7 -4 q3 5 6 0 q1 5 7 4 q-1 6 -10 10 z" fill="#6e9a44" stroke="#2f4f1f" '
                   f'stroke-width="0.7" transform="rotate({rot} {lx} {ly})"/>')
    out.append('</g>')
    return "".join(out)


def prop_serpent(x, y, s):
    """The serpent, "more crafty than any beast of the field" (Genesis 3:1), its head raised toward the one
    it speaks to; lib/serpent.py says what the text gives it. Faces right; about 48 units tall."""
    # Drawn three times over and scaled down, so the scales keep their detail at a comic's size.
    path = [(34, -134), (10, -138), (-8, -122), (0, -98), (26, -76), (34, -46), (10, -22), (-30, -18), (-66, -30),
            (-94, -22), (-112, -8), (-126, -10)]
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s / 3:.4f})">'
            '<ellipse cx="-34" cy="-8" rx="104" ry="13" fill="#00000022"/>'
            + "".join(serpent_body(path, neck=14, girth=25) + serpent_head(30, -134, 6, .98)) + '</g>')


DONKEY = "#8d8478"
DONKEY_EDGE = "#4a443c"
DONKEY_PALE = "#d6cdbd"
SADDLE = "#7a3a2a"
BLADE = "#d9dde3"
BLADE_EDGE = "#6a6f78"


def _donkey_head(hx, hy, tilt):
    """Head, long ears and pale muzzle of a donkey, centred on (hx, hy), tilted by tilt degrees."""
    return (f'<g transform="rotate({tilt} {hx} {hy})">'
            f'<ellipse cx="{hx - 6}" cy="{hy - 15}" rx="3.4" ry="11" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="0.9" transform="rotate(-18 {hx - 6} {hy - 15})"/>'
            f'<ellipse cx="{hx - 1}" cy="{hy - 16}" rx="3.4" ry="11" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="0.9" transform="rotate(8 {hx - 1} {hy - 16})"/>'
            f'<ellipse cx="{hx}" cy="{hy}" rx="13" ry="7.5" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="1"/>'
            f'<ellipse cx="{hx + 9}" cy="{hy + 2}" rx="5.5" ry="5" fill="{DONKEY_PALE}" stroke="{DONKEY_EDGE}" stroke-width="0.8"/>'
            f'<circle cx="{hx - 2}" cy="{hy - 2}" r="1.3" fill="#1d1a16"/></g>')


CLOAKS = ("#6b4f8a", "#b0763a", "#3f6a73")


def prop_donkey(x, y, s, colt=False):
    """A she-donkey (אָתוֹן, Numbers 22:21-33), standing, saddled (22:21), facing right. Her back is 48
    units up, so a rider seated on her takes stance = "sit" and dy = -0.208 * s in a 300-high panel.
    colt=True draws the colt of the triumphal entry instead: no saddle, the disciples' cloaks thrown
    over its back (Mark 11:7; Luke 19:35), three colours so they read as several garments."""
    if colt:
        tack = "".join(f'<path d="M{-20 + k * 6} {-53 + k} Q{-4 + k * 6} {-58 + k} {14 + k * 4} {-52 + k} L{16 + k * 3} {-28 + k * 2} '
                       f'Q{-2 + k * 5} {-24 + k * 2} {-22 + k * 6} {-28 + k * 2} Z" fill="{c}" stroke="#2a2016" stroke-width="0.9"/>'
                       for k, c in enumerate(CLOAKS))
    else:
        tack = (f'<path d="M-16 -52 Q-2 -56 12 -52 L13 -36 Q-2 -33 -17 -36 Z" fill="{SADDLE}" stroke="#3e1d14" stroke-width="1"/>'
                '<path d="M-16 -36 l1 4 M-11 -35 l1 4 M-6 -34 l0 4 M-1 -34 l0 4 M4 -34 l0 4 M9 -35 l0 4" stroke="#3e1d14" stroke-width="1.2"/>')
    legs = "".join(f'<path d="M{lx} -30 L{lx + d} -2" stroke="{DONKEY_EDGE}" stroke-width="6" stroke-linecap="round"/>'
                   f'<path d="M{lx} -30 L{lx + d} -2" stroke="{DONKEY}" stroke-width="4" stroke-linecap="round"/>'
                   f'<ellipse cx="{lx + d}" cy="-1" rx="3.5" ry="2" fill="#2a2520"/>'
                   for lx, d in ((-24, -2), (-16, 2), (18, -1), (26, 3)))
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="0" rx="36" ry="4" fill="#00000022"/>' + legs +
            f'<path d="M-33 -40 Q-40 -30 -38 -16" fill="none" stroke="{DONKEY_EDGE}" stroke-width="2.4"/>'
            f'<path d="M-40 -18 l2 6 l3 -6 z" fill="{DONKEY_EDGE}"/>'
            f'<ellipse cx="0" cy="-38" rx="34" ry="14" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="1.1"/>'
            f'<ellipse cx="2" cy="-30" rx="24" ry="5" fill="{DONKEY_PALE}" opacity="0.5"/>'
            f'<path d="M22 -46 Q34 -64 44 -66 L50 -58 Q38 -50 32 -30 Z" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="1.1"/>'
            f'<path d="M24 -50 Q34 -66 43 -68" fill="none" stroke="#3a342d" stroke-width="2.4" stroke-linecap="round"/>'
            + _donkey_head(50, -62, 30) + tack + '</g>')


def prop_colt(x, y, s):
    """The colt Jesus rode, "on which no one has ever sat" (Mark 11:2), with the cloaks on its back."""
    return prop_donkey(x, y, s, colt=True)


HORSE = "#f4f2ec"
HORSE_SHADE = "#dad6ca"
HORSE_EDGE = "#7d786c"


def prop_white_horse(x, y, s):
    """A white horse, facing right, unsaddled: "behold, a white horse!" (Revelation 19:11, 14).
    Revelation gives its colour and nothing else. Taller than the donkey: its back is 68 units up, so a
    rider takes stance = "sit" and dy = -0.295 * s in a 300-high panel."""
    legs = "".join(f'<path d="M{lx} -46 L{lx + d} -3" stroke="{HORSE_EDGE}" stroke-width="7" stroke-linecap="round"/>'
                   f'<path d="M{lx} -46 L{lx + d} -3" stroke="{HORSE if k % 2 else HORSE_SHADE}" stroke-width="5" stroke-linecap="round"/>'
                   f'<ellipse cx="{lx + d}" cy="-1.5" rx="4" ry="2.2" fill="#5c564c"/>'
                   for k, (lx, d) in enumerate(((-30, -4), (-20, 3), (24, 4), (34, -3))))
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="0" rx="48" ry="4.5" fill="#00000022"/>' + legs +
            f'<path d="M-40 -64 Q-58 -52 -54 -22 Q-48 -36 -44 -50 Q-46 -36 -40 -26 Q-40 -46 -36 -60 Z" fill="{HORSE_SHADE}" stroke="{HORSE_EDGE}" stroke-width="1"/>'
            f'<ellipse cx="0" cy="-58" rx="44" ry="17" fill="{HORSE}" stroke="{HORSE_EDGE}" stroke-width="1.2"/>'
            f'<ellipse cx="0" cy="-48" rx="30" ry="5" fill="{HORSE_SHADE}" opacity="0.6"/>'
            f'<path d="M24 -68 Q34 -98 50 -108 L62 -98 Q46 -86 42 -50 Z" fill="{HORSE}" stroke="{HORSE_EDGE}" stroke-width="1.2"/>'
            f'<path d="M26 -72 Q34 -100 49 -111" fill="none" stroke="{HORSE_SHADE}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M26 -72 Q34 -100 49 -111" fill="none" stroke="{HORSE_EDGE}" stroke-width="1" stroke-dasharray="3 3"/>'
            '<g transform="rotate(38 62 -98)">'
            f'<path d="M52 -112 l2 -9 l4 8 z M57 -111 l3 -8 l3 8 z" fill="{HORSE}" stroke="{HORSE_EDGE}" stroke-width="0.9"/>'
            f'<ellipse cx="62" cy="-102" rx="17" ry="8" fill="{HORSE}" stroke="{HORSE_EDGE}" stroke-width="1.1"/>'
            f'<ellipse cx="75" cy="-101" rx="5" ry="5.5" fill="{HORSE_SHADE}" stroke="{HORSE_EDGE}" stroke-width="0.8"/>'
            '<circle cx="57" cy="-105" r="1.5" fill="#1d1a16"/></g>'
            '</g>')


def prop_diadems(x, y, s):
    """Many royal crowns, the διαδήματα of Revelation 19:12 ("on his head are many diadems"): a row of
    small gold circlets, set by y on the rider's head. The στέφανος wreath is `crown`."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for k, dx in enumerate((-9, 9, 0)):
        dy = -4 if k == 2 else 0
        out.append(f'<path d="M{dx - 6} {dy} L{dx - 6} {dy - 7} L{dx - 3} {dy - 4} L{dx} {dy - 9} L{dx + 3} {dy - 4} L{dx + 6} {dy - 7} '
                   f'L{dx + 6} {dy} Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.8"/>')
    out.append('</g>')
    return "".join(out)


def prop_donkey_down(x, y, s):
    """The she-donkey lying down, legs folded under her: "she lay down under Balaam" (Numbers 22:27)."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<ellipse cx="0" cy="0" rx="40" ry="4" fill="#00000022"/>'
            f'<ellipse cx="-22" cy="-3" rx="9" ry="3.5" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="0.9"/>'
            f'<ellipse cx="22" cy="-3" rx="10" ry="3.5" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="0.9"/>'
            f'<path d="M-33 -18 Q-42 -12 -40 -4" fill="none" stroke="{DONKEY_EDGE}" stroke-width="2.4"/>'
            f'<ellipse cx="0" cy="-16" rx="34" ry="13" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="1.1"/>'
            f'<path d="M22 -22 Q34 -38 44 -40 L50 -32 Q38 -24 32 -8 Z" fill="{DONKEY}" stroke="{DONKEY_EDGE}" stroke-width="1.1"/>'
            + _donkey_head(50, -36, 20) +
            f'<path d="M-16 -29 Q-2 -33 12 -29 L13 -15 Q-2 -12 -17 -15 Z" fill="{SADDLE}" stroke="#3e1d14" stroke-width="1"/>'
            '</g>')


def prop_angel_sword(x, y, s):
    """The angel of the LORD "standing in the road, with a drawn sword in his hand" (Numbers 22:23).
    Numbers gives the sword and no form, so the angel is drawn as light with the sword upright in it,
    and a comic that uses it says so in its `note`. About 150 units tall."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<defs><radialGradient id="angel-light" cx="0.5" cy="0.5" r="0.5">'
            f'<stop offset="0" stop-color="#fff8dc" stop-opacity="0.95"/><stop offset="0.55" stop-color="{GOLD}" stop-opacity="0.45"/>'
            f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>'
            '<ellipse cx="0" cy="-72" rx="40" ry="82" fill="url(#angel-light)"/>'
            '<ellipse cx="0" cy="-70" rx="11" ry="58" fill="#fffbea" opacity="0.75"/>'
            + "".join(f'<path d="M0 -72 L{math.cos(math.radians(a)) * 52:.1f} {-72 + math.sin(math.radians(a)) * 88:.1f}" '
                      f'stroke="{GOLD}" stroke-width="1" opacity="0.5"/>' for a in range(0, 360, 30)) +
            f'<path d="M-2.4 -146 L0 -152 L2.4 -146 L2.4 -66 L-2.4 -66 Z" fill="{BLADE}" stroke="{BLADE_EDGE}" stroke-width="0.9"/>'
            f'<rect x="-13" y="-67" width="26" height="4" rx="1.5" fill="{GOLD_EDGE}"/>'
            '<rect x="-2.2" y="-63" width="4.4" height="15" fill="#5a3d22"/>'
            f'<circle cx="0" cy="-46" r="3.4" fill="{GOLD_EDGE}"/>'
            '</g>')


def prop_fieldwall(x, y, s):
    """A low wall of field stones, the kind that lined a path "between the vineyards, with a wall on
    either side" (Numbers 22:24). 160 units long, 30 high."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<path d="M-80 0 V-26 Q-40 -32 0 -28 Q40 -32 80 -26 V0 Z" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.1"/>']
    for row, yy in enumerate((-8, -18)):
        for k in range(8):
            out.append(f'<ellipse cx="{-72 + k * 20 + (row % 2) * 10}" cy="{yy}" rx="9" ry="5" fill="#a89e8f" stroke="{STONE_EDGE}" stroke-width="0.6"/>')
    out.append('</g>')
    return "".join(out)


def prop_beam(x, y, s):
    """The beam taken out and laid down (Matthew 7:5): the same timber `eye = "beam"` draws, on the
    ground, 170 units long."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<path d="M-85 -2 L83 -4 L85 -18 L-85 -14 Z" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="1"/>',
           f'<path d="M-70 -9 Q0 -12 70 -10 M-60 -6 Q10 -8 60 -7" fill="none" stroke="{WOOD_GRAIN}" stroke-width="0.8"/>',
           f'<ellipse cx="84" cy="-11" rx="3" ry="7.5" fill="#c79b67" stroke="{WOOD_EDGE}" stroke-width="0.8"/>',
           '</g>']
    return "".join(out)


# --- the mustard seed and the leaven (Matthew 13:31-33; Ezekiel 17:22-24) ------------------------

BIRD_KINDS = (("#6b5a46", "#c9a77a"), ("#3f4f63", "#d9d2c0"), ("#8a3a28", "#e2b48a"), ("#5c6b3a", "#d8cfa0"),
              ("#2f2a26", "#a89a7a"))


def _bird(x, y, k=0, flip=False, r=1.0):
    """A small bird perched, facing right (or left with flip), in one of five plumages: Ezekiel's "every
    kind of bird" (17:23) is drawn as birds that do not match."""
    body, breast = BIRD_KINDS[k % len(BIRD_KINDS)]
    m = -1 if flip else 1
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({m * r:.2f} {r:.2f})">'
            f'<path d="M-9 -4 Q-6 -12 2 -11 Q7 -14 10 -10 L14 -9 L10 -7 Q8 -1 0 0 Q-6 0 -9 -4 Z" fill="{body}" stroke="#1e1a16" stroke-width="0.6"/>'
            f'<path d="M-2 -6 Q4 -9 8 -6 Q6 -2 0 -2 Z" fill="{breast}"/>'
            '<path d="M-9 -4 L-15 -2 L-10 -7 Z" fill="#1e1a16" opacity="0.7"/>'
            '<circle cx="7.5" cy="-10" r="0.9" fill="#f4efe2"/></g>')


def _nest(x, y, r=1.0):
    return (f'<path d="M{x - 9 * r:.1f} {y - 4 * r:.1f} Q{x:.1f} {y + 5 * r:.1f} {x + 9 * r:.1f} {y - 4 * r:.1f} '
            f'Q{x:.1f} {y - 1 * r:.1f} {x - 9 * r:.1f} {y - 4 * r:.1f} Z" fill="#8a6a42" stroke="#4e3822" stroke-width="0.7"/>'
            f'<path d="M{x - 7 * r:.1f} {y - 2.5 * r:.1f} l4 2 M{x + 1 * r:.1f} {y - 1.5 * r:.1f} l5 -1.5" stroke="#5e4224" stroke-width="0.6"/>')


def prop_seed(x, y, s):
    """The mustard seed, "the smallest of all seeds" (Matthew 13:32): a tilled furrow with one dark seed
    falling into it, too small to see, so a faint dashed ring shows where it is (as the speck in an eye).
    Put it under a sower's hand with `y`."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-40 0 Q-20 -9 0 -9 Q20 -9 40 0 Z" fill="#7a5a3a" stroke="#4e3822" stroke-width="1"/>'
            '<path d="M-28 -4 q5 -3 10 0 M-4 -6 q5 -3 10 0 M16 -4 q5 -3 10 0" fill="none" stroke="#4e3822" stroke-width="0.8"/>'
            f'<circle cx="2" cy="-30" r="7" fill="none" stroke="{RED}" stroke-width="0.9" stroke-dasharray="1.6 1.4"/>'
            '<circle cx="2" cy="-30" r="1.3" fill="#2f2418"/>'
            '<path d="M2 -24 V-14" stroke="#4e3822" stroke-width="0.6" stroke-dasharray="1.5 2"/></g>')


def prop_herbs(x, y, s):
    """A garden plant, about knee-high: "larger than all the garden plants" (Matthew 13:32) needs the
    garden plants beside it to measure by. No species: Matthew names none."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for dx, h, rot in ((-6, 22, -18), (0, 28, 0), (6, 20, 20), (-2, 16, -40), (3, 17, 42)):
        out.append(f'<path d="M0 0 Q{dx * 0.5:.1f} {-h * 0.5:.1f} {dx:.1f} {-h:.1f}" fill="none" stroke="#4f7a2e" stroke-width="1.4"/>'
                   f'<ellipse cx="{dx:.1f}" cy="{-h:.1f}" rx="3.2" ry="6" fill="#6f9a3e" stroke="#3f6a2a" stroke-width="0.6" '
                   f'transform="rotate({rot} {dx:.1f} {-h:.1f})"/>')
    out.append('</g>')
    return "".join(out)


def prop_nesting_tree(x, y, s):
    """The mustard plant grown: "larger than all the garden plants and becomes a tree, so that the birds
    of the air come and make nests in its branches" (Matthew 13:32). A many-stemmed garden plant become
    a tree, with nests and birds of several kinds in it; two birds still coming. About 175 units tall,
    170 wide; its foot sits on y."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-8 0 Q-6 -40 -10 -70 L-2 -74 Q2 -40 9 0 Z" fill="#6b5a34" stroke="#3e3218" stroke-width="1.1"/>']
    for bx, by, ex, ey in ((-6, -50, -62, -92), (-4, -64, -40, -126), (2, -68, 4, -150), (4, -60, 44, -128), (6, -46, 66, -94)):
        out.append(f'<path d="M{bx} {by} Q{(bx + ex) / 2 - 6:.0f} {(by + ey) / 2:.0f} {ex} {ey}" fill="none" stroke="#6b5a34" '
                   'stroke-width="4.2" stroke-linecap="round"/>')
    for cx, cy, r, fill in ((-60, -96, 26, EDEN_LEAF_DARK), (62, -98, 26, EDEN_LEAF_DARK), (-38, -128, 28, EDEN_LEAF),
                            (40, -130, 28, EDEN_LEAF), (2, -150, 30, "#6a9a44")):
        out.append(_canopy(cx, cy, r, fill, "#2f4f1f"))
    for nx, ny in ((-50, -100), (46, -118), (-14, -150), (64, -86)):
        out.append(_nest(nx, ny, 1.1))
    for k, (bx, by, fl) in enumerate(((-50, -106, False), (46, -124, True), (-14, -156, False), (64, -92, True), (-30, -134, True))):
        out.append(_bird(bx, by, k, fl, 1.0))
    out.append('<path d="M86 -170 q6 -6 12 0 q6 -6 12 0 M108 -150 q5 -5 10 0 q5 -5 10 0" fill="none" stroke="#2f2a26" stroke-width="1.4"/>')
    out.append('</g>')
    return "".join(out)


def _trough(inside):
    """A kneading trough of wood, about 110 units wide and 26 deep, feet on y, with `inside` drawn
    behind its front board."""
    return (inside +
            f'<path d="M-56 -26 H56 L48 -4 H-48 Z" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="1.2"/>'
            f'<path d="M-50 -18 Q0 -21 50 -18 M-48 -11 Q0 -13 48 -11" fill="none" stroke="{WOOD_GRAIN}" stroke-width="0.8"/>'
            f'<path d="M-44 -4 V0 M44 -4 V0" stroke="{WOOD_EDGE}" stroke-width="3"/>')


def prop_trough(x, y, s):
    """Three measures of flour in a kneading trough, the leaven just going into the middle one: "leaven
    that a woman took and hid in three measures of flour" (Matthew 13:33). The three σάτα are drawn as
    three heaps, a count drawn as that many."""
    inside = ''.join(f'<path d="M{cx - 18} -24 Q{cx - 10} -44 {cx} -46 Q{cx + 10} -44 {cx + 18} -24 Z" fill="#f2ead6" '
                     'stroke="#b9ab8c" stroke-width="0.9"/>' for cx in (-34, 0, 34))
    inside += '<ellipse cx="2" cy="-44" rx="5" ry="3.4" fill="#c9a66a" stroke="#8d6a3e" stroke-width="0.8"/>'
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">{_trough(inside)}</g>'


def prop_trough_risen(x, y, s):
    """The same trough "till it was all leavened" (Matthew 13:33): one dough risen over the rim, nothing
    of the three heaps left unraised, the leaven nowhere to be seen."""
    inside = ('<path d="M-58 -24 Q-60 -52 -30 -60 Q0 -72 30 -60 Q60 -52 58 -24 Z" fill="#efdcb0" stroke="#b39466" stroke-width="1.1"/>'
              '<path d="M-36 -50 Q-20 -60 0 -60 M12 -56 Q30 -56 42 -46" fill="none" stroke="#ffffff90" stroke-width="2.2"/>')
    for bx, by, r in ((-30, -42, 2.2), (-12, -50, 1.6), (8, -44, 2.4), (26, -50, 1.7), (40, -36, 2), (-44, -32, 1.6), (0, -32, 1.8)):
        inside += f'<circle cx="{bx}" cy="{by}" r="{r}" fill="none" stroke="#b39466" stroke-width="0.7"/>'
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">{_trough(inside)}</g>'


def prop_cedar(x, y, s):
    """The LORD's planting become "a noble cedar", with "every kind of bird" dwelling under it and nesting
    in the shade of its branches (Ezekiel 17:23): a cedar of Lebanon's flat, tiered boughs, birds of
    every plumage among them. About 160 units tall, 190 wide; its foot sits on y, so set y on a summit."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-7 0 Q-5 -60 -3 -150 H3 Q5 -60 7 0 Z" fill="#5e4428" stroke="#3a2816" stroke-width="1"/>']
    for ty, half in ((-40, 95), (-72, 80), (-102, 62), (-128, 44), (-150, 26)):
        out.append(f'<path d="M{-half} {ty + 6} Q{-half * 0.5:.0f} {ty - 12} 0 {ty - 14} Q{half * 0.5:.0f} {ty - 12} {half} {ty + 6} '
                   f'Q{half * 0.4:.0f} {ty} 0 {ty + 2} Q{-half * 0.4:.0f} {ty} {-half} {ty + 6} Z" fill="#3f6a3a" stroke="#22401f" stroke-width="1"/>'
                   f'<path d="M{-half * 0.8:.0f} {ty} Q0 {ty - 10} {half * 0.8:.0f} {ty}" fill="none" stroke="#ffffff25" stroke-width="2"/>')
    for k, (bx, by, fl) in enumerate(((-70, -44, False), (60, -46, True), (-40, -76, False), (36, -106, True), (-18, -130, False),
                                      (82, -42, True), (10, -78, True))):
        out.append(_bird(bx, by, k, fl, 1.0))
    out.append(_nest(-56, -38, 1.0) + _nest(22, -100, 1.0))
    for bx, k in ((-46, 1), (-8, 3), (30, 4)):
        out.append(_bird(bx, -2, k, bx > 0, 1.0))
    out.append('</g>')
    return "".join(out)


def prop_wheat(x, y, s):
    """A clump of wheat in the ear, for "let both grow together until the harvest" (Matthew 13:30)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for dx, h, lean in ((-6, 50, -6), (0, 56, 0), (6, 48, 7), (-2, 44, -3), (3, 52, 3)):
        tx, ty = dx + lean, -h
        out.append(f'<path d="M{dx} 0 Q{dx + lean * 0.3:.1f} {-h * 0.5:.1f} {tx} {ty}" fill="none" stroke="#a88a3e" stroke-width="1.2"/>'
                   f'<ellipse cx="{tx}" cy="{ty - 6}" rx="2.6" ry="8" fill="#d9b85a" stroke="#8d6a1a" stroke-width="0.6" '
                   f'transform="rotate({lean * 2} {tx} {ty - 6})"/>')
    out.append('</g>')
    return "".join(out)


def prop_weeds(x, y, s):
    """A clump of weeds sown among the wheat (Matthew 13:25): ζιζάνια, darnel, which looks like wheat until
    it heads. Drawn darker, with loose drooping heads, so the two can be told apart in a panel."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for dx, h, lean in ((-6, 48, -10), (0, 54, 4), (6, 46, 12), (-2, 42, -4)):
        tx, ty = dx + lean, -h
        out.append(f'<path d="M{dx} 0 Q{dx + lean * 0.2:.1f} {-h * 0.6:.1f} {tx} {ty}" fill="none" stroke="#4f5a34" stroke-width="1.2"/>')
        for j in range(4):
            out.append(f'<ellipse cx="{tx + (j % 2 * 2 - 1) * 3:.1f}" cy="{ty + j * 5:.1f}" rx="1.8" ry="3" fill="#5c5a3a" '
                       f'stroke="#33331f" stroke-width="0.5" transform="rotate({(j % 2 * 2 - 1) * 35} {tx:.1f} {ty + j * 5:.1f})"/>')
    out.append('</g>')
    return "".join(out)


def prop_felled_tree(x, y, s):
    """Nebuchadnezzar's tree cut down: "Chop down the tree and lop off its branches… Let the beasts flee
    from under it and the birds from its branches" (Daniel 4:14). A stump with its roots left in the
    ground (4:15), the trunk felled beside it, lopped branches, and birds flying off. About 150 units
    wide; the stump's foot sits on y."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<path d="M-16 0 Q-14 -18 -12 -26 L12 -26 Q14 -18 16 0 Z" fill="#6b4a2a" stroke="#3e2a16" stroke-width="1.1"/>',
           '<ellipse cx="0" cy="-26" rx="12" ry="4" fill="#c79b67" stroke="#5a3d22" stroke-width="0.9"/>',
           '<path d="M-6 -26 a6 2 0 1 0 12 0 a3 1 0 1 0 -6 0" fill="none" stroke="#8a6a42" stroke-width="0.6"/>',
           '<path d="M-16 0 q-10 2 -16 6 M16 0 q10 2 18 5" stroke="#3e2a16" stroke-width="2" fill="none"/>',
           '<path d="M22 -4 L150 -14 L152 -2 L24 6 Z" fill="#6b4a2a" stroke="#3e2a16" stroke-width="1.1"/>',
           '<ellipse cx="151" cy="-8" rx="3" ry="6.5" fill="#c79b67" stroke="#5a3d22" stroke-width="0.8"/>']
    for bx, by, ex, ey in ((60, -8, 70, -30), (95, -11, 112, -34), (128, -13, 136, -30)):
        out.append(f'<path d="M{bx} {by} L{ex} {ey}" stroke="#6b4a2a" stroke-width="2.4" stroke-linecap="round"/>')
    for lx, ly in ((-48, 2), (-30, 5), (40, 8), (80, 7), (118, 6)):
        out.append(f'<path d="M{lx} {ly} q4 -6 9 -2 q-3 5 -9 2 z" fill="{EDEN_LEAF_DARK}" stroke="#2f4f1f" stroke-width="0.5"/>')
    for fx, fy, r in ((-14, -62, 1.2), (12, -80, 1.0), (36, -58, 1.1), (56, -76, 0.9), (-34, -78, 1.0)):
        out.append(f'<path d="M{fx - 8 * r:.1f} {fy:.1f} q{4 * r:.1f} {-5 * r:.1f} {8 * r:.1f} 0 q{4 * r:.1f} {-5 * r:.1f} {8 * r:.1f} 0" '
                   'fill="none" stroke="#2f2a26" stroke-width="1.5" stroke-linecap="round"/>')
    out.append('</g>')
    return "".join(out)


def prop_leavened_loaf(x, y, s):
    """A loaf "baked with leaven" (Leviticus 23:17): risen and domed, its crumb opened by the leaven,
    to set against the flat loaf. A pair of them is the Feast of Weeks' "two loaves"."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            '<path d="M-12 0 Q-13 -13 0 -14 Q13 -13 12 0 Z" fill="#d9a85e" stroke="#8d6a3e" stroke-width="1"/>'
            '<path d="M-6 -10 Q0 -13 6 -10" fill="none" stroke="#f3d9a0" stroke-width="1.6"/>'
            '<path d="M-5 -6 l3 -3 M2 -7 l3 -3" stroke="#8d6a3e" stroke-width="0.8"/></g>')


def prop_prison(x, y, s):
    """A prison's barred window in a stone wall (Matthew 18:30: "put him in prison"), drawn with
    `front = true` over a figure standing behind it, who shows between the bars."""
    w, h, ow, oh, oy = 150, 120, 74, 64, -102
    hole = f"M{-ow / 2} {oy} h{ow} v{oh} h{-ow} Z"
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           f'<path d="M{-w / 2} {-h} h{w} v{h} h{-w} Z {hole}" fill="{STONE}" fill-rule="evenodd" '
           f'stroke="{STONE_EDGE}" stroke-width="1.4"/>']
    for row in range(5):
        yy = -h + row * h / 5
        out.append(f'<path d="M{-w / 2} {yy:.1f} H{-ow / 2} M{ow / 2} {yy:.1f} H{w / 2}" stroke="{STONE_EDGE}" stroke-width="0.6"/>')
    out.append(f'<path d="M{-w / 2} {oy + oh} H{w / 2}" stroke="{STONE_EDGE}" stroke-width="0.6"/>')
    for k in range(1, 6):
        bx = -ow / 2 + k * ow / 6
        out.append(f'<path d="M{bx:.1f} {oy} V{oy + oh}" stroke="#2a2420" stroke-width="3.2"/>')
    out.append(f'<path d="M{-ow / 2} {oy + oh / 2} H{ow / 2}" stroke="#2a2420" stroke-width="2.4"/>')
    out.append('</g>')
    return "".join(out)


def _on_wheel(x, y, s, clay):
    """Clay on a potter's wheel. The Hebrew of Jeremiah 18:3 is a dual from the word for stone (H70, הָאָבְנָיִם,
    from H68), "the two stones": a broad stone below and the working stone above it on one axle."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<path d="M-30 -5 V1 Q0 11 30 1 V-5 Z" fill="#8c8273" stroke="{STONE_EDGE}" stroke-width="1"/>'
            f'<ellipse cx="0" cy="-5" rx="30" ry="6.5" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1"/>'
            f'<rect x="-4" y="-24" width="8" height="20" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="0.9"/>'
            f'<path d="M-23 -28 V-24 Q0 -15 23 -24 V-28 Z" fill="#8c8273" stroke="{STONE_EDGE}" stroke-width="1"/>'
            f'<ellipse cx="0" cy="-28" rx="23" ry="5" fill="#b3a898" stroke="{STONE_EDGE}" stroke-width="1"/>'
            f'<ellipse cx="0" cy="-28" rx="17" ry="3.4" fill="none" stroke="{STONE_EDGE}" stroke-width="0.5" opacity="0.6"/>'
            f'{clay}</g>')


def prop_wheel_marred(x, y, s):
    """The vessel marred in the potter's hand (Jeremiah 18:4): the wall slumped and torn, still wet."""
    return _on_wheel(x, y, s,
        f'<path d="M-11 -28 Q-17 -38 -12 -48 Q-13 -57 -6 -58 Q0 -60 4 -54 Q9 -50 15 -46 Q23 -40 19 -33 Q16 -28 11 -27 Q0 -24 -11 -28 Z" '
        f'fill="{CLAY}" stroke="{INK}" stroke-width="1.1"/>'
        f'<path d="M-11 -54 Q-5 -49 1 -53 Q7 -46 15 -45 Q8 -41 2 -47 Q-4 -45 -11 -54 Z" fill="{CLAY_DARK}" stroke="{INK}" stroke-width="0.8"/>'
        f'<path d="M1 -47 L4 -40 L-1 -36 L2 -29" fill="none" stroke="{INK}" stroke-width="1.3"/>'
        f'<path d="M15 -42 Q20 -37 15 -31 M-12 -44 Q-14 -37 -10 -32" fill="none" stroke="{CLAY_DARK}" stroke-width="1.3"/>')


def _vessel(k=""):
    return (f'<path d="M-8 -28 Q-18 -38 -12 -49 Q-8 -54 -9 -59 H9 Q8 -54 12 -49 Q18 -38 8 -28 Q0 -25 -8 -28 Z" '
            f'fill="{CLAY}" stroke="{INK}" stroke-width="1.1"/>'
            f'<ellipse cx="0" cy="-59" rx="9" ry="2.6" fill="{CLAY_DARK}" stroke="{INK}" stroke-width="0.9"/>'
            f'<path d="M-10 -47 Q-15 -39 -9 -32" fill="none" stroke="{CLAY_LITE}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<path d="M-13 -44 Q0 -40 13 -44 M-14.4 -40 Q0 -36 14.4 -40" fill="none" stroke="{CLAY_DARK}" stroke-width="0.8"/>{k}')


def prop_wheel_made(x, y, s):
    """The same clay formed "into another vessel" (Jeremiah 18:4), on the same two stones."""
    return _on_wheel(x, y, s, _vessel())


def prop_wheel_light(x, y, s):
    """The clay in God's hand (Jeremiah 18:6; Isaiah 64:8): the vessel on the wheel in light. God is the Potter
    here, so no figure is drawn."""
    rays = "".join(f'<path d="M{math.cos(a) * 30:.1f} {-46 + math.sin(a) * 30:.1f} L{math.cos(a) * r:.1f} {-46 + math.sin(a) * r:.1f}" '
                   f'stroke="{GOLD}" stroke-width="1.3" stroke-linecap="round" opacity="0.75"/>'
                   for a, r in [(math.radians(-172 + 16.4 * k), 52 if k % 2 else 64) for k in range(11)])
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})"><ellipse cx="0" cy="-46" rx="74" ry="66" fill="url(#comic-glow)"/>'
            f'<ellipse cx="0" cy="-46" rx="44" ry="42" fill="url(#comic-glow)"/>{rays}</g>' + _on_wheel(x, y, s, _vessel()))


def prop_flask(x, y, s):
    """A fired clay flask with a narrow neck, the בַּקְבֻּק (baqbuq, H1228) of Jeremiah 19:1, named for the sound it pours with."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">'
            f'<path d="M-3.4 -36 V-24 Q-13 -20 -13 -10 Q-13 0 0 0 Q13 0 13 -10 Q13 -20 3.4 -24 V-36 Z" fill="{FIRED}" stroke="{INK}" stroke-width="1.1"/>'
            f'<path d="M3 -33 Q11 -32 7 -22" fill="none" stroke="{INK}" stroke-width="2.8"/><path d="M3 -33 Q11 -32 7 -22" fill="none" stroke="{FIRED}" stroke-width="1.4"/>'
            f'<ellipse cx="0" cy="-36" rx="5" ry="1.8" fill="{CLAY_DARK}" stroke="{INK}" stroke-width="0.9"/>'
            f'<path d="M-9 -15 Q-10 -9 -7 -5" fill="none" stroke="#f0cba6" stroke-width="1.8" stroke-linecap="round"/></g>')


def prop_flask_smashed(x, y, s):
    """The flask shattered, so that it "can never again be repaired" (Jeremiah 19:10-11): the neck rolled clear,
    the belly in shards, splinters flung out."""
    shade = f'fill="{CLAY_DARK}" stroke="{INK}" stroke-width="0.8"'
    wall = f'fill="{FIRED}" stroke="{INK}" stroke-width="1.1"'
    # what is left of the belly, standing open with a jagged rim, and its dark inside
    base = (f'<path d="M-15 -11 L-10 -15 L-5 -10 L1 -16 L6 -11 L11 -15 L14 -9 Q12 2 0 2 Q-13 2 -15 -11 Z" {wall}/>'
            f'<path d="M-15 -11 L-10 -15 L-5 -10 L1 -16 L6 -11 L11 -15 L14 -9 Q0 -3 -15 -11 Z" {shade}/>')
    # curved pieces of the wall: each a crescent, outside face light and broken edge dark
    curved = "".join(f'<g transform="translate({a} {b}) rotate({r}) scale({k})"><path d="M-10 0 Q-6 -11 5 -10 L9 -4 L3 -3 Q-3 -3 -5 3 Z" {wall}/>'
                     f'<path d="M-10 0 L-5 3 Q-3 -3 3 -3 L9 -4" fill="none" stroke="{CLAY_DARK}" stroke-width="2"/></g>'
                     for a, b, r, k in [(-30, 2, -10, 1.0), (-22, 9, 160, 0.8), (21, 8, 30, 0.9), (4, 11, 200, 0.75), (-42, 8, 60, 0.6)])
    bits = "".join(f'<path d="M{a} {b} l4 -3 l3 4 l-5 2 Z" fill="{FIRED}" stroke="{INK}" stroke-width="0.7"/>'
                   for a, b in [(-36, -14), (40, -2), (30, -20), (-20, -24), (12, -26), (50, 7), (-52, 4)])
    burst = "".join(f'<path d="M{math.cos(a) * 26:.1f} {-10 + math.sin(a) * 20:.1f} L{math.cos(a) * 38:.1f} {-10 + math.sin(a) * 30:.1f}" stroke="{INK}" stroke-width="1.2" stroke-linecap="round"/>'
                    for a in [math.radians(d) for d in (-165, -140, -115, -90, -65, -40, -15)])
    # the narrow neck, snapped off with its handle
    neck = (f'<g transform="translate(36 6) rotate(68)"><path d="M3 -8 Q12 -7 8 4" fill="none" stroke="{INK}" stroke-width="2.8"/>'
            f'<path d="M3 -8 Q12 -7 8 4" fill="none" stroke="{FIRED}" stroke-width="1.4"/>'
            f'<path d="M-3.4 -11 V2 L-7 7 L-2 4 L2 8 L7 4 L3.4 1 V-11 Z" {wall}/><ellipse cx="0" cy="-11" rx="5" ry="1.9" {shade}/></g>')
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">{burst}{base}{curved}{bits}{neck}</g>'


def prop_pot_shelf(x, y, s):
    """A potter's shelf of finished pots. Atmosphere: Jeremiah 18 names the house, the wheel and the clay only."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">']
    for sy in (0, -34):
        out.append(f'<rect x="-52" y="{sy}" width="104" height="5" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="0.9"/>')
        for k, px in enumerate((-38, -14, 12, 37)):
            h, r = [(20, 9), (15, 11), (23, 7), (17, 10)][(k + (sy < 0)) % 4]
            fill = FIRED if (k + (sy < 0)) % 2 else "#b98560"
            out.append(f'<path d="M{px - r * .55:.1f} {sy - h} H{px + r * .55:.1f} Q{px + r * .4:.1f} {sy - h * .8:.1f} {px + r} {sy - h * .5:.1f} '
                       f'Q{px + r} {sy - 2} {px + r * .5:.1f} {sy} H{px - r * .5:.1f} Q{px - r} {sy - 2} {px - r} {sy - h * .5:.1f} '
                       f'Q{px - r * .4:.1f} {sy - h * .8:.1f} {px - r * .55:.1f} {sy - h} Z" fill="{fill}" stroke="{CLAY_DARK}" stroke-width="0.9"/>')
    return "".join(out) + '</g>'


BRICK = "#a9623f"
BRICK_EDGE = "#5b2f1c"
BARK = "#7b6a58"
BARK_EDGE = "#3f342a"


def prop_furnace(x, y, s):
    """The blazing furnace of Daniel 3, a brick kiln alight. The text gives it a door (3:26) and no other form."""
    dome = "M-70 0 V-74 Q-66 -128 -26 -142 H26 Q66 -128 70 -74 V0 Z"
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<ellipse cx="0" cy="-90" rx="130" ry="120" fill="url(#comic-fire)"/>',
           '<path d="M-22 -138 Q-34 -172 -14 -190 Q-12 -170 -2 -178 Q-4 -204 12 -218 Q12 -190 22 -186 Q34 -166 22 -138 Z" fill="#e8873a"/>'
           '<path d="M-12 -138 Q-16 -160 -4 -168 Q2 -156 6 -176 Q18 -158 12 -138 Z" fill="#f6d36a"/>',
           f'<path d="{dome}" fill="{BRICK}" stroke="{BRICK_EDGE}" stroke-width="1.6"/>']
    for row in range(10):
        yy = -12 - 13 * row
        half = 70 if yy > -74 else 70 - (-74 - yy) ** 2 / 110
        out.append(f'<path d="M{-half:.1f} {yy} H{half:.1f}" stroke="{BRICK_EDGE}" stroke-width="0.8" opacity="0.55"/>')
        for k in range(-3, 4):
            bx = k * 22 + (row % 2) * 11
            if abs(bx) < half - 3:
                out.append(f'<path d="M{bx} {yy} v13" stroke="{BRICK_EDGE}" stroke-width="0.8" opacity="0.55"/>')
    out.append(f'<path d="M-32 0 V-46 Q-30 -78 0 -80 Q30 -78 32 -46 V0 Z" fill="#2a1208" stroke="{BRICK_EDGE}" stroke-width="5"/>'
               '<path d="M-28 0 Q-32 -36 -18 -56 Q-14 -38 -6 -48 Q-4 -70 6 -72 Q8 -50 16 -54 Q32 -34 28 0 Z" fill="#e8873a"/>'
               '<path d="M-18 0 Q-20 -24 -10 -36 Q-4 -24 2 -44 Q14 -34 18 0 Z" fill="#f6d36a"/>'
               '<path d="M-8 0 Q-8 -14 0 -22 Q9 -14 8 0 Z" fill="#fff3c4"/>')
    return "".join(out) + '</g>'


def _limb(x, y, angle, length, width, depth, out, turn):
    """One limb and its forks, for a bare tree. `turn` varies the forks without a random number."""
    x2, y2 = x + length * math.cos(angle), y - length * math.sin(angle)
    bend = 0.14 * length * (1 if turn % 2 else -1)
    mx, my = (x + x2) / 2 + bend * math.sin(angle), (y + y2) / 2 + bend * math.cos(angle)
    out.append((depth, f"M{x:.1f} {y:.1f} Q{mx:.1f} {my:.1f} {x2:.1f} {y2:.1f}", width))
    if depth == 0:
        return
    for k, spread in enumerate((0.52, -0.46) if depth % 2 else (0.40, -0.58, 0.02)):
        _limb(x2, y2, angle + spread + 0.07 * ((turn + k) % 3 - 1), length * (0.74 - 0.05 * ((turn + k) % 3)),
              width * 0.62, depth - 1, out, turn * 2 + k + 1)


def prop_bare_tree(x, y, s):
    """A fig tree with no bud on it (Habakkuk 3:17): bare, low and wide-branched."""
    limbs = []
    for k, a in enumerate((2.25, 1.62, 0.95)):
        _limb(0, -30, a, 34, 9, 4, limbs, k + 1)
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})" fill="none" stroke-linecap="round">',
           '<ellipse cx="0" cy="0" rx="40" ry="5" fill="#00000022"/>']
    for colour, grow in ((BARK_EDGE, 1.8), (BARK, 0)):
        out.append(f'<path d="M-13 2 Q-6 -10 -8 -34 L8 -34 Q7 -10 14 2 Z" fill="{colour}" stroke="{colour}" stroke-width="{grow}"/>')
        out += [f'<path d="{d}" stroke="{colour}" stroke-width="{w + grow:.1f}"/>' for _, d, w in limbs]
    return "".join(out) + '</g>'


def prop_stall(x, y, s):
    """Cattle stalls with nothing in them (Habakkuk 3:17): a roofed shed of three bays, each manger empty."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})">',
           '<rect x="-84" y="-78" width="168" height="78" fill="#3c2c1e"/>',
           '<path d="M-84 -6 H84 V0 H-84 Z" fill="#6b543a"/>']
    for bx in (-56, 0, 56):
        out.append(f'<path d="M{bx - 19} -26 H{bx + 19} L{bx + 14} -9 H{bx - 14} Z" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="1"/>'
                   f'<path d="M{bx - 15} -24 H{bx + 15} L{bx + 12} -19 H{bx - 12} Z" fill="#2b1f15"/>'
                   f'<path d="M{bx - 11} -9 V0 M{bx + 11} -9 V0" stroke="{WOOD_EDGE}" stroke-width="2.6"/>')
    for px in (-84, -28, 28, 84):
        out.append(f'<rect x="{px - 4}" y="-82" width="8" height="82" fill="{WOOD}" stroke="{WOOD_EDGE}" stroke-width="1"/>')
    out.append(f'<path d="M-98 -80 L-80 -106 H80 L98 -80 Z" fill="#b79a5e" stroke="{WOOD_EDGE}" stroke-width="1.2"/>'
               f'<path d="M-64 -104 L-76 -82 M-38 -104 L-45 -82 M-12 -104 L-14 -82 M14 -104 L16 -82 M40 -104 L47 -82 M66 -104 L78 -82" '
               f'stroke="{WOOD_EDGE}" stroke-width="0.9" opacity="0.6"/>')
    return "".join(out) + '</g>'


PROPS = {"furnace": prop_furnace, "bare_tree": prop_bare_tree, "stall": prop_stall, "wheel_marred": prop_wheel_marred, "wheel_made": prop_wheel_made, "wheel_light": prop_wheel_light,
         "flask": prop_flask, "flask_smashed": prop_flask_smashed, "pot_shelf": prop_pot_shelf,
         "prison": prop_prison, "beam": prop_beam, "fruit_tree": prop_fruit_tree, "thicket": prop_thicket, "serpent": prop_serpent, "vine": prop_vine, "sheep": prop_sheep, "load": prop_load, "shaft": prop_shaft, "spring": prop_spring, "yoke": prop_yoke, "well": prop_well, "tomb_sealed": prop_tomb_sealed, "jar": prop_jar, "lampstand": prop_lampstand, "golden_lampstand": prop_golden_lampstand, "gift": prop_gift, "crosses": prop_crosses, "tomb": prop_tomb, "cloud": prop_cloud,
         "ruin": prop_ruin, "breath": prop_breath, "fire": prop_fire, "burning": prop_burning, "rooster": prop_rooster, "kophinos": prop_kophinos, "spyris": prop_spyris,
         "hull": prop_hull, "loaf": prop_loaf, "refined": prop_refined, "bema": prop_bema, "throne": prop_throne, "seat": prop_seat,
         "books": prop_books, "crown": prop_crown, "figleaves": prop_figleaves, "hand": prop_hand, "wall": prop_wall, "idol": prop_idol,
         "ark": prop_ark, "tower": prop_tower, "tablets": prop_tablets, "rainbow": prop_rainbow,
         "statue": prop_statue, "stone": prop_stone, "chaff": prop_chaff, "mountain": prop_mountain, "bed": prop_bed,
         "donkey": prop_donkey, "donkey_down": prop_donkey_down, "angel_sword": prop_angel_sword, "fieldwall": prop_fieldwall,
         "sprout": prop_sprout, "hoard": prop_hoard, "water": prop_water, "colt": prop_colt, "white_horse": prop_white_horse, "diadems": prop_diadems,
         "seed": prop_seed, "herbs": prop_herbs, "nesting_tree": prop_nesting_tree, "trough": prop_trough,
         "trough_risen": prop_trough_risen, "cedar": prop_cedar, "wheat": prop_wheat, "weeds": prop_weeds,
         "felled_tree": prop_felled_tree, "leavened_loaf": prop_leavened_loaf, "pig": prop_pig, "house": prop_house,
         "high_throne": prop_high_throne, "seraph": prop_seraph, "seraph_coal": prop_seraph_coal, "altar": prop_altar}


SCENES = {
    "grassland": scene_grassland,
    "decapolis": scene_decapolis,
    "hall": scene_hall,
    "lake": scene_lake,
    "shore": scene_shore,
    "courtyard": scene_courtyard,
    "street": scene_street,
    "colonnade": scene_colonnade,
    "temple": scene_temple,
    "synagogue": scene_synagogue,
    "pool": scene_pool,
    "hills": scene_hills,
    "plain": scene_plain,
    "room": scene_room,
    "vista": scene_vista,
    "cave": scene_cave,
    "eden": scene_eden,
    "sanctuary": scene_sanctuary,
}


# --- emphasis ------------------------------------------------------------------------------------
#
# The tools a comic uses to make its key beat land: where the camera stands (shot, camera, inset),
# how far away people are (horizon, depth, haze), where the light falls (spotlight, burst), what
# colour the moment is (grade, look) and the marks drawn round a blank face to say what it feels
# (marks). Each one is a panel or cast key in the TOML, so every comic can use it.

# Shot sizes: how much bigger than the panel's normal framing the camera draws its subject.
SHOTS = {"medium": 1.5, "close": 2.0, "extreme": 3.0}

# A figure's look, applied by recolouring the figure itself so it stays crisp at any size. "cold"
# drains it toward a grey-blue, for love growing cold (Matthew 24:12); "warm" lifts it toward gold;
# "silhouette" is a dark shape for a foreground figure the camera looks past; "faded" is one leaving
# the story; "soiled" browns and dulls the clothes, for filthy garments (Zechariah 3:3; Jude 23);
# "radiant" lifts the whole figure toward white, for the Transfiguration, where "his face shone like
# the sun, and his clothes became white as light" (Matthew 17:2).
def _cold(r, g, b):
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    return 0.72 * lum + 10, 0.8 * lum + 22, 0.92 * lum + 46


def _warm(r, g, b):
    return r * 1.04 + 14, g * 1.0 + 8, b * 0.82


def _soiled(r, g, b):
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    return 0.55 * lum + 30, 0.5 * lum + 22, 0.4 * lum + 10


def _radiant(r, g, b):
    return r + (255 - r) * 0.62, g + (255 - g) * 0.6, b + (255 - b) * 0.5


LOOKS = {"radiant": _radiant, "cold": _cold, "warm": _warm, "soiled": _soiled, "silhouette": lambda r, g, b: (42, 32, 22)}


def recolour(svg, look):
    """Every colour in a figure's svg passed through a look; an alpha suffix (#00000030) is kept."""
    if look == "faded":
        return f'<g opacity="0.42">{svg}</g>'
    fn = LOOKS[look]

    def sub(m):
        h_ = m.group(1)
        r, g, b = (int(h_[k:k + 2], 16) for k in (0, 2, 4))
        return "#" + "".join(f"{max(0, min(255, int(v))):02x}" for v in fn(r, g, b))
    return re.sub(r"#([0-9a-fA-F]{6})(?=[0-9a-fA-F]{2}\b|\b)", sub, svg)


# A panel's colour grade, laid over the whole frame.
GRADES = {"cold": ("#4f78a8", 0.22), "warm": ("#e8a640", 0.15), "dark": ("#140f08", 0.35)}

COLD = "#5b86b8"


def emanata(kind, hx, hy, s, face):
    """The marks cartoonists draw round a head to show what it feels. Faces here are blank, so these
    carry the emotion; draw only one the text states or shows (Elijah "was afraid", 1 Kings 19:3)."""
    f = face
    if kind == "shock":
        return "".join(f'<path d="M{hx + dx * s:.1f} {hy - 18 * s:.1f} l{dx * 0.5 * s:.1f} {-11 * s:.1f}" stroke="{INK}" '
                       f'stroke-width="{2 * s:.1f}" stroke-linecap="round"/>' for dx in (-10, 0, 10))
    if kind == "sweat":
        return "".join(f'<path d="M{hx + f * dx * s:.1f} {hy + dy * s:.1f} q{3 * s:.1f} {6 * s:.1f} 0 {8 * s:.1f} '
                       f'q{-3 * s:.1f} {-2 * s:.1f} 0 {-8 * s:.1f} z" fill="#bfe0f2" stroke="#4a7fa0" stroke-width="{0.9 * s:.1f}"/>'
                       for dx, dy in ((15, -12), (18, -2)))
    if kind == "tears":
        return "".join(f'<path d="M{hx + f * 8 * s:.1f} {hy + dy * s:.1f} q{2.6 * s:.1f} {5 * s:.1f} 0 {7 * s:.1f} '
                       f'q{-2.6 * s:.1f} {-2 * s:.1f} 0 {-7 * s:.1f} z" fill="#bfe0f2" stroke="#4a7fa0" stroke-width="{0.8 * s:.1f}"/>'
                       for dy in (2, 12, 22))
    if kind == "sigh":
        return (f'<path d="M{hx + f * 14 * s:.1f} {hy + 2 * s:.1f} q{f * 10 * s:.1f} {-2 * s:.1f} {f * 12 * s:.1f} {6 * s:.1f} '
                f'q{f * 2 * s:.1f} {7 * s:.1f} {f * 10 * s:.1f} {5 * s:.1f}" fill="none" stroke="{MUTED}" stroke-width="{1.6 * s:.1f}" '
                f'stroke-linecap="round"/>')
    if kind in ("question", "exclaim"):
        return text(hx + f * 4 * s, hy - 20 * s, "?" if kind == "question" else "!", round(22 * s, 1), "middle", "bold",
                    fill=RED if kind == "exclaim" else INK)
    if kind == "heart":
        return (f'<path d="M{hx:.1f} {hy - 18 * s:.1f} c{-2 * s:.1f} {-6 * s:.1f} {-10 * s:.1f} {-6 * s:.1f} {-10 * s:.1f} 0 '
                f'c0 {5 * s:.1f} {10 * s:.1f} {9 * s:.1f} {10 * s:.1f} {9 * s:.1f} c0 0 {10 * s:.1f} {-4 * s:.1f} {10 * s:.1f} {-9 * s:.1f} '
                f'c0 {-6 * s:.1f} {-8 * s:.1f} {-6 * s:.1f} {-10 * s:.1f} 0 z" fill="{RED}" transform="translate(0 {-8 * s:.1f})"/>')
    if kind == "cold":
        # Shiver lines either side and a frost crystal over the head.
        out = [f'<path d="M{hx + side * 18 * s:.1f} {hy - 8 * s:.1f} q{side * 3 * s:.1f} {4 * s:.1f} 0 {8 * s:.1f} '
               f'q{-side * 3 * s:.1f} {4 * s:.1f} 0 {8 * s:.1f}" fill="none" stroke="{COLD}" stroke-width="{1.6 * s:.1f}"/>'
               for side in (-1, 1)]
        cx, cy, r = hx + f * 2 * s, hy - 26 * s, 6 * s
        out += [f'<path d="M{cx - r * math.cos(a):.1f} {cy - r * math.sin(a):.1f} L{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}" '
                f'stroke="{COLD}" stroke-width="{1.4 * s:.1f}" stroke-linecap="round"/>' for a in (0, math.pi / 3, 2 * math.pi / 3)]
        return "".join(out)
    if kind == "warm":
        return "".join(f'<path d="M{hx + dx * s:.1f} {hy - 18 * s:.1f} q{3 * s:.1f} {-4 * s:.1f} 0 {-8 * s:.1f} '
                       f'q{-3 * s:.1f} {-4 * s:.1f} 0 {-8 * s:.1f}" fill="none" stroke="{GOLD_EDGE}" stroke-width="{1.8 * s:.1f}" '
                       f'stroke-linecap="round"/>' for dx in (-8, 0, 8))
    if kind == "ember":
        # A wick burning low (Isaiah 42:3): a small flame that has not gone out.
        return (f'<path d="M{hx:.1f} {hy - 18 * s:.1f} q{-5 * s:.1f} {-6 * s:.1f} 0 {-14 * s:.1f} q{5 * s:.1f} {8 * s:.1f} 0 {14 * s:.1f} z" '
                f'fill="#e8873a" opacity="0.85"/><circle cx="{hx:.1f}" cy="{hy - 19 * s:.1f}" r="{2 * s:.1f}" fill="#f6d36a"/>')
    raise SystemExit(f"unknown mark {kind!r}: one of shock, sweat, tears, sigh, question, exclaim, heart, cold, warm, ember")


def focus_lines(cx, cy, w, h, color=INK, n=56):
    """Speed lines converging on a point, stopping short of it, so the eye is driven to what stands
    there: the comic's way of saying "this, here, now"."""
    out = []
    reach = math.hypot(max(cx, w - cx), max(cy, h - cy)) + 20
    clear = 0.3 * min(w, h)
    for k in range(n):
        a = 2 * math.pi * k / n + (k % 3) * 0.02
        r0 = clear * (1 + 0.45 * ((k * 37) % 11) / 11)
        half = 0.012 + 0.01 * ((k * 13) % 5) / 5
        p1 = (cx + reach * math.cos(a - half), cy + reach * math.sin(a - half))
        p2 = (cx + reach * math.cos(a + half), cy + reach * math.sin(a + half))
        tip = (cx + r0 * math.cos(a), cy + r0 * math.sin(a))
        out.append(f'<path d="M{p1[0]:.1f} {p1[1]:.1f} L{tip[0]:.1f} {tip[1]:.1f} L{p2[0]:.1f} {p2[1]:.1f} Z"/>')
    return f'<g fill="{color}" opacity="{0.55 if color != INK else 0.32}">{"".join(out)}</g>'


def spotlight(cx, cy, w, h, key, r=None):
    """Darken the frame away from one point, so a single figure stands in a pool of light."""
    r = r or max(w, h) * 0.75
    return (f'<defs><radialGradient id="spot{key}" gradientUnits="userSpaceOnUse" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}">'
            f'<stop offset="0" stop-color="#140f08" stop-opacity="0"/><stop offset="0.3" stop-color="#140f08" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#140f08" stop-opacity="0.66"/></radialGradient></defs>'
            f'<rect width="{w:.1f}" height="{h:.1f}" fill="url(#spot{key})"/>')


def _camera(fx, fy, z, at, vw, vh, w, h):
    """The (tx, ty) that puts stage point (fx, fy), drawn z times larger, at fraction `at` of a vw x vh
    frame, held so the frame never looks past the edge of the w x h stage."""
    tx = min(0.0, max(vw - w * z, at[0] * vw - fx * z))
    ty = min(0.0, max(vh - h * z, at[1] * vh - fy * z))
    return tx, ty

# --- words ---------------------------------------------------------------------------------------

def wrap(s, chars):
    words, rows, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > chars and cur:
            rows.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    rows.append(cur)
    return rows


EM = 0.5  # Georgia averages about half an em per character in mixed-case prose.


def _chars(width, size):
    return max(8, int(width / (size * EM)))


def fit(s, width, size):
    """Wrap to the fewest lines that fit width, then even the lines out so none is left an orphan.

    Returns (rows, the width the longest row needs)."""
    if not s.strip():
        return [], 0
    n = len(wrap(s, _chars(width, size)))
    chars = max(len(w) for w in s.split())
    while len(wrap(s, chars)) > n:
        chars += 1
    rows = wrap(s, chars)
    return rows, max(len(r) for r in rows) * size * EM


PIC_STEP = {"kophinos": 14, "spyris": 23, "loaf": 20, "gift": 22, "shaft": 84, "spring": 96}
PIC_H = 36
PIC_ROW = 32


def _picture_width(picture):
    return min(picture["n"], picture.get("per_row", picture["n"])) * PIC_STEP.get(picture["what"], 24) if picture else 0


def _picture_height(picture):
    """A picture's room in its bubble: `h` for a tall one (a shaft, a spring), plus a line for `label`.
    `per_row` stacks a long count in rows, for a phone panel too narrow to line it up."""
    rows = math.ceil(picture["n"] / picture.get("per_row", picture["n"]))
    return picture.get("h", PIC_H) + PIC_ROW * (rows - 1) + (18 if picture.get("caption") else 0)


def bubble(text_, x, y, w, target=None, style="speech", size=14.5, picture=None):
    """A speech bubble centred on x with its top at y; its tail points at target (x, y).

    style: "speech" (rounded), "shout" (jagged, bold), "whisper" (dotted outline, for an aside),
    "memory" (a cloud trailing small circles: what the speaker remembers), "voice" (gold, bold: a
    voice from heaven, whose tail points to the sky rather than a face). picture = {what, n} draws
    a counted row of props under the words, so a memory can show what it remembers.
    Returns (svg, height).
    """
    lh = size * 1.25
    rows, need = fit(text_, w - 28, size)
    w = max(min(w, need + 34), _picture_width(picture) + 30)
    h = 18 + lh * len(rows) + (_picture_height(picture) if picture else 0)
    x0, x1, y1 = x - w / 2, x + w / 2, y + h
    out = []
    stroke = f'stroke="{GOLD_EDGE if style == "voice" else INK}" stroke-width="{2.4 if style == "voice" else 1.8}"'
    bg = GOLD_TINT if style == "voice" else CARD
    if style == "shout":
        out.append(_jagged(x0 - 4, y - 4, w + 8, h + 8, stroke))
    if style == "text":
        # A writer's words with no speaker in the panel (Hebrews, Isaiah): a square box, no tail.
        target = None
    if style in ("memory", "thought"):
        out += _cloud(x0, y, w, h, stroke)
        if target:
            tx, ty = target
            sx, sy = (x, y + h + 6) if ty > y + h else ((x0 - 4, y + h / 2) if tx < x else (x1 + 4, y + h / 2))
            for k, r in enumerate((5, 3.6, 2.4)):
                f = (k + 1) / 4
                out.append(f'<circle cx="{sx + (tx - sx) * f * 0.8:.1f}" cy="{sy + (ty - sy) * f * 0.8:.1f}" r="{r}" fill="{CARD}" {stroke}/>')
        target = None
    if target:
        tx, ty = target
        if ty > y1:
            bx = min(max(tx, x0 + 22), x1 - 22)
            base = ((bx - 9, y1 - 2), (bx + 9, y1 - 2))
        elif ty < y:
            bx = min(max(tx, x0 + 22), x1 - 22)
            base = ((bx - 9, y + 2), (bx + 9, y + 2))
        else:
            side = x1 - 2 if tx > x else x0 + 2
            base = ((side, y + h / 2 - 8), (side, y + h / 2 + 8))
        mx, my = (base[0][0] + base[1][0]) / 2, (base[0][1] + base[1][1]) / 2
        # Stop short of the head so the tail never covers it.
        d = math.hypot(tx - mx, ty - my) or 1
        reach = max(14, d - 22)
        px, py = mx + (tx - mx) * reach / d, my + (ty - my) * reach / d
        out.append(f'<path d="M{base[0][0]:.1f} {base[0][1]:.1f} L{px:.1f} {py:.1f} L{base[1][0]:.1f} {base[1][1]:.1f} Z" '
                   f'fill="{bg}" {stroke} stroke-linejoin="round"/>')
    dash = ' stroke-dasharray="2 3"' if style == "whisper" else ""
    if style not in ("shout", "memory", "thought"):
        out.append(f'<rect x="{x0:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{3 if style == "text" else 16}" fill="{bg}" {stroke}{dash}/>')
    elif style in ("memory", "thought"):
        pass
    else:
        out.append(f'<rect x="{x0 + 2:.1f}" y="{y + 2:.1f}" width="{w - 4:.1f}" height="{h - 4:.1f}" fill="{CARD}"/>')
    if target:
        # Cover the tail's join with the outline.
        out.append(f'<path d="M{base[0][0]:.1f} {base[0][1]:.1f} L{base[1][0]:.1f} {base[1][1]:.1f}" stroke="{bg}" stroke-width="3"/>')
    ty_ = y + 9 + lh * 0.8
    on = False
    for r in rows:
        if "*" in text_:
            row, on = _rich(x, ty_, r, size, "bold" if style in ("shout", "voice") else None, style in ("memory", "thought"), on)
            out.append(row)
        else:
            out.append(text(x, ty_, r, size, "middle", "bold" if style in ("shout", "voice") else None,
                            italic=style in ("memory", "thought")))
        ty_ += lh
    if picture:
        step = PIC_STEP.get(picture["what"], 24)
        n, per_row = picture["n"], picture.get("per_row", picture["n"])
        base = y + h - 10 - (18 if picture.get("caption") else 0)
        for k in range(n):
            row = k // per_row
            in_row = min(per_row, n - row * per_row)
            out.append(PROPS[picture["what"]](x + step * (k % per_row - (in_row - 1) / 2),
                                              base - PIC_ROW * ((n - 1) // per_row - row), picture.get("s", 0.8)))
        if picture.get("caption"):
            # The word the thinker uses, under the thing it names: John 4's two words for one well.
            out.append(text(x, y + h - 10, picture["caption"], 12.5, "middle", None, italic=True))
    return out, h


def _rich(x, y, row, size, weight, italic, on):
    """One centred line of a bubble in which *starred words* are the key words: bold and red, the way a
    letterer leans on the word a line turns on. Emphasis can run across a line break; `on` carries it.
    Returns (svg, whether emphasis is still open at the line's end)."""
    spans = []
    for k, piece in enumerate(row.split("*")):
        if k:
            on = not on
        if piece:
            look = f' font-weight="bold" fill="{RED}"' if on else ""
            spans.append(f'<tspan{look}>{esc(piece)}</tspan>')
    attrs = (f'x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{INK}" text-anchor="middle"'
             + (f' font-weight="{weight}"' if weight else "") + (' font-style="italic"' if italic else ""))
    return f'<text {attrs}>{"".join(spans)}</text>', on


def plain(s):
    """A bubble's words without the emphasis marks, for the alt text and for checking against the ESV."""
    return s.replace("*", "")


def _cloud(x, y, w, h, stroke):
    """A thought-cloud: scalloped puffs round the edge, then the body laid over their inner halves."""
    puffs = []
    nx, ny = max(3, int(w // 26)), max(2, int(h // 24))
    for k in range(nx + 1):
        for yy in (y, y + h):
            puffs.append((x + w * k / nx, yy))
    for k in range(1, ny):
        for xx in (x, x + w):
            puffs.append((xx, y + h * k / ny))
    out = [f'<circle cx="{px:.1f}" cy="{py:.1f}" r="13" fill="{CARD}" {stroke}/>' for px, py in puffs]
    out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{CARD}"/>')
    return out


def _jagged(x, y, w, h, stroke, step=15, spike=7):
    pts, i = [], 0
    for (ax, ay, bx, by, nx, ny) in ((x, y, x + w, y, 0, -1), (x + w, y, x + w, y + h, 1, 0),
                                     (x + w, y + h, x, y + h, 0, 1), (x, y + h, x, y, -1, 0)):
        n = max(2, int(math.hypot(bx - ax, by - ay) // step))
        for k in range(n):
            t = k / n
            o = spike if i % 2 else 0
            pts.append(f"{ax + (bx - ax) * t + nx * o:.1f},{ay + (by - ay) * t + ny * o:.1f}")
            i += 1
    return f'<polygon points="{" ".join(pts)}" fill="{CARD}" {stroke} stroke-linejoin="round"/>'


def bubble_width(text_, w, style="speech", size=14.5, picture=None):
    """The width bubble() will actually draw: shrunk to the text, never wider than w (unless a
    picture needs the room), plus the spikes of a shout or the puffs of a memory."""
    core = max(min(w, fit(text_, w - 28, size)[1] + 34), _picture_width(picture) + 30)
    return core + {"shout": 8, "memory": 26, "thought": 26}.get(style, 0)


def caption(text_, x, y, w, size=14, dashed=False):
    """A narrator's box: gold-tinted, square-cornered, italic. dashed=True is an aside that marks a
    reading or an inference, in the site's confidence code. Returns (svg, height)."""
    lh = size * 1.25
    rows, _ = fit(text_, w - 20, size)
    h = 12 + lh * len(rows)
    look = f'fill="{PAPER}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="5 4"' if dashed else \
        f'fill="{GOLD_TINT}" stroke="{INK}" stroke-width="1.4"'
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {look}/>']
    ty = y + 6 + lh * 0.8
    for r in rows:
        out.append(text(x + 10, ty, r, size, italic=True))
        ty += lh
    return out, h


# --- layouts -------------------------------------------------------------------------------------
#
# A layout is a list of rows, each [height, weight, weight, ...]: the row's height and the relative
# width of each panel in it. Name the story shape the layout serves, not its geometry, so an author
# picks by what the comic has to do.

LAYOUTS = {
    # Set the scene, two beats of exchange, the reveal across the foot.
    "setting-exchange-reveal": [[250, 1], [300, 1, 1], [300, 1]],
    # Scene, exchange, a flashback or piece of evidence, the verdict.
    "setting-exchange-evidence-verdict": [[300, 1], [300, 1, 1], [270, 1], [290, 1]],
    # Two scenes side by side, then what they mean together: a contrast.
    "contrast": [[320, 1, 1], [300, 1]],
    # Six equal beats: a sequence of events.
    "six-beats": [[270, 1, 1], [270, 1, 1], [270, 1, 1]],
    # A life: the call, two pairs of beats (high then low, fall then return), the mission it reached.
    "call-pairs-mission": [[280, 1], [330, 1, 1], [330, 1, 1], [300, 1]],
    # Two meals side by side, what was said about them, then the reckoning and a silent beat.
    "two-tables": [[380, 1, 1], [300, 1], [340, 3, 1]],
    # An echo: one story beside another, beat for beat, a narrow column and a wide one.
    "echo": [[260, 1, 2], [260, 1, 2], [260, 1, 2], [260, 1, 2]],
    # Days as columns, the night above the daylight, as the Hebrew day runs from sunset; a tally below.
    "day-by-day": [[260, 1, 1, 1], [260, 1, 1, 1], [110, 1]],
    # Three wide panels: before, turn, after.
    "three-acts": [[280, 1], [280, 1], [280, 1]],
}

MARGIN, GUTTER = 30, 14
# A comic's phone version (render_phone): one panel per row, on a page narrow enough that a panel
# drawn for a two-column row keeps its size, and its lettering stays readable, on a phone screen.
PHONE_W = 400

# A layout fault stops the build; build_comics.py --draft sets this False to render anyway and list
# the faults, so the author can see what to move.
STRICT = True
PROBLEMS = []


def problem(msg):
    if STRICT:
        raise SystemExit(msg)
    PROBLEMS.append(msg)


def panel_boxes(rows, top, gaps=None):
    """gaps: {row index: extra space above that row}, for column headers set over a later row."""
    boxes, y = [], top
    for r, row in enumerate(rows):
        y += (gaps or {}).get(r, 0)
        h, weights = row[0], row[1:]
        total = sum(weights)
        avail = W - 2 * MARGIN - GUTTER * (len(weights) - 1)
        x = MARGIN
        for wt in weights:
            pw = avail * wt / total
            boxes.append((x, y, pw, h))
            x += pw + GUTTER
        y += h + GUTTER
    return boxes, y - GUTTER


# --- assembly ------------------------------------------------------------------------------------

def _expand_cast(entries):
    """A cast entry with n > 1 is a crowd: spread from x to x2, poses cycled, robes varied."""
    out = []
    for e in entries:
        n = e.get("n", 1)
        if n == 1:
            out.append(e)
            continue
        poses = e.get("pose", "stand")
        poses = poses if isinstance(poses, list) else [poses]
        for i in range(n):
            m = dict(e)
            m["n"] = 1
            m["x"] = e["x"] + (e.get("x2", e["x"] + 0.3) - e["x"]) * i / (n - 1)
            m["pose"] = poses[i % len(poses)]
            m["tone"] = e.get("tone", 0) + i
            # Alternate depth so a crowd is not a row of cut-outs.
            m["dy"] = e.get("dy", 0) + (0 if i % 2 else 0.035)
            m["s"] = e.get("s", 1.0) * (1.0 if i % 2 else 0.94)
            m["id"] = e.get("id", e["who"]) if i == 0 else f'{e.get("id", e["who"])}{i + 1}'
            out.append(m)
    return out


def _sun(x, y, r, fill):
    rays = "".join(f'<path d="M{x + r * 1.25 * math.cos(a):.1f} {y + r * 1.25 * math.sin(a):.1f} '
                   f'L{x + r * 1.6 * math.cos(a):.1f} {y + r * 1.6 * math.sin(a):.1f}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>'
                   for a in [k * math.pi / 4 for k in range(8)])
    if fill == "part":
        body = (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{PAPER}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>'
                f'<path d="M{x} {y - r} A{r} {r} 0 0 1 {x} {y + r} Z" fill="{GOLD}"/>')
    else:
        body = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>'
    return rays + body


def _moon(x, y, r, style):
    if style == "dashed":
        return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{RED}" stroke-width="1.6" stroke-dasharray="4 3"/>'
                f'<text x="{x}" y="{y + 5}" font-size="14" text-anchor="middle" fill="{RED}" font-weight="bold">?</text>')
    fill = "#26304a" if style != "muted" else "#a9a3b8"
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>'
            f'<circle cx="{x + r * 0.45:.1f}" cy="{y - r * 0.2:.1f}" r="{r * 0.85:.1f}" fill="{CARD}"/>')


def draw_tally(i, box, p):
    """A counting strip: suns and moons in order, sunsets between the days, one label under each.
    A mark with style "dashed" is one the count needs and the text does not give. `below = true` sets
    the caption under the strip, for a phone, where there is no room beside it."""
    x, y, w, h = box
    marks = p["marks"]
    below = p.get("below")
    span = w - 28 if below else p.get("span", 0.64) * w
    strip = 104 if below else h
    out = [f'<g transform="translate({x:.1f} {y:.1f})">',
           f'<rect width="{w:.1f}" height="{h}" rx="4" fill="{CARD}" stroke="{INK}" stroke-width="2.6"/>']
    slots = [m for m in marks if not m.get("sunset")]
    step = span / len(slots)
    cx, cy = 14 + step / 2, strip * 0.42
    for m in marks:
        if m.get("sunset"):
            sx = cx - step / 2
            out.append(f'<path d="M{sx:.1f} 14 V{strip - 16:.1f}" stroke="{SEPIA}" stroke-width="1.4" stroke-dasharray="3 3"/>'
                       + text(sx, strip - 6, "sunset", 10, "middle", fill=SEPIA, italic=True))
            continue
        if m["icon"] == "sun":
            out.append(_sun(cx, cy, 11, m.get("fill", "full")))
        else:
            out.append(_moon(cx, cy, 11, m.get("style", "")))
        col = RED if m.get("style") == "dashed" else (MUTED if m.get("style") == "muted" else INK)
        for k, line in enumerate(m.get("label", "").split("\n")):
            out.append(text(cx, cy + 30 + k * 13, line, 11.5, "middle", "bold" if k == 0 else None, fill=col))
        cx += step
    if p.get("caption"):
        tx = 14 if below else 14 + span + 14
        rows, _ = fit(p["caption"], w - tx - 14, 13.5)
        ty = strip + 22 if below else h / 2 - (len(rows) - 1) * 8.5 + 4
        for r in rows:
            out.append(text(tx, ty, r, 13.5, weight="bold"))
            ty += 17
    if p.get("ref"):
        out.append(text(w - 12, h - 8, p["ref"], 11, "end", fill=MUTED, italic=True))
    out.append('</g>')
    return out


def _stage(w, h, p, key):
    """Everything inside a panel's frame that a camera can move: the scene, its props, the cast, the
    haze between far and near, focus lines, and the marks round a head. Drawn in stage coordinates,
    0..w by 0..h; draw_panel decides where the camera stands. Returns (svg, heads, faces)."""
    name = p.get("scene", "plain")
    kw = {"horizon": p["horizon"]} if name in HORIZON_SCENES and "horizon" in p else {}
    out = list(SCENES[name](w, h, p.get("sky", "day"), f"sky{key}", **kw))
    gy = h * GROUND_AT
    hzy = h * p.get("horizon", 0.5)
    base = h / 300 * 1.3
    heads, faces, drawn, tags, front, marks = {}, {}, [], [], [], []
    for pr in p.get("props", []):
        py = pr.get("y", (gy + 6) / h) * h
        ps = base * pr.get("s", 1.0)
        if pr["what"] == "hull":
            svg = prop_hull(pr["x"] * w, py, ps, (pr["x2"] - pr["x"]) * w)
        else:
            # n > 1 spreads a counted row from x to x2: twelve baskets are drawn as twelve.
            n = pr.get("n", 1)
            xs = [pr["x"] + (pr.get("x2", pr["x"]) - pr["x"]) * k / max(1, n - 1) for k in range(n)]
            svg = "".join(PROPS[pr["what"]](xx * w, py, ps) for xx in xs)
            if pr.get("face") == "left":
                svg = "".join(f'<g transform="matrix(-1 0 0 1 {2 * xx * w:.1f} 0)">{PROPS[pr["what"]](xx * w, py, ps)}</g>' for xx in xs)
        if pr.get("front"):
            front.append((py - 0.5, svg))
        else:
            # Things are drawn in order of the ground they stand on, so a hill would hide whoever stands on
            # its summit; `back` puts it behind everyone.
            drawn.append((-1 if pr.get("back") else py - 0.5, svg, False))
    for e in _expand_cast(p.get("cast", [])):
        fy = gy + 6 + (e.get("dy", 0)) * h
        fx = e["x"] * w
        fs = base * e.get("s", 1.0)
        depth = e.get("depth", 0)
        if depth:
            # Linear perspective: a figure deeper in the picture stands nearer the horizon and is
            # drawn smaller in proportion, so a crowd recedes to the line instead of floating.
            fy += (hzy - fy) * depth
            fs *= max(0.06, 1 - depth)
        face = -1 if e.get("face") == "left" else 1
        svg, head = figure(e["who"], fx, fy, fs, face, e.get("pose", "stand"), e.get("stance", "stand"),
                           e.get("holds"), e.get("tone", 0), e.get("eye"), e.get("beam", 1.0), e.get("bow", False))
        if e.get("look"):
            svg = recolour(svg, e["look"])
        drawn.append((fy, svg, depth >= 0.35))
        heads[e.get("id", e["who"])] = head
        faces[e.get("id", e["who"])] = face
        if e.get("in_cloud"):
            # Taken up in a cloud (Acts 1:9; Revelation 11:12): the cloud's top meets the waist, so the
            # figure shows from the waist up whatever its scale.
            cw = 150 * fs
            r = cw / (max(3, int(cw // 34)) * 1.55)
            front.append((fy, "".join(larkin_cloud(fx, fy - 42 * fs + 2.5 * r, cw, fill="#fbf7ee", stroke="#c9c2b0"))))
        # Lying down, the brow faces the sky, so the marks go above the head and clear of a tall hat.
        mx, my = (-12 * face * head[2], -14 * head[2]) if e.get("stance") == "lie" else (0, 0)
        for m in e.get("marks", []):
            marks.append(emanata(m, head[0] + mx, head[1] + my, head[2], face))
        if e.get("tag"):
            tags.append(text(fx, fy + 17, e["tag"].upper(), 11.5, "middle", "bold", spacing="1.2",
                             extra=f'stroke="{PAPER}" stroke-width="3.5" paint-order="stroke"'))
    if p.get("burst"):
        b = p["burst"] if isinstance(p["burst"], dict) else {"on": p["burst"]}
        hx, hy, hs = _head(heads, b["on"], key)
        out.append(focus_lines(hx, hy + 30 * hs, w, h, GOLD_EDGE if b.get("color") == "gold" else INK))
    items = sorted(drawn, key=lambda d: d[0])
    far = [svg for _, svg, deep in items if deep]
    if far or p.get("haze"):
        # Atmospheric perspective: a veil of the horizon's own colour between the far figures and the
        # near, thickest on the horizon line and gone by the foreground.
        lo, mid, hi = max(0.0, hzy / h - 0.18), hzy / h, min(1.0, (hzy + (gy - hzy) * 0.6) / h)
        out += far
        out.append(f'<defs><linearGradient id="haze{key}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{h}">'
                   f'<stop offset="{lo:.3f}" stop-color="{SKIES[p.get("sky", "day")][1]}" stop-opacity="0"/>'
                   f'<stop offset="{mid:.3f}" stop-color="{SKIES[p.get("sky", "day")][1]}" stop-opacity="0.55"/>'
                   f'<stop offset="{hi:.3f}" stop-color="{SKIES[p.get("sky", "day")][1]}" stop-opacity="0"/></linearGradient></defs>'
                   f'<rect width="{w:.1f}" height="{h}" fill="url(#haze{key})"/>')
        out += [svg for _, svg, deep in items if not deep]
    else:
        out += [svg for _, svg, _ in items]
    out += [svg for _, svg in front]
    out += marks
    out += tags
    return out, heads, faces


def _head(heads, who, where):
    if who not in heads:
        raise SystemExit(f"panel {where}: no cast member {who!r} to point the camera at; ids are {sorted(heads)}")
    return heads[who]


def _shot(p, heads):
    """Where a panel's camera stands, from `shot` (medium, close, extreme) or `camera` = {on, zoom, at}:
    the subject's head and shoulders, drawn larger and set at `at` in the frame. None for the normal
    framing."""
    if not p.get("camera") and not p.get("shot"):
        return None
    cam = p.get("camera", {})
    on = cam.get("on") or p.get("focus") or next(iter(heads))
    hx, hy, hs = _head(heads, on, p.get("ref", "?"))
    z = cam.get("zoom", SHOTS.get(p.get("shot"), 1.0))
    if on == "jesus" and z > SHOTS["medium"]:
        # Faces are blank by rule; a close shot of His would draw the eye to what the cast never shows.
        problem(f'{p.get("ref", "a panel")}: a close shot of Jesus; keep it to shot = "medium" (zoom {SHOTS["medium"]})')
    return hx, hy + 10 * hs, z, cam.get("at", [0.5, 0.5])


def _inset(i, w, h, p, heads):
    """A close-up set into the corner of a wide panel, ruled to the figure it enlarges: the reader sees
    where someone stands and, in the same glance, what it is doing to them. Returns (svg, its box in
    the panel as a bubble-placement obstacle (centre x, top y, width, height))."""
    ins = p["inset"]
    on = ins["on"]
    iw = ins.get("size", 0.36) * w
    ih = min(h * 0.62, iw * ins.get("aspect", 0.85))
    corner = ins.get("corner", "tr")
    ix = 12 if "l" in corner else w - iw - 12
    iy = 12 if "t" in corner else h - ih - 34
    cast = [dict(e, marks=e.get("marks", []) + ins.get("marks", [])) if e.get("id", e["who"]) == on else e
            for e in p.get("cast", [])]
    sub = dict(p, cast=cast, burst=ins.get("burst"))
    stage, sheads, _ = _stage(w, h, sub, f"{i}i")
    sx, sy, ss = _head(sheads, on, i + 1)
    z = ins.get("zoom", 2.2)
    tx, ty = _camera(sx, sy + 10 * ss, z, ins.get("at", [0.5, 0.5]), iw, ih, w, h)
    hx, hy, hs = heads[on]
    near_x = ix if hx < ix else ix + iw
    out = [f'<circle cx="{hx:.1f}" cy="{hy + 4 * hs:.1f}" r="{20 * hs:.1f}" fill="none" stroke="{PAPER}" stroke-width="4"/>',
           f'<circle cx="{hx:.1f}" cy="{hy + 4 * hs:.1f}" r="{20 * hs:.1f}" fill="none" stroke="{INK}" stroke-width="1.4"/>']
    for cy in (iy, iy + ih):
        out.append(f'<path d="M{hx:.1f} {hy + 4 * hs:.1f} L{near_x:.1f} {cy:.1f}" stroke="{PAPER}" stroke-width="3.5"/>'
                   f'<path d="M{hx:.1f} {hy + 4 * hs:.1f} L{near_x:.1f} {cy:.1f}" stroke="{INK}" stroke-width="1.1" stroke-dasharray="4 3"/>')
    out += [f'<defs><clipPath id="ins{i}"><rect width="{iw:.1f}" height="{ih:.1f}"/></clipPath></defs>',
            f'<g transform="translate({ix:.1f} {iy:.1f})">',
            f'<rect x="-4" y="-4" width="{iw + 8:.1f}" height="{ih + 8:.1f}" fill="{PAPER}"/>',
            f'<g clip-path="url(#ins{i})"><g transform="translate({tx:.1f} {ty:.1f}) scale({z:.3f})">']
    out += stage
    out.append('</g>')
    if ins.get("grade"):
        col, op = GRADES[ins["grade"]]
        out.append(f'<rect width="{iw:.1f}" height="{ih:.1f}" fill="{col}" opacity="{op}"/>')
    out += ['</g>', f'<rect width="{iw:.1f}" height="{ih:.1f}" fill="none" stroke="{INK}" stroke-width="2.6"/>', '</g>']
    return out, (ix + iw / 2, iy - 4, iw + 8, ih + 8)


def draw_gap(box, p):
    """A break in time between two rows: no frame, a dotted rule across the page and the span named
    on a ribbon ("A thousand years", Revelation 20:5, 7), so the reader feels the distance between
    two scenes the eye would otherwise read as adjacent."""
    x, y, w, h = box
    cy = y + h / 2
    label = p["text"].upper()
    bw = len(label) * 8.6 + 34
    # On a phone the reference has no room beside the ribbon, so it goes beneath it.
    below = bool(p.get("ref")) and w / 2 + bw / 2 + 18 + len(p["ref"]) * 6.3 + 12 > w
    cy -= 10 if below else 0
    out = [f'<path d="M{x:.1f} {cy:.1f} H{x + w:.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="2 7" stroke-linecap="round"/>']
    out += banner(x + w / 2, cy - 13, bw, label, fill=p.get("fill", INK), size=12.5)
    if below:
        out.append(text(x + w / 2, cy + 29, p["ref"], 12, "middle", fill=MUTED, italic=True))
    elif p.get("ref"):
        rw = len(p["ref"]) * 6.3 + 12
        rx = x + w / 2 + bw / 2 + 18
        out.append(f'<rect x="{rx:.1f}" y="{cy - 10:.1f}" width="{rw:.1f}" height="20" fill="{PAPER}"/>')
        out.append(text(rx + 6, cy + 4.5, p["ref"], 12, "start", fill=MUTED, italic=True))
    return out


def draw_thread(box, p):
    """A word thread: a strip under a row of panels naming the word they share, with a tick up to
    each. Mark 9:3 and Revelation 7:14 are the only two New Testament uses of λευκαίνω, and the
    thread shows the reader that the two panels above it are joined by the text, not by the artist."""
    x, y, w, h = box
    cy = y + h / 2
    out = []
    for f in p.get("at", []):
        tx = x + f * w
        out.append(f'<path d="M{tx:.1f} {y - 2:.1f} V{cy - 6:.1f}" stroke="{GOLD_EDGE}" stroke-width="2.2"/>'
                   f'<path d="M{tx - 5:.1f} {y + 5:.1f} L{tx:.1f} {y - 2:.1f} L{tx + 5:.1f} {y + 5:.1f}" fill="none" stroke="{GOLD_EDGE}" stroke-width="2.2"/>')
    if len(p.get("at", [])) > 1:
        xs = [x + f * w for f in p["at"]]
        out.append(f'<path d="M{min(xs):.1f} {cy - 6:.1f} H{max(xs):.1f}" stroke="{GOLD_EDGE}" stroke-width="2.2"/>')
    label = p["text"]
    bw = len(label) * 7.6 + 30
    if bw > w:
        problem(f"thread \"{label[:40]}…\" is wider than the page; shorten it to {int((w - 30) / 7.6)} characters")
    out.append(f'<rect x="{x + w / 2 - bw / 2:.1f}" y="{cy - 17:.1f}" width="{bw:.1f}" height="26" rx="13" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.4"/>')
    out.append(text(x + w / 2, cy + 1, label, 13, "middle", "bold"))
    return out


def draw_panel(i, box, p):
    if p.get("kind") == "thread":
        return draw_thread(box, p)
    if p.get("kind") == "gap":
        return draw_gap(box, p)
    if p.get("kind") == "tally":
        return draw_tally(i, box, p)
    x, y, w, h = box
    cid = f"pane{i}"
    flash = p.get("flashback", False)
    out = [f'<defs><clipPath id="{cid}"><rect x="0" y="0" width="{w:.1f}" height="{h}" rx="{18 if flash else 4}"/></clipPath></defs>',
           f'<g transform="translate({x:.1f} {y:.1f})">', f'<g clip-path="url(#{cid})">']
    base = h / 300 * 1.3
    stage, heads, faces = _stage(w, h, p, str(i))
    cam = _shot(p, heads)
    if cam:
        fx, fy, z, at = cam
        tx, ty = _camera(fx, fy, z, at, w, h, w, h)
        out += [f'<g transform="translate({tx:.1f} {ty:.1f}) scale({z:.3f})">'] + stage + ['</g>']
        heads = {k: (tx + hx * z, ty + hy * z, hs * z) for k, (hx, hy, hs) in heads.items()}
    else:
        out += stage
    if p.get("grade"):
        col, op = GRADES[p["grade"]]
        out.append(f'<rect width="{w:.1f}" height="{h}" fill="{col}" opacity="{op}"/>')
    if p.get("spotlight"):
        sp = p["spotlight"] if isinstance(p["spotlight"], dict) else {"on": p["spotlight"]}
        if "at" in sp:
            # A place rather than a figure: someone the panel does not draw, such as the man and his
            # wife hidden among the trees (Genesis 3:8).
            cx, cy = sp["at"][0] * w, sp["at"][1] * h
        else:
            hx, hy, hs = _head(heads, sp["on"], i)
            cx, cy = hx, hy + 34 * hs
        out.append(spotlight(cx, cy, w, h, i, sp.get("r", 0) * max(w, h) or None))
    inset = None
    if p.get("inset"):
        svg, inset = _inset(i, w, h, p, heads)
        out += svg

    if flash:
        out.append(f'<rect width="{w:.1f}" height="{h}" fill="{SEPIA}" opacity="0.16"/>')

    cap_h = 0
    if p.get("caption"):
        room = w - (20 if p.get("_no_number") else 44)
        c, cap_h = caption(p["caption"], 10, 10, min(room, p.get("caption_w", w * 0.62)), p.get("_caption", 14))
        out += c
    if p.get("aside"):
        # The aside hangs under the caption, so bubbles keep clear of both as one block.
        aw = min(w - 44, p.get("aside_w", w * 0.5))
        a, ah = caption(p["aside"], 10, 10 + cap_h + (4 if cap_h else 0), aw, 12.5, dashed=True)
        out += a
        cap_h += ah + (4 if cap_h else 0)
        p = dict(p, caption_w=max(p.get("caption_w", w * 0.62) if p.get("caption") else 0, aw))
    cap_right = 10 + min(w - (20 if p.get("_no_number") else 44), p.get("caption_w", w * 0.62)) if cap_h else -1
    cap_bottom = 10 + cap_h + 8 if cap_h else 8
    placed = [inset] if inset else []
    for b in p.get("say", []):
        style = b.get("style", "speech")
        if style == "fire":
            # Revelation 11:5: what comes from the witnesses' mouth is fire, so the jet is their bubble.
            sx, sy, ss = heads[b["by"]]
            if "to" in b:
                tx, ty, ts = heads[b["to"]]
                ty += 30 * ts
            else:
                tx, ty = b["at"][0] * w, b["at"][1] * h
            out.append(flame_jet(sx + 12 * ss * faces[b["by"]], sy + 4 * ss, tx, ty, ss))
            continue
        offstage = "from" in b
        # A voice with no figure in the panel (heaven, an angel) aims its tail at a place instead.
        hx, hy, hs = (b["from"][0] * w, b["from"][1] * h, base) if offstage else heads[b["by"]]
        bw = b.get("w", 200)
        pic = b.get("picture")
        _, bh = bubble(b["text"], 0, 0, bw, None, style, p.get("_letter", 14.5), pic)
        bh += 26 if style in ("memory", "thought") else 0
        bw = bubble_width(b["text"], bw, style, p.get("_letter", 14.5), pic)
        bx, by = b.get("at", [0.5, 0.1])[0] * w, b.get("at", [0.5, 0.1])[1] * h
        top_limit = lambda x_: cap_bottom if x_ - bw / 2 < cap_right else 8
        by = max(by, top_limit(bx))
        clear = hy - 26 * hs
        # A bubble over its own speaker's head hides who is talking: lift it clear, and if the
        # caption or the panel's top is in the way, set it beside the head, toward the panel's centre.
        # A bubble set wholly below the head (a close shot, where the head is high in the frame)
        # covers no face and stays where it was put.
        if not offstage and by + bh > clear and by < hy + 14 * hs and abs(bx - hx) < bw / 2 + 10:
            by = clear - bh
            if by < top_limit(bx):
                side = 1 if hx < w / 2 else -1
                bx = hx + side * (bw / 2 + 30 * hs)
                by = max(top_limit(bx), hy - bh / 2 - 14 * hs)
        where = f"panel {i + 1}: bubble for {b['by']}"
        if bx - bw / 2 < 4 or bx + bw / 2 > w - 4:
            problem(f"{where} runs past the panel edge; narrow it (w) or move its speaker")
        for (ox, oy, ow, oh) in placed:
            if abs(bx - ox) < (bw + ow) / 2 + 4 and by < oy + oh + 4 and oy < by + bh + 4:
                problem(f"{where} overlaps another bubble; move one (at) or narrow it (w)")
        placed.append((bx, by, bw, bh))
        inset = 13 if style in ("memory", "thought") else 0
        svg, _ = bubble(b["text"], bx, by + inset, bw - 2 * inset, (hx, hy - 6 * hs), style, p.get("_letter", 14.5), pic)
        out += svg

    badge_right = 0
    if p.get("badge"):
        # A count on the panel, in the panel's own terms: "NIGHT 1", "DAY 2 · ALL".
        b = p["badge"]
        tone = b.get("tone", "day")
        fill, ink, extra = {"night": ("#26304a", PAPER, ""), "day": (GOLD, INK, ""),
                            "muted": (PAPER, MUTED, ' stroke-dasharray="4 3"')}[tone]
        bw_ = b.get("w", len(b["text"]) * 7.4 + 18)
        out.append(f'<rect x="8" y="{h - 30:.1f}" width="{bw_:.1f}" height="22" rx="11" fill="{fill}" stroke="{INK}" stroke-width="1.2"{extra}/>')
        out.append(text(8 + bw_ / 2, h - 14.5, b["text"].upper(), 11.5, "middle", "bold", fill=ink, spacing="1"))
        badge_right = 8 + bw_
    ref = p.get("ref", "")
    if ref:
        tag = ref + (" · condensed" if any(b.get("source") == "condensed" for b in p.get("say", [])) else "")
        tw = len(tag) * 6.3 + 16
        lift = 24 if badge_right and w - tw - 6 < badge_right + 6 else 0
        out.append(f'<rect x="{w - tw - 6:.1f}" y="{h - 26 - lift:.1f}" width="{tw:.1f}" height="20" rx="3" fill="{PAPER}" opacity="0.92"/>')
        out.append(text(w - 14, h - 11.5 - lift, tag, 12, "end", fill=MUTED, italic=True))
    out.append('</g>')
    out.append(f'<rect x="0" y="0" width="{w:.1f}" height="{h}" rx="{18 if flash else 4}" fill="none" stroke="{INK}" stroke-width="2.6"/>')
    if flash:
        out.append(f'<rect x="4" y="4" width="{w - 8:.1f}" height="{h - 8}" rx="15" fill="none" stroke="{SEPIA}" stroke-width="1"/>')
    if not p.get("_no_number"):
        out.append(text(12 if not p.get("caption") else w - 14, h - 11 if not p.get("caption") else 24, str(p.get("_num", i + 1)),
                        12, "start" if not p.get("caption") else "end", "bold", fill=MUTED,
                        # A paper halo keeps the number readable on a dusk, night or storm sky.
                        extra=f'stroke="{PAPER}" stroke-width="3" paint-order="stroke"'))
    out.append('</g>')
    return out


def describe(comic):
    """The <desc>, and the alt text for the markdown embed: every panel, every word in it."""
    parts = [f'A one-minute comic in {sum(p.get("kind") not in ("gap", "thread") for p in comic["panel"])} panels.']
    num = 0
    if comic.get("headers"):
        hs = comic["headers"]
        names = ", ".join(hs[:-1]) + " and " + hs[-1] if len(hs) > 1 else hs[0]
        cols = ['', 'One column', 'Two columns', 'Three columns', 'Four columns'][len(hs)]
        if comic.get("header_row"):
            cols = f"After the first {['', '', 'two', 'three', 'four'][comic['header_row']] or 'row'}{' rows' if comic['header_row'] > 1 else ''}, " + cols.lower()
        parts.append(f"{cols} side by side: {names}, row for row.")
    for i, p in enumerate(comic["panel"]):
        if p.get("kind") == "thread":
            parts.append(f'A strip joins the panels above: {p["text"]}.')
            continue
        if p.get("kind") == "gap":
            parts.append(f'Then a break in time: {p["text"]}' + (f' ({p["ref"]}).' if p.get("ref") else "."))
            continue
        num += 1
        names = {}
        for e in _expand_cast(p.get("cast", [])):
            names[e.get("id", e["who"])] = e.get("name", SPEAKER_NAMES[e["who"]])
        bits = [f'Panel {num}' + (f' ({p["ref"]})' if p.get("ref") else "") +
                (", a flashback" if p.get("flashback") else "") + f': {p.get("shows", "")}'.rstrip(": ")]
        if p.get("caption"):
            bits.append(f'Caption: "{p["caption"]}"')
        for b in p.get("say", []):
            who = b.get("name") or names.get(b["by"], b["by"])
            who = who[0].upper() + who[1:]
            if b.get("style") == "fire":
                bits.append(f'Fire pours from the mouth of {who[0].lower() + who[1:]} toward {names.get(b.get("to"), "a foe")}')
            elif b.get("style") == "thought" and b.get("picture"):
                pic = b["picture"]
                bits.append(f'{who} pictures {pic.get("label", pic["what"])}' + (f', labelled "{pic["caption"]}"' if pic.get("caption") else "")
                            + (f', thinking: "{plain(b["text"])}"' if b.get("text") else ""))
            elif not b.get("text") and b.get("picture"):
                bits.append(f'{who}: a speech bubble with no words, holding {b["picture"]["n"]} {b["picture"].get("label", b["picture"]["what"])}')
            else:
                bits.append(f'{who} says: "{plain(b["text"])}"')
        if p.get("aside"):
            bits.append(f'Note: "{p["aside"]}"')
        if p.get("badge"):
            bits.append(f'{"Labelled" if p["badge"].get("label") else "Counted"}: {p["badge"]["text"]}')
        if p.get("kind") == "tally":
            bits.append("The count: " + ", ".join(m["label"].replace("\n", " ") for m in p["marks"] if not m.get("sunset")))
            if p.get("caption"):
                bits[-1] += f'. "{p["caption"]}"' 
        parts.append(" ".join(b if b.rstrip('"”’').endswith((".", "!", "?")) else b + "." for b in bits))
    if comic.get("point"):
        parts.append(f'The point: {comic["point"]}')
    return " ".join(parts)


DEFS = (f'<defs><radialGradient id="comic-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{GLOW}" stop-opacity="0.9"/>'
        f'<stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="comic-white" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffffff" stop-opacity="0.95"/>'
        '<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="comic-fire" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#f6b04a" stop-opacity="0.75"/>'
        '<stop offset="1" stop-color="#f6b04a" stop-opacity="0"/></radialGradient></defs>')


def credit(h):
    return text(W - 24, h - 22, "A one-minute comic · the-way.lewy.au", 11, "end", fill=MUTED, italic=True)


def phone_panel(p):
    """A panel with its [panel.phone] overrides laid over it. Entries in `cast`, `props` and `say` are
    matched by position and change only the keys they name, so a bubble's words are written once."""
    over = p.get("phone", {})
    out = dict(p, **{k: v for k, v in over.items() if k not in ("cast", "props", "say")})
    for key in ("cast", "props", "say"):
        for i, change in enumerate(over.get(key, [])):
            if {"text", "source", "by"} & change.keys():
                raise SystemExit(f"{key} {i + 1}: a phone override moves a bubble; its words stay as written")
            out[key] = [dict(e, **change) if j == i else e for j, e in enumerate(out[key])]
    return out


def title_fit(title):
    """(rows, type size, extra height) for a title inside the frame. On the phone page a long title
    shrinks a little, and one that would shrink too far to read breaks near its middle instead."""
    if W > PHONE_W:
        return [title], 26, 0
    room = lambda n: ((W - 60) / n - 2) / 0.74   # capitals run about 0.74 of the type size, spaced by 2
    if room(len(title)) >= 17:
        return [title], round(min(20, room(len(title))), 1), 0
    cut = min((m.start() for m in re.finditer(" ", title)), key=lambda i: abs(i - len(title) / 2))
    rows = [title[:cut], title[cut + 1:]]
    return rows, round(min(20, room(max(map(len, rows)))), 1), 24


def render_phone(comic):
    """The comic one panel per row at PHONE_W, each row as tall as its row in the wide layout. A
    comic asks for it with `phone = true`; `phone_layout` overrides the stacking. Panels drawn for a
    two-column row fit unchanged; a full-width panel's bubbles are placed for 660px, so it takes a
    taller row in `phone_layout` and a [panel.phone] table (phone_panel). `phone_order` lists the
    panels in the order a phone reads them, for a wide comic read down its columns; `phone_layout` is
    then in that order too."""
    global W
    layout = comic.get("layout", "setting-exchange-reveal")
    rows = LAYOUTS[layout] if isinstance(layout, str) else layout
    stacked = comic.get("phone_layout") or [[row[0], 1] for row in rows for _ in row[1:]]
    order = comic.get("phone_order") or range(1, len(comic["panel"]) + 1)
    if sorted(order) != list(range(1, len(comic["panel"]) + 1)):
        raise SystemExit("phone_order must name every panel once")
    wide = W
    W = larkin.W = PHONE_W
    try:
        # Column headers name columns, and stacked panels have none: a comic with headers gives each
        # panel its own caption in [panel.phone] instead.
        return render(dict(comic, headers=[], subheaders=[], header_row=0, layout=stacked,
                           panel=[phone_panel(comic["panel"][n - 1]) for n in order]))
    finally:
        W = larkin.W = wide


def render_share(comic):
    """The 1200 x 630 link preview (utils/comic_share.py): the panel `share` names, beside the title
    and subtitle. A full-width panel is drawn as its phone version, so it needs [panel.phone]."""
    layout = comic.get("layout", "setting-exchange-reveal")
    rows = LAYOUTS[layout] if isinstance(layout, str) else layout
    n = comic["share"]["panel"] - 1
    stacked = comic.get("phone_layout") or [[row[0], 1] for row in rows for _ in row[1:]]
    row = list(comic["phone_order"]).index(n + 1) if comic.get("phone_order") else n
    pw, ph = PHONE_W - 2 * MARGIN, stacked[row][0]
    k = min(570 / ph, 600 / pw)
    x0, right = 30, 1170
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" font-family="{larkin.SERIF}">',
           f'<rect width="1200" height="630" fill="{PAPER}"/>', DEFS,
           f'<g transform="translate({x0} {(630 - ph * k) / 2:.1f}) scale({k:.4f})">']
    out += draw_panel(0, (0, 0, pw, ph), dict(phone_panel(comic["panel"][n]), _no_number=True, _num=n + 1,
                                              _letter=14.5, _caption=14))
    out.append("</g>")
    left = x0 + pw * k + 30
    cx, room = (left + right) / 2, right - left
    title = fit(comic["title"].upper(), room * 0.8, 54)[0]
    sub = fit(comic.get("subtitle", ""), room, 31)[0]
    y = 335 - (len(title) * 62 + 34 + len(sub) * 42) / 2
    # Capitals run about 0.74 of the type size plus the spacing, so a long word shrinks the title to fit.
    size = round(min(54, (room / max(map(len, title)) - 3) / 0.74), 1)
    for r in title:
        out.append(text(cx, y, r, size, "middle", "bold", spacing="3"))
        y += 62
    out += [f'<path d="M{cx - 150} {y - 24} H{cx + 150}" stroke="{INK}" stroke-width="1.5"/>',
            f'<circle cx="{cx}" cy="{y - 24}" r="5" fill="{INK}"/>']
    y += 34
    for r in sub:
        out.append(text(cx, y, r, 31, "middle", fill=MUTED, italic=True))
        y += 42
    out += [text(cx, 590, "the-way.lewy.au", 24, "middle", "bold", fill=RED), "</svg>"]
    return with_statue("\n".join(out))


def render(comic):
    layout = comic.get("layout", "setting-exchange-reveal")
    rows = LAYOUTS[layout] if isinstance(layout, str) else layout
    headers = comic.get("headers", [])
    subheaders = comic.get("subheaders", [])
    # header_row: the row the column headers stand over. 0 is the first; a later one (a setting panel
    # across the page, then the columns) gets the headers' space above it instead of at the top.
    header_row = comic.get("header_row", 0)
    head_space = (40 if headers else 0) + (16 if subheaders else 0)
    title_rows, title_size, title_space = title_fit(comic["title"])
    boxes, bottom = panel_boxes(rows, 108 + title_space + (head_space if header_row == 0 else 0),
                                {header_row: head_space} if header_row else None)
    header_boxes = boxes[sum(len(r) - 1 for r in rows[:header_row]):]
    if len(boxes) != len(comic["panel"]):
        raise SystemExit(f'{comic["slug"]}: layout has {len(boxes)} panels, file has {len(comic["panel"])}')

    # A numbered book stays whole at a line's end ("1 Corinthians", never "1" and then "Corinthians").
    point = re.sub(r"\b([123]) (?=[A-Z])", "\\1\u2060", comic.get("point", ""))
    point_rows = [r.replace("\u2060", " ") for r in fit(point, min(600, W - 100), 16)[0]] if point else []
    note = comic.get("note", "Each panel names its verses; “condensed” marks words shortened from the ESV.")
    # A long note wraps inside the frame instead of running past it; each extra line adds height.
    note_rows = fit(note, W - 120, 12)[0] or [note]
    h = int(bottom + 30 + (40 + 20 * len(point_rows) if point_rows else 0) + 56 + 16 * (len(note_rows) - 1))

    out = svg_open(h, comic["title"], describe(comic))
    out.append(DEFS)
    subtitle = comic.get("subtitle", "")
    # A long subtitle shrinks to stay inside the phone version's frame.
    if title_space:
        out.append(text(W / 2, 46, title_rows[0].upper(), title_size, "middle", "bold", spacing="2"))
    out += heading(title_rows[-1], subtitle, y=50 + title_space, size=title_size,
                   sub_size=min(15, round(2 * (W - 60) / max(len(subtitle), 1), 1)))
    # Column headers name what each column of panels is, when the columns run in parallel.
    for (bx, by_, bw_, _), label in zip(header_boxes, headers):
        out += banner(bx + bw_ / 2, by_ - 34 - (16 if subheaders else 0), min(bw_ - 40, len(label) * 9 + 20), label.upper(),
                      fill=SEPIA if label == headers[0] and comic.get("first_column_past") else INK, size=12)
    for (bx, by_, bw_, _), sub in zip(header_boxes, subheaders):
        out.append(text(bx + bw_ / 2, by_ - 6, sub, 11.5, "middle", fill=MUTED, italic=True))
    num = 0
    for i, (box, p) in enumerate(zip(boxes, comic["panel"])):
        num += p.get("kind") not in ("gap", "thread")
        # numbers = false: the columns or headers already give the reading order.
        # lettering: a bubble's type size, captions half a point smaller; a comic for young readers
        # sets it larger.
        letter = comic.get("lettering", 14.5)
        out += draw_panel(i, box, dict(p, _no_number=not comic.get("numbers", True), _num=num,
                                       _letter=letter, _caption=letter - 0.5 if "lettering" in comic else 14))

    y = bottom + 30
    if point_rows:
        out += banner(W / 2, y, 160, "THE POINT", fill=RED)
        y += 52
        for r in point_rows:
            out.append(text(W / 2, y, r, 16, "middle", "bold"))
            y += 20
    for k, r in enumerate(note_rows):
        out.append(text(W / 2, h - 40 - 16 * (len(note_rows) - 1 - k), r, 12, "middle", fill=MUTED, italic=True))
    out.append(credit(h))
    out.append('</svg>')
    return with_statue("\n".join(out))


def cast_sheet():
    """A model sheet: every cast member in every pose, for picking names when writing a comic."""
    poses = list(POSES)
    who = list(CAST)
    col, row = 52, 150
    h = 150 + row * len(who) + 60
    out = svg_open(h, "Comic cast", "Model sheet: every cast member of the one-minute comic in every pose.")
    out.append(DEFS)
    out += heading("The cast", "who = rows · pose = columns · utils/lib/comic.py")
    for j, pz in enumerate(poses):
        out.append(text(84 + j * col, 124, pz, 11, "middle", fill=MUTED))
    for i, wname in enumerate(who):
        y = 150 + row * i + 118
        label = f'{wname} — reserved: {CAST[wname]["name"]}' if wname in FIGURES else wname
        out.append(text(24, y - 112, label, 13, weight="bold"))
        for j, pz in enumerate(poses):
            hold = "stone" if pz in ("raise", "hold") else ("staff" if pz == "grope" else None)
            svg, _ = figure(wname, 84 + j * col, y, 0.9, 1, pz, "kneel" if pz == "praise" and wname == "healed" else "stand", hold)
            out.append(svg)
    out.append(credit(h))
    out.append('</svg>')
    return "\n".join(out)


def emphasis_sheet():
    """A model sheet of the emphasis tools: one panel per technique, with the TOML that draws it as
    the caption, for choosing by eye when writing a comic."""
    crowd = lambda depth, n, look=None, x=0.18, x2=0.96, tone=0: dict(who="man" if n % 2 else "woman", x=x, x2=x2, n=n, depth=depth,
                                                                     tone=tone, **({"look": look} if look else {}))
    comic = {
        "slug": "emphasis", "title": "Emphasis", "subtitle": "the camera, depth, light and marks · utils/lib/comic.py",
        "layout": [[270, 1, 1], [270, 1, 1], [270, 1, 1]],
        "note": "Each caption is the TOML key that draws its panel. See .claude/skills/one-minute-comic/SKILL.md, section 3a.",
        "panel": [
            {"scene": "hills", "shot": "close", "caption": 'shot = "close"  (medium, close, extreme)', "caption_w": 280,
             "cast": [{"who": "man", "x": 0.5, "face": "right", "pose": "heart", "marks": ["tears"]}],
             "say": [{"by": "man", "text": "A *close* shot for the line a face would carry.", "at": [0.74, 0.62], "w": 120}]},
            {"scene": "plain", "sky": "dusk", "caption": 'inset = { on = "...", zoom = 2.4, marks = [...] }', "caption_w": 270,
             "inset": {"on": "alone", "zoom": 2.4, "corner": "br", "size": 0.4, "marks": ["sigh"]},
             "cast": [{"who": "woman", "id": "alone", "x": 0.2, "face": "right"},
                      {"who": "man", "x": 0.42, "x2": 0.62, "n": 3, "face": "left", "pose": ["point", "stand", "point"]}]},
            {"scene": "vista", "horizon": 0.42, "caption": "horizon = 0.42, depth = 0..1 (haze is automatic)", "caption_w": 290,
             "cast": [crowd(0.85, 13), crowd(0.7, 11, tone=1), crowd(0.5, 8, tone=2), crowd(0.25, 5, x=0.3, x2=0.9, tone=3),
                      {"who": "man", "x": 0.1, "s": 1.5, "dy": 0.1, "look": "silhouette"}]},
            {"scene": "room", "spotlight": "one", "caption": 'spotlight = "..."', "caption_w": 160,
             "cast": [{"who": "man", "x": 0.18, "face": "right", "tone": 1}, {"who": "woman", "id": "one", "x": 0.5, "face": "right", "pose": "praise"},
                      {"who": "man", "x": 0.82, "face": "left", "tone": 3}]},
            {"scene": "hills", "sky": "dawn", "burst": {"on": "one", "color": "gold"}, "grade": "warm",
             "caption": 'burst = { on = "...", color = "gold" }, grade = "warm"', "caption_w": 290,
             "cast": [{"who": "man", "id": "one", "x": 0.5, "face": "right", "pose": "open"}]},
            {"scene": "street", "sky": "winter", "grade": "cold", "caption": 'look = "cold" | "warm" | "faded", grade = "cold"', "caption_w": 300,
             "cast": [{"who": "woman", "x": 0.22, "face": "right", "look": "warm", "marks": ["warm"]},
                      {"who": "man", "x": 0.55, "face": "right", "look": "cold", "marks": ["cold"]},
                      {"who": "man", "x": 0.82, "face": "right", "look": "faded", "tone": 2, "stance": "walk"}]},
        ],
    }
    return render(comic)
