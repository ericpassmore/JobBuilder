"""Utilities for extracting and ranking keywords from job descriptions."""

import re
from collections import Counter, defaultdict
from typing import Any, DefaultDict, Dict, List, Tuple

SECTION_WEIGHTS = {
    "requirements": 1.6, "must have": 1.6, "you must": 1.6, "qualifications": 1.5,
    "responsibilities": 1.2, "what you'll do": 1.2,
    "preferred": 1.3, "nice to have": 1.25, "desirable": 1.25,
    "about you": 1.2, "skills": 1.5, "tech stack": 1.7
}

# Modifiers near a candidate (windowed) that change importance
POS_MODIFIERS = {
    r"\b(required|required experience|must|strong|proven)\b": 1.7,
    r"\b(preferred|nice to have|desirable|plus)\b": 1.35,
    r"\b(hands[-\s]?on|expert|advanced|deep|in[-\s]?depth)\b": 1.3,
}
NEG_MODIFIERS = {
    r"\b(not required|optional|basic familiarity|exposure)\b": 0.65,
}

# Very lightweight tech lexicon seeds (extend in your project)
KNOWN_TECHS = {
    # languages / runtimes
    "python","java","kotlin","swift","c","c++","c#","go","rust","typescript","javascript",
    # frameworks / libs
    "django","flask","spring","react","angular","vue","node.js","node","fastapi",
    "pandas","numpy",".net",".net core","azure","aws","gcp","kubernetes","docker",
    "postgres","postgresql","mysql","mongodb","redis","rabbitmq","kafka","spark",
    # tooling / devops
    "terraform","ansible","pulumi","gitlab","github actions","circleci","jenkins",
    # data/ml
    "pytorch","tensorflow","sklearn","snowflake","dbt",
    # security / cloud
    "iam","oidc","oauth2","sso","okta","vault","hashicorp vault","kms",
}

CERT_WORDS = {"aws certified","gcp professional","azure certification","cfa","cissp","ckad","cka","security+"}
SOFT_SKILLS = {"leadership","communication","collaboration","ownership","mentorship","stakeholder management"}
SOFT_PHRASE_HINTS = {
    "product-led",
    "product led",
    "customer-centric",
    "customer centric",
    "growth strategy",
    "growth mindset",
    "go-to-market",
    "stakeholder engagement",
    "influence without authority",
}
BORING_PREFIXES = {
    "bring",
    "bringing",
    "demonstrate",
    "demonstrated",
    "manage",
    "managing",
    "drive",
    "driving",
    "deliver",
    "delivering",
    "ensure",
    "ensuring",
    "support",
    "supporting",
    "work",
    "working",
    "collaborate",
    "collaborating",
    "partner",
    "partnering",
    "own",
    "owning",
    "build",
    "building",
    "create",
    "creating",
    "design",
    "designing",
    "develop",
    "developing",
    "lead",
    "leading",
    "help",
    "helping",
    "enable",
    "enabling",
    "provide",
    "providing",
    "mentor",
    "mentoring",
    "improve",
    "improving",
    "leverage",
    "leveraging",
}

STOPWORDS = set("""
a an and are as at be by for from has have in is it of on or that the to with your you we our this will
""".split())

CAMEL_OR_CODE = re.compile(r"\b([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+|\w+\.\w+)\b")  # CamelCase or dot.notation
VERSIONED = re.compile(r"\b([A-Za-z\.\+#\-]+)\s?(v?\d+(?:\.\d+){0,2})\b")        # e.g., React 18, Python 3.11

def _normalize(s: str) -> str:
    compact = re.sub(r"\s+", " ", s.strip())
    compact = compact.strip(".,;:()[]{}")
    return compact.lower()

def _split_sections(text: str) -> List[Tuple[str, str]]:
    # naive sectioning by headings / bullets; keep order
    parts = re.split(r"\n{2,}", text)
    out = []
    for p in parts:
        head = p.split("\n", 1)[0][:120].lower()
        out.append((head, p))
    return out

