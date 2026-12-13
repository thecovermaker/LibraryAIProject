"""Answer questions from knowledge_base/faqs.md. Runs offline, no API key."""
import math
import re
from collections import Counter
from pathlib import Path

FAQ_PATH = Path(__file__).with_name("knowledge_base") / "faqs.md"

STOPWORDS = set(
    "a about an and are at be bmu bayelsa can do does for how i in is it me my of on "
    "or s the to university what when where who whom with you your".split()
)
SYNONYMS = {"vc": "vice chancellor", "dvc": "deputy vice chancellor",
            "apply": "admission", "exam": "past question", "time": "hours",
            "open": "opening", "help": "support"}


def load_faqs(path=FAQ_PATH):
    """Parse '## Topic', '- Question' and 'Answer: ...' lines."""
    faqs, topic, question = [], "", None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("## "):
            topic, question = line[3:], None
        elif line.startswith("- "):
            question = line[2:]
        elif line.startswith("Answer:") and question:
            faqs.append({"topic": topic, "question": question,
                         "answer": line[len("Answer:"):].strip()})
            question = None
    return faqs


def _words(text):
    words = []
    for word in re.findall(r"[a-z]+", text.lower()):
        for part in SYNONYMS.get(word, word).split():
            if part not in STOPWORDS:
                words.append(part[:-1] if len(part) > 3 and part.endswith("s") else part)
    return words


def search(query, faqs, min_score=0.3):
    """Return the best-matching FAQ, or None if nothing is close enough."""
    # "What is BMU?" is made only of stopwords, so try an exact match first.
    normal = lambda text: re.sub(r"[^a-z]", "", text.lower())
    for faq in faqs:
        if normal(query) == normal(faq["question"]):
            return faq

    docs = [Counter(_words(f"{f['topic']} {f['question']}")) for f in faqs]
    seen_in = Counter(word for doc in docs for word in doc)
    idf = lambda word: math.log((1 + len(docs)) / (1 + seen_in[word])) + 1

    def vector(counts):
        weights = {w: n * idf(w) for w, n in counts.items()}
        length = math.sqrt(sum(v * v for v in weights.values())) or 1
        return {w: v / length for w, v in weights.items()}

    asked = vector(Counter(_words(query)))
    scores = [sum(v * vector(doc).get(w, 0) for w, v in asked.items()) for doc in docs]
    best = max(range(len(faqs)), key=scores.__getitem__, default=None)
    return faqs[best] if best is not None and scores[best] >= min_score else None
