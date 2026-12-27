import re


def field(data, name, limit=2500, required=True):
    raw = data.get(name, "")
    if not isinstance(raw, str) or len(raw) > limit or "\x00" in raw:
        raise ValueError(f"Use text up to {limit} characters for {name}.")
    if required and not raw.strip():
        raise ValueError(f"Enter {name}.")
    return raw.strip()


SKILL_NAMES = (
    ("javascript", "js"),
    ("typescript", "ts"),
    ("node.js", "nodejs", "node js"),
    ("react", "react.js", "reactjs"),
    ("next.js", "nextjs"),
    ("postgresql", "postgres"),
    ("machine learning", "ml"),
    ("artificial intelligence", "ai"),
    ("natural language processing", "nlp"),
    ("scikit-learn", "sklearn"),
    ("power bi", "powerbi"),
    ("c#", "c sharp"),
    ("c++", "cpp"),
    ("amazon web services", "aws"),
    ("google cloud platform", "gcp"),
)
EQUIVALENTS = {name: group for group in SKILL_NAMES for name in group}


def jobs(data):
    text = " ".join(field(data, "description", 15000).lower().split())
    skills = list(
        dict.fromkeys(
            s.strip().lower()
            for s in re.split(r"[,\n;]", field(data, "skills", 1000))
            if s.strip()
        )
    )
    if not skills or len(skills) > 50 or max(map(len, skills)) > 60:
        raise ValueError("Enter up to 50 skills, separated by commas.")
    # Do not double-weight a skill if both its acronym and long name were entered.
    groups = {}
    for s in skills:
        groups.setdefault(EQUIVALENTS.get(s, (s,)), s)
    skills = list(groups.values())
    evidence = {}
    for group, skill in groups.items():
        for term in dict.fromkeys([skill, *group]):
            pattern = re.escape(term).replace(r"\ ", r"[\s-]+")
            if term == "c":
                pattern += r"(?![\s-]+(?:sharp\b|plus[\s-]+plus\b|[+#]))"
            match = re.search(r"(?<![\w+#])" + pattern + r"(?![\w+#])", text)
            if match:
                evidence[skill] = match.group()
                break
    matched = list(evidence)
    facts = []
    for label, pattern in [
        (
            "Entry-level wording",
            r"\b(?:entry[ -]level|intern(?:ship)?|trainee|freshers?|graduate)\b",
        ),
        (
            "Senior wording",
            r"\b(?:senior|principal|lead|director|manager|staff|architect)\b",
        ),
        ("Unpaid wording", r"\bunpaid\b"),
        ("Remote wording", r"\bremote\b"),
        ("Hybrid wording", r"\bhybrid\b"),
    ]:
        if re.search(pattern, text):
            facts.append(label)
    years = re.findall(r"\b\d{1,2}(?:\s*[-–]\s*\d{1,2})?\+?\s*(?:years?|yrs?)\b", text)
    return dict(
        matched=matched,
        evidence=evidence,
        missing=[s for s in skills if s not in matched],
        coverage=round(100 * len(matched) / len(skills)),
        signals=facts,
        experience=years[:4],
    )


WORKFLOWS = {"jobs": jobs}
