"""Turn English spelling into likely Hebrew spellings (sound, not meaning)."""
import re

# Common names whose usual spelling cannot be guessed from the sound.
KNOWN = {name: spelling.split("/") for name, spelling in (
    pair.split(":") for pair in """
avraham:אברהם abraham:אברהם yitzchak:יצחק yitzchok:יצחק isaac:יצחק
yaakov:יעקב yakov:יעקב jacob:יעקב sarah:שרה sara:שרה rivka:רבקה rebecca:רבקה
rachel:רחל leah:לאה moshe:משה moses:משה aharon:אהרן aaron:אהרן david:דוד/דויד
dovid:דוד/דויד shlomo:שלמה solomon:שלמה yosef:יוסף joseph:יוסף yehuda:יהודה
judah:יהודה binyamin:בנימין benjamin:בנימין reuven:ראובן shimon:שמעון
levi:לוי halevi:הלוי cohen:כהן kohen:כהן hakohen:הכהן eliyahu:אליהו
elijah:אליהו yehoshua:יהושע joshua:יהושע shmuel:שמואל samuel:שמואל
chaim:חיים chayim:חיים chana:חנה hannah:חנה miriam:מרים esther:אסתר
ester:אסתר devorah:דבורה deborah:דבורה ruth:רות naomi:נעמי tzvi:צבי
zvi:צבי tzvia:צביה zev:זאב zeev:זאב dov:דוב aryeh:אריה leib:לייב ben:בן
bat:בת bas:בת menachem:מנחם mendel:מענדל yisrael:ישראל israel:ישראל
meir:מאיר noach:נח noah:נח daniel:דניאל michael:מיכאל rafael:רפאל
gavriel:גבריאל yaffa:יפה shira:שירה tamar:תמר avigail:אביגיל
abigail:אביגיל elisheva:אלישבע batsheva:בתשבע bracha:ברכה gittel:גיטל
feiga:פייגא hershel:הרשל/הערשל yehudah:יהודה shalom:שלום
katz:כץ levy:לוי
""".split())}

FINALS = {"כ": "ך", "מ": "ם", "נ": "ן", "פ": "ף", "צ": "ץ"}

# Each option is (letters, cost). Lower cost means more likely.
CONSONANTS = {
    "tch": [("טש", 0), ("טש", 0)], "sch": [("ש", 0)], "kh": [("כ", 0), ("ח", .5)],
    "ch": [("ח", 0), ("כ", .3)], "sh": [("ש", 0)], "tz": [("צ", 0)],
    "ts": [("צ", 0)], "th": [("ת", 0)], "ph": [("פ", 0)],
    "ck": [("ק", 0), ("כ", .4)], "b": [("ב", 0)], "d": [("ד", 0)],
    "f": [("פ", 0)], "g": [("ג", 0)], "h": [("ה", 0), ("ח", .6)],
    "j": [("ג'", 0), ("י", .8)], "k": [("ק", 0), ("כ", .2)], "l": [("ל", 0)],
    "m": [("מ", 0)], "n": [("נ", 0)], "p": [("פ", 0)], "q": [("ק", 0)],
    "r": [("ר", 0)], "s": [("ס", 0), ("ש", .6)], "t": [("ט", 0), ("ת", .3)],
    "v": [("ב", 0), ("ו", .3), ("וו", .5)], "w": [("וו", 0), ("ו", .3), ("ב", .5)],
    "x": [("קס", 0)], "z": [("ז", 0)], "y": [("י", 0)],
}
YIDDISH_CONSONANTS = {
    "k": [("ק", 0)], "t": [("ט", 0)], "v": [("וו", 0), ("ו", .6)],
    "w": [("וו", 0)], "ch": [("כ", 0), ("ח", .5)], "s": [("ס", 0)],
}
VOWELS = "ei ey ai ay oi oy ee ie oo ou au a e i o u".split()


