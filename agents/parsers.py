import re


def clean(md):
    return (md or "").replace("\r", "")


def code_after(md, label_regex):
    """Return the text of the first ``` block that follows a label (e.g. 'ElevenLabs 3A')."""
    m = re.search(
        label_regex + r"[^\n]*\n+[ \t]*```[a-zA-Z]*[ \t]*\n(.*?)```",
        clean(md),
        re.S | re.I,
    )
    return m.group(1).strip() if m else ""


def elevenlabs_blocks(md):
    """[(label, dialogue)] e.g. [('1A', '...'), ('1B', '...')]"""
    out = []
    pattern = r"ElevenLabs\s+(\d+[AB])\b[^\n]*\n+[ \t]*```[a-zA-Z]*[ \t]*\n(.*?)```"
    for m in re.finditer(pattern, clean(md), re.S | re.I):
        text = m.group(2).strip()
        if text:
            out.append((m.group(1).upper(), text))
    return out


_TIMESTAMP = re.compile(
    r"^[\s\-\*\u2022]*[\[\(]?\s*\d+\s*[-\u2010\u2011\u2012\u2013\u2014\u2212]\s*\d+\s*(?:s|sec|seconds)?\s*[\]\)]?"
    r"\s*(?:[A-Za-z ]{0,20})?[:\uff1a\-\u2013\u2014]?\s*"
)


def short_script_lines(md):
    """Clean spoken lines of the Short script (no timestamps / labels / quotes)."""
    t = clean(md)
    start = re.search(r"SHORT VIDEO SCRIPT", t, re.I)
    if not start:
        return []
    section = t[start.end():]
    section = section.split("\n", 1)[1] if "\n" in section else ""
    end = re.search(r"SHORT VIDEO VISUAL", section, re.I)
    if end:
        section = section[:end.start()]

    block = re.search(r"```[a-zA-Z]*[ \t]*\n(.*?)```", section, re.S)
    raw = block.group(1) if block else section

    lines = []
    for line in raw.splitlines():
        s = _TIMESTAMP.sub("", line).strip()
        s = s.strip("\"'\u201c\u201d\u2018\u2019").strip()
        s = re.sub(r"^\*+|\*+$", "", s).strip()
        if not s or s.startswith("#") or s.startswith("---"):
            continue
        lines.append(s)
    return lines


def count_short_clips(md):
    return len(re.findall(r"Vertical\s+9:16", clean(md)))
