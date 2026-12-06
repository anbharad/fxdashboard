"""Conservative, API-free policy-language parser. Rules produce review proposals, never orders."""
from __future__ import annotations
import re
from fxdashboard import central_bank as C

VERSION="cb-nlp-v1"
UNKNOWN={"direction":"unknown","evidence":""}
# Anchor actual decision to the institution's decision-making body; avoid past decisions,
# projections, member preferences, and statements of conditional intent.
SUBJECT={
"USD":r"(?:the )?committee",
"EUR":r"(?:the )?governing council",
"GBP":r"(?:the )?(?:monetary policy committee(?: \(mpc\))?|mpc|committee)",
"JPY":r"(?:the )?(?:policy board|bank of japan|bank)",
"CHF":r"(?:the )?(?:snb|swiss national bank)",
"AUD":r"(?:the )?(?:monetary policy board|board|reserve bank board)",
}
RATE=r"(?:target range for the federal funds rate|(?:three key )?ecb interest rates|bank rate|(?:snb )?policy rate|cash rate(?: target)?|(?:uncollateralized )?overnight call rate|(?:key |policy |official )?interest rates?)"
NUMBER=r"\d+(?:\.\d+|[- ]\d+/\d+)?"
PCT=rf"{NUMBER}\s*(?:%|percent|per cent)"
PAST_OR_CONDITIONAL=re.compile(r"\b(?:previous meeting|last meeting|previously|had decided|had voted|would have|would prefer|preferred|rather than|instead of|if|unless|hypothetical|expected to|was expected|forecast to|not to|did not|not necessary|no need to)\b",re.I)

def sentences(text):
    # Avoid splitting decimals; normalize only whitespace as the source extractor does.
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z“\"(])",C.norm(text)) if 12<=len(s.strip())<=600]

def decision(doc):
    sub=SUBJECT[doc.currency]
    # Prefer tightly scoped decision sentences; conflict => abstain.
    verbs={"hold":r"(?:maintain|keep|leave|hold)(?:s|ed)?",
           "hike":r"(?:raise|increase|lift)(?:s|d|ed)?",
           "cut":r"(?:lower|reduce|cut|decrease)(?:s|d|ed)?"}
    # Explicit past-tense irregulars are handled separately.
    verbs["hold"]=r"(?:maintain(?:s|ed)?|keep(?:s)?|kept|leave(?:s)?|left|hold(?:s)?|held)"
    verbs["hike"]=r"(?:rais(?:e|es|ed)|increas(?:e|es|ed)|lift(?:s|ed)?)"
    verbs["cut"]=r"(?:lower(?:s|ed)?|reduc(?:e|es|ed)|cut(?:s)?|decreas(?:e|es|ed))"
    found=[]
    text=doc.text
    if doc.currency=="GBP":
        first=re.search(r"the Monetary Policy Committee \(MPC\) voted by a majority of",text,re.I)
        if first:
            # The first explicit majority vote is in the current meeting summary.
            text=text[first.start():]
            end=re.search(r"\.\s",text)
            if end: text=text[:end.start()+1]
            # Decimal fractions are not followed by spaces in the official text.
    for s in sentences(text):
        if PAST_OR_CONDITIONAL.search(s):continue
        for direction,verb in verbs.items():
            pat=rf"\b{sub}\s+(?:(?:today|at its meeting today|unanimously)\s+)?(?:(?:has\s+)?decided\s+to\s+|voted(?:\s+by\s+(?:a majority of\s+)?\d+\s*(?:[–-]|to)\s*\d+)?\s+to\s+)?{verb}\s+(?:(?:the|its)\s+)?{RATE}\b"
            if re.search(pat,s,re.I):
                found.append((direction,s))
        # BoJ statements commonly express a guideline rather than saying "hold".
        # A guideline alone does not establish a change from the prior rate.
    if not found or len({x[0] for x in found})!=1:
        if doc.currency=="JPY":
            # "Remain at" describes the new guideline, not necessarily a hold.
            m=re.search(rf"The Bank will encourage the uncollateralized overnight call rate to remain at around ({PCT})",doc.text,re.I)
            if m:return "unknown","",C.norm(m[1])
        return "unknown","",""
    kind,s=found[0]
    # Only an explicitly connected post-decision level, not a basis-point change.
    level=re.search(rf"\b(?:at|to|of)\s+(?:around\s+|about\s+)?({NUMBER}\s*(?:%|percent|per cent)?\s*(?:[–-]|to)\s*{PCT}|{PCT})(?!\s*(?:age|points))",s,re.I)
    return kind,s,C.norm(level[1]) if level else ""

