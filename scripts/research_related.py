"""Match papers by mathematical phrases. No citation or endorsement is inferred."""
from collections import Counter, defaultdict
import re

STOP = frozenset("""
a about after all also among an and another any are article authors based between both but by
case certain class classes conditions conjecture construction describes each example examples
explicit first for from general give gives how if inequalities inequality into its new note of
on one only over paper problem problems proof prove proves result results review second show
shows some study such than that the theorem these this three through to two under using via
when where which with without all beyond can cannot its large many new not other some
there their them they given give generalized certain infinitely any only general less more
over open optimal sharp general approach application applications bounds property properties
another different various improved sufficient necessary number several using use their was
""".split())


def features(record):
    # Match whole phrases, preserving word order and excluding pairs across stop words.
    terms = set()
    for field in ["title", "summary"]:
        words = re.findall(r"[^\W\d_]+", record.get(field, "").casefold())
        last = ""
        for word in words:
            if word in STOP or len(word) < 3:
                last = ""
                continue
            word = word[:-1] if len(word) > 5 and word.endswith("s") and not word.endswith(("ss", "is", "us")) else word
            terms.add(word)
            if last:
                terms.add(last + " " + word)
            last = word
    return terms


def related(items):
    pool = {row["slug"]: row for row in items if row.get("doi") and row.get("summary_kind") == "editorial"}
    terms = {slug: features(row) for slug, row in pool.items()}
    titles = {slug: features({"title": row["title"]}) for slug, row in pool.items()}
    postings = defaultdict(list)
    for slug, keywords in terms.items():
        for word in keywords:
            postings[word].append(slug)
    def qualified(left, right):
        shared = terms[left] & terms[right]
        anchored = shared & (titles[left] | titles[right])
        if any(" " in word for word in anchored):
            return True
        return any(len(postings[word]) <= 16 for word in titles[left] & titles[right]) and len(shared) >= 4

    links = {}
    for slug, keywords in terms.items():
        scores = Counter()
        for word in keywords:
            freq = len(postings[word])
            if not 2 <= freq <= 85:
                continue
            weight = 11 if " " in word else 5 if freq <= 9 else 3 if freq <= 30 else 1
            for match in postings[word]:
                if match != slug:
                    scores[match] += weight
        ranked = sorted(((score + int(pool[key]["topic"] == pool[slug]["topic"]), key)
                         for key, score in scores.items() if score >= 9 and qualified(slug, key)),
                        key=lambda pair: (-pair[0], pair[1]))
        if ranked:
            links[slug] = [{field: pool[key][field] for field in ("slug", "title", "organization")}
                           for _, key in ranked[:3]]
    return links
