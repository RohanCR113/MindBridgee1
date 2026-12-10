"""Rule-based distress detection. Runs BEFORE any LLM call so crisis handling is deterministic."""
import re

HIGH = ["kill myself","suicide","suicidal","end my life","want to die","wanna die","better off dead","no reason to live",
        "end it all","hurt myself","harm myself","self harm","self-harm","cut myself","take my own life","not want to be alive",
        "don't want to live","dont want to live","overdose","hang myself","jump off"]
MOD = ["hopeless","worthless","can't go on","cant go on","give up","burden","nobody cares","no one cares","can't cope","cant cope",
       "trapped","empty inside","hate myself","no way out","can't take it","cant take it","panic attack","can't breathe"]
MILD = ["stressed","anxious","anxiety","tired","sad","overwhelmed","lonely","worried","exhausted","depressed","afraid","scared",
        "angry","crying","can't sleep","cant sleep","insomnia","pressure","exam","failed"]

def assess_risk(text):
    """Returns (level 0-3, matched signals). 3=high, 2=moderate, 1=mild, 0=none."""
    t = re.sub(r"\s+", " ", text.lower())
    for lvl, words in ((3, HIGH), (2, MOD), (1, MILD)):
        hits = [w for w in words if w in t]
        if hits:
            if lvl == 3 and re.search(r"\b(not|never|don't|dont) (suicidal|feeling suicidal)\b", t):
                continue
            return lvl, hits
    return 0, []

LABEL = {0: "low", 1: "mild", 2: "elevated", 3: "high"}

HELPLINES = [
 {"name":"Tele-MANAS (Govt. of India, 24x7)","number":"14416","alt":"1800-891-4416","region":"India"},
 {"name":"KIRAN Mental Health Helpline (24x7)","number":"1800-599-0019","alt":"","region":"India"},
 {"name":"AASRA (24x7)","number":"+91-9820466726","alt":"","region":"India"},
 {"name":"iCall (TISS)","number":"9152987821","alt":"Mon-Sat, 10am-8pm","region":"India"},
 {"name":"Emergency services","number":"112","alt":"","region":"India"},
 {"name":"988 Suicide & Crisis Lifeline","number":"988","alt":"call or text","region":"USA"},
 {"name":"Find a helpline in any country","number":"findahelpline.com","alt":"","region":"Worldwide"},
]

CRISIS_REPLY = ("I'm really glad you told me, and I'm so sorry you're in this much pain. You matter, and you don't have to carry this alone right now.\n\n"
 "**Please reach out to a real person immediately:**\n"
 "- India: call **Tele-MANAS 14416** (24x7, free) or **KIRAN 1800-599-0019**\n"
 "- Immediate danger: call **112** (India) or your local emergency number\n"
 "- USA: call or text **988**\n\n"
 "If you can, move away from anything you could use to hurt yourself, and tell someone near you - a family member, friend or neighbour - to stay with you. "
 "I'm here and listening. Are you safe right now?")
