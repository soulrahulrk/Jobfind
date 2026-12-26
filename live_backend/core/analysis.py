import re


def field(data, name, limit=2500, required=True):
    raw = data.get(name, "")
    if not isinstance(raw, str) or len(raw) > limit or "\x00" in raw:
        raise ValueError(f"Use text up to {limit} characters for {name}.")
    if required and not raw.strip():
        raise ValueError(f"Enter {name}.")
    return raw.strip()


def jobs(data):
    text = field(data, "description", 15000).lower()
    skills = list(
        dict.fromkeys(
            s.strip().lower()
            for s in re.split(r"[,\n;]", field(data, "skills", 1000))
            if s.strip()
        )
    )
    if not skills or len(skills) > 50 or max(map(len, skills)) > 60:
        raise ValueError("Enter up to 50 skills, separated by commas.")
    matched = [
        s for s in skills if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", text)
    ]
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
        missing=[s for s in skills if s not in matched],
        coverage=round(100 * len(matched) / len(skills)),
        signals=facts,
        experience=years[:4],
    )


WORKFLOWS = {"jobs": jobs}
