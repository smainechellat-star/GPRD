"""Conservative author-year matching between citations and extracted references."""
from __future__ import annotations
import re

def _norm(value):
    value=(value or "").lower().replace("&"," and ")
    return re.sub(r"[^a-z0-9]+", "", value)

def _surname_candidates(author_text):
    text=re.sub(r"\bet\s+al\.?", "", author_text or "", flags=re.I)
    pieces=re.split(r"\s+(?:and|&)\s+|\s*;\s*|\s*,\s*(?=[A-Z])", text, flags=re.I)
    names=[]
    for piece in pieces:
        words=re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ][\w'’.-]*",piece)
        if words: names.append(_norm(words[0]))
    return [x for x in names if len(x)>1]

def _entry_surnames(entry):
    raw=entry.get("authors") or ""
    # Strip initials after surname and split common multi-author separators.
    pieces=re.split(r"\s+(?:and|&)\s+|\s*;\s*",raw,flags=re.I)
    out=[]
    for p in pieces:
        p=p.strip(" ,.")
        if not p: continue
        if "," in p: surname=p.split(",",1)[0]
        else: surname=(re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ][\w'’.-]*",p) or [""])[0]
        out.append(_norm(surname))
    return [x for x in out if x]

def match_citations(citations, bibliography):
    output=[]
    for citation in citations:
        requested=_surname_candidates(citation.get("authors_text","")); per_year=[]; missing=[]; ambiguous=[]
        for year in citation.get("years",[]):
            year_s=str(year).lower(); year_n=re.match(r"(\d{4})([a-z]?)",year_s)
            candidates=[]
            for entry in bibliography:
                ey=str(entry.get("year") or "")+str(entry.get("year_suffix") or "")
                if ey.lower()!=year_s: continue
                names=_entry_surnames(entry)
                if requested and names and requested[0] in names:
                    # If both sides contain multiple surnames, require at least one additional match.
                    if len(requested)>1 and len(names)>1 and not set(requested[1:]).intersection(names[1:]):
                        continue
                    candidates.append(entry)
            if len(candidates)==1: per_year.append(candidates[0])
            elif len(candidates)>1: ambiguous.extend(candidates)
            else: missing.append(year_s)
        status="matched" if per_year and not missing and not ambiguous else ("ambiguous" if ambiguous else "partially_matched" if per_year else "unmatched")
        output.append({**citation,"match_status":status,"matched_entries":per_year,"candidate_entries":ambiguous,"unmatched_years":missing,"needs_human_validation":status!="matched" or any(e.get("confidence",0)<.8 for e in per_year)})
    return output

link_citations_to_references=match_citations