# Rules deliberately avoid interpreting general growth/inflation prose as policy direction
# unless the sentence contains explicit risks or directional language.
RULES={
"guidance":{
"tightening":[r"\bfurther (?:policy )?tightening (?:may|might|will|would|could) be (?:appropriate|necessary|required)\b",
r"\b(?:further )?(?:increases?|raising) in (?:the )?(?:policy rate|bank rate|target range|interest rates?) (?:may|will|could|would) be (?:appropriate|necessary|required)\b",
r"\b(?:will|may|would) (?:need to )?(?:raise|increase) (?:the )?(?:policy rate|bank rate|interest rates?)\b"],
"easing":[r"\bfurther (?:policy )?easing (?:may|might|will|would|could) be (?:appropriate|necessary|required)\b",
r"\b(?:further )?(?:reductions?|cuts?) in (?:the )?(?:policy rate|bank rate|target range|interest rates?) (?:may|will|could|would) be (?:appropriate|necessary|required)\b",
r"\b(?:will|may|would) (?:need to )?(?:lower|reduce|cut) (?:the )?(?:policy rate|bank rate|interest rates?)\b"],
"neutral":[r"\b(?:risks|policy options) (?:are|remain) (?:broadly |roughly )?balanced\b"]},
"inflation":{
"tightening":[r"\b(?:upside risks to inflation|inflation risks (?:are|remain) tilted to the upside|inflation remains elevated|inflation is still too high)\b"],
"easing":[r"\b(?:downside risks to inflation|inflation risks (?:are|remain) tilted to the downside|inflationary pressures (?:are|continue to be) easing)\b"],
"neutral":[r"\b(?:risks to inflation|inflation risks) (?:are|remain) (?:broadly |roughly )?balanced\b"]},
"growth":{
"tightening":[r"\b(?:upside risks to (?:economic )?growth|growth risks (?:are|remain) tilted to the upside)\b"],
"easing":[r"\b(?:downside risks to (?:economic )?growth|growth risks (?:are|remain) tilted to the downside)\b"],
"neutral":[r"\b(?:risks to (?:economic )?growth|growth risks) (?:are|remain) (?:broadly |roughly )?balanced\b"]},
"votes":{
# A unanimous vote is not necessarily a neutral bias. Only explicitly opposing directional votes classify.
"tightening":[r"\bvoted against (?:the|this) (?:decision|action)[^.]{0,180}\bpreferred to (?:raise|increase)\b"],
"easing":[r"\bvoted against (?:the|this) (?:decision|action)[^.]{0,180}\bpreferred to (?:lower|cut|reduce)\b"],
"neutral":[]}
}
NEGATION=re.compile(r"\b(?:not|never|no longer|no need|unlikely|cannot|could not|would not|without|didn't|doesn't|isn't|aren't|wasn't|weren't)\b",re.I)
CONTRAST=re.compile(r"\b(?:but|however|although|whereas|on the other hand|offset by)\b",re.I)
def factor(text,key):
    matches=[]
    for s in sentences(text):
        # Exclude negated, historical and mixed-context statements. For votes,
        # explicit member preferences are allowed only by the specific dissent pattern.
        if NEGATION.search(s) or CONTRAST.search(s):continue
        if key!="votes" and PAST_OR_CONDITIONAL.search(s):continue
        for direction,patterns in RULES[key].items():
            if any(re.search(p,s,re.I) for p in patterns):matches.append((direction,s))
    if not matches or len({x[0] for x in matches})!=1:return dict(UNKNOWN)
    direction,evidence=matches[0]
    return {"direction":direction,"evidence":evidence}

def analyse(doc):
    kind,evidence,rate=decision(doc)
    factors={k:factor(doc.text,k) if k in RULES else dict(UNKNOWN) for k in C.WEIGHTS}
    raw={"decision":kind,"rate_after":rate,"decision_evidence":evidence,"factors":factors,
         "summary":"Rule-based proposal. Missing or conflicting policy language is unclassified. Review the official statement before approval."}
    p=C.validate_proposal(doc,raw)
    p.update(model=VERSION,method=VERSION,analysed_utc=C.utcnow().isoformat())
    return p

def comparison(current,previous):
    """Descriptive comparison only; never infer bias from word-count differences."""
    if current.currency!=previous.currency or previous.date>=current.date:
        raise ValueError("Previous statement must belong to the same bank and predate current statement")
    a,b=analyse(current),analyse(previous)
    return {"currency":current.currency,"current_date":current.date,"previous_date":previous.date,
            "current_source":current.url,"previous_source":previous.url,
            "current_sha256":current.sha256,"previous_sha256":previous.sha256,
            "decision_before":b["decision"],"decision_now":a["decision"],
            "rate_before":b["rate_after"],"rate_now":a["rate_after"],
            "factor_changes":[{"factor":k,"previous":b["factors"][k]["direction"],"current":a["factors"][k]["direction"],
                               "previous_evidence":b["factors"][k]["evidence"],"current_evidence":a["factors"][k]["evidence"]} for k in RULES],
            "note":"Descriptive comparison. Statement-change score remains unknown until a separate reviewed method is validated."}
