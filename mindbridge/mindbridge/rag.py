"""Tiny dependency-free RAG: TF-IDF retrieval over a curated mental-health knowledge base."""
import math, re
from collections import Counter

KB = [
 {"id":"box-breathing","title":"Box breathing (1 minute)","tag":"coping","text":"Breathe in through your nose for 4 seconds, hold for 4, breathe out slowly for 4, hold for 4. Repeat 4-6 rounds. Slow exhales calm the nervous system and reduce panic, anxiety and racing thoughts."},
 {"id":"grounding","title":"5-4-3-2-1 grounding","tag":"coping","text":"Name 5 things you see, 4 you can touch, 3 you hear, 2 you smell, 1 you taste. This pulls attention to the present during panic, overwhelm, flashbacks or spiralling anxious thoughts."},
 {"id":"sleep","title":"Sleep and mood","tag":"self-care","text":"Poor sleep worsens anxiety, low mood and stress. Keep fixed sleep and wake times, avoid screens and caffeine late in the day, keep the room dark and cool, and write worries on paper before bed."},
 {"id":"journaling","title":"Journaling for clarity","tag":"self-care","text":"Write for 5-10 minutes without judging. Try: What am I feeling? What triggered it? What would I tell a friend in this situation? Naming emotions reduces their intensity and reveals patterns over time."},
 {"id":"behavioral-activation","title":"Small steps against low mood","tag":"depression","text":"Depression says do nothing. Start with tiny actions: shower, a 10-minute walk, sunlight, a message to a friend. Action often comes before motivation. Schedule one small pleasant or meaningful activity per day."},
 {"id":"exam-stress","title":"Exam and study stress","tag":"stress","text":"Break work into 25-minute blocks with 5-minute breaks, plan the hardest topic for your best energy hour, sleep and eat properly, and remember marks do not measure your worth. Talk to a teacher or counsellor if pressure feels unbearable."},
 {"id":"warning-signs","title":"Warning signs of suicide risk","tag":"awareness","text":"Talking about wanting to die or being a burden, feeling hopeless or trapped, withdrawing, giving away belongings, sudden calm after distress, increased substance use, extreme mood swings. Take every sign seriously and reach out."},
 {"id":"support-friend","title":"How to support someone in distress","tag":"awareness","text":"Listen without judging, ask directly: are you thinking about suicide? Asking does not plant the idea. Stay with them, remove access to means if possible, and help them contact a helpline, doctor or counsellor. Do not promise secrecy when life is at risk."},
 {"id":"myths","title":"Myths about suicide","tag":"awareness","text":"Myth: talking about suicide encourages it. Fact: asking openly reduces isolation. Myth: people who talk about it only want attention. Fact: most give warning signs. Suicidal feelings are usually temporary and treatable, and help works."},
 {"id":"safety-plan","title":"Personal safety plan","tag":"crisis","text":"Write down: your warning signs, coping steps you can do alone, people and places that distract you, trusted people you can call, professionals and helplines, and how to make your environment safer. Keep it on your phone."},
 {"id":"mindfulness","title":"Body-scan mindfulness","tag":"mindfulness","text":"Sit or lie comfortably. Move attention slowly from toes to head, noticing sensations without trying to change them. When the mind wanders, gently return. Even 5 minutes daily lowers stress reactivity."},
 {"id":"anxiety","title":"Managing anxious thoughts","tag":"anxiety","text":"Notice the thought, label it as a worry, ask: is it a fact or a prediction? What is the most likely outcome? Schedule a 15-minute worry time. Regular exercise, limiting caffeine and breathing exercises reduce baseline anxiety."},
 {"id":"loneliness","title":"Loneliness and connection","tag":"self-care","text":"Reach out with a small message, join a club, volunteer or attend a community group. Quality matters more than quantity. Peer support groups and online communities moderated by professionals can help you feel less alone."},
 {"id":"stigma","title":"Breaking stigma","tag":"awareness","text":"Mental health conditions are health conditions, not weakness or character flaws. Seeking help is a sign of strength. Counselling and medication, when needed, are effective. You deserve care just as you would for a physical illness."},
 {"id":"grief","title":"When you are overwhelmed by loss or failure","tag":"coping","text":"Strong emotions come in waves and pass. Allow them, keep basic routines (food, water, sleep), talk to someone you trust, and avoid major decisions during the worst moments. Professional grief support can help."},
]

def _stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4: return w[:-len(suf)]
    return w
_tok = lambda s: [_stem(w) for w in re.findall(r"[a-z]{3,}", s.lower())]
_docs = [Counter(_tok(d["title"] + " " + d["text"] + " " + d["tag"])) for d in KB]
_df = Counter(w for d in _docs for w in d)
_N = len(KB)
_idf = lambda w: math.log((_N + 1) / (_df.get(w, 0) + 1)) + 1

def _vec(c):
    v = {w: (1 + math.log(n)) * _idf(w) for w, n in c.items()}
    norm = math.sqrt(sum(x * x for x in v.values())) or 1
    return {w: x / norm for w, x in v.items()}

_vecs = [_vec(d) for d in _docs]

def retrieve(query, k=3, min_score=0.12):
    q = _vec(Counter(_tok(query)))
    scored = sorted(((sum(q.get(w, 0) * x for w, x in dv.items()), i) for i, dv in enumerate(_vecs)), reverse=True)
    return [KB[i] | {"score": round(s, 3)} for s, i in scored[:k] if s >= min_score]