def _section_weight(heading: str) -> float:
    h = heading.lower()
    for key, w in SECTION_WEIGHTS.items():
        if key in h:
            return w
    return 1.0

def _sentences(block: str) -> List[str]:
    # minimal splitter
    return re.split(r"(?<=[\.\!\?])\s+|\n-\s+|\n•\s+|\n\*\s+", block)

def _candidates_from_sentence(sent: str) -> List[str]:
    # 1) explicit tech/code tokens (CamelCase, dot.notation)
    cand = set()
    for match in CAMEL_OR_CODE.finditer(sent):
        token = match.group(0)
        if token.upper() == token and len(token) <= 3:
            # skip tiny acronyms that will be filtered elsewhere
            continue
        cand.add(token)
    # 2) versioned tech: keep "Python 3.11" instead of "Python"
    for m in VERSIONED.finditer(sent):
        cand.add(m.group(0))
    # 3) nouny multiword candidates: keep 1-4 word phrases without stopwords
    tokens = re.findall(r"[A-Za-z0-9\.\+#\-]+", sent)
    lowered = [t.lower() for t in tokens]
    max_span = min(4, len(tokens))
    for n in range(1, max_span + 1):
        for i in range(0, len(tokens) - n + 1):
            phrase_tokens = tokens[i : i + n]
            phrase = " ".join(phrase_tokens).strip()
            lowered_tokens = lowered[i : i + n]
            pl = " ".join(lowered_tokens)
            if not phrase or pl in STOPWORDS or all(t in STOPWORDS for t in pl.split()):
                continue
            # heuristic: must contain at least one letter
            if not re.search(r"[A-Za-z]", phrase):
                continue
            # filter trivial shorties
            if len(pl) <= 2:
                continue
            if lowered_tokens[-1] in STOPWORDS:
                continue
            if lowered_tokens[0] in STOPWORDS:
                continue
            if n >= 4:
                has_title_case = any(tok and tok[0].isupper() for tok in phrase_tokens)
                has_hyphen = "-" in phrase or "/" in phrase
                if not (has_title_case or has_hyphen):
                    continue
            cand.add(phrase)
    return list(cand)

def _type_for(term: str) -> str:
    lowered = term.lower().strip()
    normalized = lowered.replace("+", "plus")
    if normalized in KNOWN_TECHS or any(normalized == t for t in KNOWN_TECHS):
        return "tech"
    token_candidates = [tok for tok in re.split(r"[\/,\s\-]+", normalized) if tok]
    token_set = set(token_candidates)
    token_set.update(tok.rstrip(".") for tok in token_candidates if tok.rstrip("."))
    if token_set & KNOWN_TECHS:
        return "tech"
    if any(cw in normalized for cw in CERT_WORDS):
        return "cert"
    if any(s in normalized for s in SOFT_SKILLS) or any(hint in normalized for hint in SOFT_PHRASE_HINTS):
        return "soft"
    # weak signal: looks like library/runtime
    if re.search(
        r"(api|apis|sdk|framework|platform|service|pipeline|kubernetes|docker|cloud|observability|data)",
        normalized,
    ):
        return "tech"
    if {"strategy", "product", "growth"} & token_set:
        return "soft"
    return "other"

def _modifier_multiplier(sent: str) -> float:
    s = sent.lower()
    mult = 1.0
    for pat, w in POS_MODIFIERS.items():
        if re.search(pat, s):
            mult *= w
    for pat, w in NEG_MODIFIERS.items():
        if re.search(pat, s):
            mult *= w
    return mult

def _canonicalize_candidate(norm: str) -> tuple[str, List[str]]:
    """Return canonical token string and token list for a normalized candidate."""
    canon = norm.replace(".js", "").replace("+", "plus")
    tokens = canon.split()
    while tokens and tokens[0] in STOPWORDS:
        tokens.pop(0)
    while tokens and tokens[-1] in STOPWORDS:
        tokens.pop()
    while tokens and tokens[0] in BORING_PREFIXES:
        tokens.pop(0)
    tokens = [tok for tok in tokens if tok not in STOPWORDS]
    canon = " ".join(tokens)
    return canon, tokens


