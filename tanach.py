"""Read the Westminster Leningrad Codex XML (Open Scriptures, morphhb)."""
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
MAQAF = "\u05be"

# Tanach order: Torah, Neviim, Kesuvim.
BOOKS = """Gen Exod Lev Num Deut Josh Judg 1Sam 2Sam 1Kgs 2Kgs Isa Jer Ezek
Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Ps Prov Job Song Ruth
Lam Eccl Esth Dan Ezra Neh 1Chr 2Chr""".split()


def _word_text(w):
    # "/" marks prefixes in this source. It is not part of the text.
    return "".join(w.itertext()).replace("/", "")


def verses(data_dir):
    """Yield (book, chapter, verse, words).

    words is a list of [text, joiner]; joiner is what follows the word,
    either a maqaf or a space. Only direct <w> children are read, so the
    qere (nested inside <note>) is skipped and the ketiv is what we index.
    """
    for book in BOOKS:
        root = ET.parse(Path(data_dir) / f"{book}.xml").getroot()
        for verse in root.iter(f"{NS}verse"):
            _, chapter, number = verse.get("osisID").split(".")
            words = []
            for el in verse:
                if el.tag == f"{NS}w":
                    words.append([_word_text(el), " "])
                elif el.tag == f"{NS}seg" and el.get("type") == "x-maqqef":
                    words[-1][1] = MAQAF
            yield book, int(chapter), int(number), words


def join(words):
    """Rebuild the text of a run of words, keeping maqafs between them."""
    return "".join(t + j for t, j in words[:-1]) + words[-1][0]