def _vowel(v, start, end, yiddish):
    double = v in ("ei", "ey", "ai", "ay")
    if yiddish:
        if double:
            opts = [("יי", 0), ("י", .6)]
        elif v in ("oi", "oy"):
            opts = [("וי", 0)]
        elif v in ("oo", "ou", "u", "au"):
            opts = [("ו", 0)]
        elif v in ("ee", "ie", "i"):
            opts = [("י", 0)]
        elif v == "a":
            opts = [("א", 0), ("ע", .8)] if end else [("א", 0), ("", .7)]
        elif v == "e":
            opts = [("ע", 0), ("", .5)]
        else:
            opts = [("א", 0), ("ו", .4), ("וי", .9)]
        if start and v not in ("a", "e"):
            opts = [("א" + letters, cost) for letters, cost in opts]
        return opts
    if start:
        if double or v in ("i", "ee", "ie"):
            return [("אי", 0), ("עי", .7)]
        if v in ("o", "oo", "ou", "u", "au", "oi", "oy"):
            return [("או", 0), ("עו", .8)]
        return [("א", 0), ("ע", .5)]
    if double:
        return [("י", 0), ("יי", .4), ("אי", .9)]
    if v in ("oi", "oy"):
        return [("וי", 0)]
    if v in ("oo", "ou", "au"):
        return [("ו", 0)]
    if v in ("ee", "ie"):
        return [("י", 0)]
    if v == "a":
        return [("ה", 0), ("א", .5)] if end else [("", 0), ("א", .9)]
    if v == "e":
        return [("ה", 0), ("א", .7)] if end else [("", 0), ("י", .9), ("ע", 1)]
    if v == "i":
        return [("י", 0)] if end else [("י", 0), ("", .6)]
    if v == "o":
        return [("ו", 0), ("ה", .7)] if end else [("ו", 0), ("", .6)]
    return [("ו", 0), ("", .9)]


def _tokens(word):
    groups = sorted(set(CONSONANTS) | set(VOWELS) | {"c"}, key=len, reverse=True)
    word = re.sub(r"([b-df-hj-np-tv-z])\1", r"\1", word)   # tt -> t
    # "ah" at the end sounds like "a".
    word = re.sub(r"ah$", "a", word)
    word = re.sub(r"ce$", "s", word).replace("ea", "ee")
    return re.findall("|".join(groups), word)


def _finalize(spelling):
    if spelling and spelling[-1] in FINALS:
        return spelling[:-1] + FINALS[spelling[-1]]
    return spelling


def sound_out(word: str, yiddish: bool = False, keep: int = 40):
    """Return [(spelling, cost)] for one English word, cheapest first."""
    tokens = _tokens(re.sub(r"[^a-z]", "", word.lower()))
    beam = [("", 0.0)]
    for i, token in enumerate(tokens):
        start, end = i == 0, i == len(tokens) - 1
        if token in VOWELS:
            options = _vowel(token, start, end, yiddish)
        elif token == "c":
            soft = not end and tokens[i + 1][0] in "eiy"
            options = [("ס", 0), ("צ", .5)] if soft else [("ק", 0), ("כ", .3)]
        else:
            options = (yiddish and YIDDISH_CONSONANTS.get(token)) or CONSONANTS[token]
        grown = {}
        for text, cost in beam:
            for letters, extra in options:
                new = re.sub("ו{3,}", "וו", text + letters)
                grown[new] = min(cost + extra, grown.get(new, 99))
        beam = sorted(grown.items(), key=lambda x: x[1])[:keep]
    result = {}
    for text, cost in beam:
        if text:
            result.setdefault(_finalize(text), cost)
    return list(result.items())


def word_candidates(word: str, attested) -> list[dict]:
    """Ranked spellings for one word. attested(list) -> {spelling: count}."""
    clean = re.sub(r"[^a-z]", "", word.lower())
    found = {}
    for i, spelling in enumerate(KNOWN.get(clean, [])):
        found[spelling] = (-10 + i, "known name")
    plain, yiddish = sound_out(clean), sound_out(clean, yiddish=True)
    counts = attested([s.replace("'", "") for s, _ in plain + yiddish])
    for style, items, handicap in (("Hebrew style", plain, 0),
                                   ("Yiddish style", yiddish, .25)):
        for spelling, cost in items:
            # A spelling that is a real word in Tanach is more believable.
            score = cost + handicap - (.45 if counts.get(spelling) else 0)
            if spelling not in found or score < found[spelling][0]:
                found[spelling] = (score, style)
    ranked = sorted(found.items(), key=lambda x: x[1][0])
    return [{"hebrew": s, "score": score, "from": origin}
            for s, (score, origin) in ranked]


def phrase_candidates(text: str, attested, limit: int = 5) -> list[dict]:
    """Ranked spellings for up to 8 English words."""
    words = [w for w in re.split(r"[\s\-]+", text.strip()) if re.search("[A-Za-z]", w)]
    if not words or len(words) > 8:
        raise ValueError("give 1 to 8 English words")
    beam = [([], 0.0, [])]
    for word in words:
        options = word_candidates(word, attested)
        if not options:
            raise ValueError(f"cannot transliterate: {word}")
        base = options[0]["score"]
        beam = sorted(
            ((p + [o["hebrew"]], cost + o["score"] - base, src + [o["from"]])
             for p, cost, src in beam for o in options[:6]),
            key=lambda x: x[1])[:limit]
    return [{"hebrew": " ".join(p), "from": src} for p, _, src in beam]
