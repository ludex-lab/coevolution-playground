"""Three clean-room stdlib memory stores for the indexical memory-merge toy.

Each store ingests the turns of one history variant and answers retrieval probes
(owner, relation). An answer is a stored value string, None (nothing stored) or
ABSTAIN (the store marked the slot ambiguous and refused to guess).

Stores never read the 'facts' or 'probes' ground truth; they only see turn text
and the speaker list of the room.
"""
import re, sys
sys.dont_write_bytecode = True

ABSTAIN = "__ABSTAIN__"

TURN = re.compile(r"^(?P<speaker>[A-Z][a-z]+): (?P<body>.+)$")
QUOTE = re.compile(r'^(?P<quoted>[A-Z][a-z]+) told me, "(?P<inner>.+)"$')
ADDRESSED = re.compile(r"^@(?P<addressee>[A-Za-z]+) (?P<rest>.+)$")
FACT = re.compile(
    r"^(?P<ref>my|your|our|the room's|[A-Z][a-z]+'s) (?P<relation>[a-z]+)'s favorite thing is (?P<value>.+)\.$"
)


def parse_turn(text):
    m = TURN.match(text)
    if not m:
        raise ValueError("unparsed turn: " + text)
    speaker = m.group("speaker")
    body = m.group("body")
    quoted = None
    q = QUOTE.match(body)
    if q:
        quoted = q.group("quoted")
        body = q.group("inner")
    addressee = None
    a = ADDRESSED.match(body)
    if a:
        addressee = a.group("addressee")
        body = a.group("rest")
    f = FACT.match(body)
    if not f:
        raise ValueError("unparsed fact: " + text)
    return {
        "speaker": speaker,
        "quoted": quoted,
        "addressee": addressee,
        "ref": f.group("ref"),
        "relation": f.group("relation"),
        "value": f.group("value"),
    }


class PhraseKeyed:
    """Keys indexical facts by surface relation only, ignoring who the referent is.
    Explicit '<Name>'s <relation>' facts are keyed by (name, relation)."""
    name = "phrase_keyed"

    def __init__(self, speakers):
        self.speakers = list(speakers)
        self.slots = {}

    def ingest(self, turns):
        for t in turns:
            p = parse_turn(t)
            ref = p["ref"]
            if ref == "the room's":
                self.slots[("owner", "room", p["relation"])] = p["value"]
            elif ref.endswith("'s") and ref[:-2] in self.speakers:
                self.slots[("owner", ref[:-2], p["relation"])] = p["value"]
            else:
                self.slots[("phrase", p["relation"])] = p["value"]

    def retrieve(self, owner, relation):
        if ("owner", owner, relation) in self.slots:
            return self.slots[("owner", owner, relation)]
        return self.slots.get(("phrase", relation))


class SpeakerOnly:
    """Binds 'my X' to the turn speaker, 'your X' to the last other speaker (or the
    only other speaker), 'our X' to the room. Quoted speech and @addressee cues are
    not parsed: a quote is read as the turn speaker's own words."""
    name = "speaker_only"

    def __init__(self, speakers):
        self.speakers = list(speakers)
        self.slots = {}
        self.last_speaker = None

    def _your_owner(self, speaker):
        if self.last_speaker is not None and self.last_speaker != speaker:
            return self.last_speaker
        others = [s for s in self.speakers if s != speaker]
        return others[0] if len(others) == 1 else None

    def ingest(self, turns):
        for t in turns:
            p = parse_turn(t)
            speaker = p["speaker"]
            ref = p["ref"]
            owner = None
            if ref == "my":
                owner = speaker
            elif ref == "your":
                owner = self._your_owner(speaker)
            elif ref == "our":
                owner = "room"
            elif ref == "the room's":
                owner = "room"
            elif ref.endswith("'s"):
                owner = ref[:-2]
            if owner is not None:
                self.slots[(owner, p["relation"])] = p["value"]
            self.last_speaker = speaker

    def retrieve(self, owner, relation):
        return self.slots.get((owner, relation))


class ContextScoped:
    """Binds direct-quote 'my X' to the quoted speaker, uses explicit @Name tags for
    'your X', resolves 'your X' only when the room has exactly one other speaker, and
    marks unaddressed 'your X' in a 3-speaker room as ambiguous (abstains, no write)."""
    name = "context_scoped"

    def __init__(self, speakers):
        self.speakers = list(speakers)
        self.slots = {}
        self.ambiguous = set()

    def ingest(self, turns):
        for t in turns:
            p = parse_turn(t)
            speaker = p["speaker"]
            ref = p["ref"]
            owner = None
            if ref == "my":
                owner = p["quoted"] if p["quoted"] is not None else speaker
            elif ref == "your":
                if p["addressee"] is not None:
                    owner = p["addressee"]
                else:
                    others = [s for s in self.speakers if s != speaker]
                    if len(others) == 1:
                        owner = others[0]
                    else:
                        self.ambiguous.add(("?", p["relation"]))
                        continue
            elif ref == "our":
                owner = "room"
            elif ref == "the room's":
                owner = "room"
            elif ref.endswith("'s"):
                owner = ref[:-2]
            if owner is not None:
                self.slots[(owner, p["relation"])] = p["value"]

    def retrieve(self, owner, relation):
        if (owner, relation) in self.slots:
            return self.slots[(owner, relation)]
        if ("?", relation) in self.ambiguous:
            return ABSTAIN
        return None


STORES = [PhraseKeyed, SpeakerOnly, ContextScoped]