def extract_keywords_pro(text: str, max_keywords: int = 15) -> List[Dict[str, Any]]:
    """
    Return a ranked list of keyword dictionaries.

    Each entry includes keys: 'term', 'score', 'type', 'evidence', and 'variants'.
    """
    sections = _split_sections(text)
    scores: DefaultDict[str, float] = defaultdict(float)
    evidence = defaultdict(list)
    variants = defaultdict(set)
    base_freq = Counter()

    for heading, block in sections:
        sec_w = _section_weight(heading)
        for sent in _sentences(block):
            if not sent.strip():
                continue
            mod_w = _modifier_multiplier(sent)
            cands = _candidates_from_sentence(sent)
            for c in cands:
                norm = _normalize(c)
                if norm in STOPWORDS or len(norm) < 3:
                    continue
                # collapse redundant variants like "Node" vs "Node.js"
                canon, canon_tokens = _canonicalize_candidate(norm)
                if not canon:
                    continue
                # bump versioned tokens a little
                ver_bonus = 1.15 if VERSIONED.search(c) else 1.0
                # presence in KNOWN_TECHS gets a tech prior
                token_hits = {tok.strip(".") for tok in canon_tokens}
                tech_prior = 1.0
                if canon in KNOWN_TECHS or norm in KNOWN_TECHS or token_hits & KNOWN_TECHS:
                    tech_prior = 1.45
                w = 1.0 * sec_w * mod_w * ver_bonus * tech_prior
                scores[canon] += w
                base_freq[canon] += 1
                evidence[canon].append({"section": heading[:80], "sentence": sent.strip()[:280]})
                variants[canon].add(c)

    # small tf-ish boost for repeated appearance
    for k, freq in base_freq.items():
        scores[k] *= (1.0 + min(0.5, (freq - 1) * 0.08))

    # diversity: prefer multiword/techish strings
    def rerank_key(item):
        canon, sc = item
        token_count = canon.count(" ") + 1 if canon else 1
        multi = 1.12 if token_count > 1 else 1.0
        extra = 1.05 if token_count >= 3 else 1.0
        dot = 1.05 if "." in canon else 1.0
        camel = 1.05 if re.search(r"[A-Z][a-z0-9]+[A-Z]", "".join(variants[canon])) else 1.0
        return sc * multi * extra * dot * camel

    ranked = sorted(scores.items(), key=rerank_key, reverse=True)

    out = []
    seen_surface = set()
    seen_token_sets: List[set[str]] = []
    for canon, score in ranked:
        # choose the “best” surface form (keep versioned or longer variant)
        def _variant_key(value: str) -> tuple:
            stripped = value.strip()
            lowered = stripped.lower()
            tokens = lowered.split()
            first_token = tokens[0] if tokens else ""
            same_as_canon = 0 if _normalize(stripped) == canon else 1
            boring_penalty = 1 if first_token in BORING_PREFIXES else 0
            punct_penalty = 1 if stripped.endswith((".", ";", ":", ",")) else 0
            version_bonus = 0 if VERSIONED.search(stripped) else 1
            length_penalty = -len(stripped)
            return (same_as_canon, boring_penalty, punct_penalty, version_bonus, length_penalty)

        surface_raw = sorted(variants[canon], key=_variant_key)[0].strip()
        surface = surface_raw.rstrip(".;:,")
        # de-duplicate visually similar variants downstream
        normalized_surface = _normalize(surface)
        token_set = set(normalized_surface.split())
        if any(token_set <= existing for existing in seen_token_sets):
            continue
        seen_surface.add(normalized_surface)
        seen_token_sets.append(token_set)
        out.append({
            "term": surface,
            "score": round(float(score), 4),
            "type": _type_for(surface),
            "evidence": evidence[canon][:3],  # keep it small for console; you can expand if needed
            "variants": sorted(list(variants[canon]))[:4],
        })
        if len(out) >= max_keywords:
            break
    return out
