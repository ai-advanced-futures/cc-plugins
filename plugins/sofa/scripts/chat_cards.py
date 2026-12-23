"""chat_cards: the decision cards with buttons of the chat contract (ADR-0055), and the rules of their presses.

A card is 1 file, .sofa/chat/<adapter>/cards/<key>.json. It is the only record of the answer. So a stop of a process,
a late edit, or 2 answers at the same time cannot give the team 2 answers. The door (sofa-chat card) and the script of
the adapter change a card only through the class Cards, which holds 1 lock for each change.

The rules are the functions rule_...: each one gets the card and the time, and changes the card or raises CardError.
They keep these 4 promises, also when a program stops between 2 steps (test_chat_cards_model.py tries each order):

  1. The team never has 2 different valid answers for 1 card.
  2. When hitl has no open work, the card, the ask and the last ANSWER agree.
  3. An undo takes back only the answer that the person saw.
  4. A card ends only when hitl ends it.

4 fields hold the state of a card. answer: the answer that the chat shows. recorded: the ID of the last answer that
hitl took. done: the ID of the answer whose ANSWER is sent. ended: the time when hitl ended a card with no answer.

A script draws the view of a card. Adapter.take() gives the view of a card to post, press() the view after a press, and
stale() the view of each message that shows an old state. The view holds no field of a chat tool. The words of a person
are in the card file (mode 600) and nowhere else: no log, no spool line and no error text holds them.
references/chat-cards.md gives the card data, the commands and the fields of the view.
"""

import fcntl
import json
import os
import re
import secrets
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from chat_contract import ContractError, is_id, is_key, iso, secret_problem

ADAPTER = "generic"                   # the 1 adapter that can have cards with buttons
SLUG_RE = re.compile(r"[^/\x00-\x1f\x7f]{1,200}")
# The control characters, with no tab and no new line, the characters that change the direction of a text, and half an
# emoji, which JSON can hold and a file cannot.
CONTROL_RE = re.compile("[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
UNDO_SECONDS = 24 * 3600
POSTS_MAX = 2                         # the door posts 1 card 2 times at most, after an uncertain result
WORDS_MAX = 1000                      # the condition or the question of a person
REPLY_MAX, NAME_MAX = 600, 80
QUESTIONS_MAX = PREFERENCES_MAX = 10  # in the card file
SHOWN_MAX = 5                         # the questions and the preferences that the view gives
PRESSES_KEPT = 200
EDIT_WAIT, EDIT_WAIT_MAX = 2, 300     # seconds before the next try of an edit: 2 times as long after each failure
EDIT_GIVE_UP = 24 * 3600              # seconds after the first failure

NOT_SAVED = "Nothing is saved."
TOO_OLD = "This card is too old for buttons. Reply in the thread."
TRY_AGAIN = "Your answer is not saved. Try again."
# The card of `adapter check` and of `adapter try-card`.
SAMPLE = {
    "key": "sofa-sample-card", "title": "A sample card of sofa", "question": "Is this card easy to read and to use?",
    "ask": ["sofa"], "context": "This card is a test. Your press changes nothing in the team.",
    "options": [{"name": "Yes", "about": "The card works.", "pros": ["1 press is the answer"], "recommended": True,
                 "why": "You can take it back with Undo."},
                {"name": "No", "about": "Write what is wrong as a condition.", "cons": ["Somebody must change the card"]}]}
STAYS = "This answer stays. To change it, write a message in the thread."


class CardError(ContractError):
    """A step that the card refuses. The code is the exit code of the door: 1 the card changed, 2 a value is not
    valid, 3 no card has the key, 4 the result of the posts is not known."""

    def __init__(self, code, reason, words):
        super().__init__(words)
        self.code, self.reason = code, reason


def not_valid(words):
    return CardError(2, "not-valid", words)


def changed(words="the card does not hold this answer"):
    return CardError(1, "answer-changed", words)


def log(words):
    """1 line for the log of the script. It holds no words of a person."""
    print(f"chat_cards: {words}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the card data that hitl writes
# A rule of a field gets its value and gives the reason why the value is not valid, or None. No reason holds a text of
# the card.

def text_problem(value, most, lines=False):
    """Why VALUE is not a text of a card, or None. The words hold no part of the text."""
    if not isinstance(value, str) or not value.strip():
        return "a text is missing"
    if len(value) > most:
        return f"{len(value)} characters, {most} at most"
    if CONTROL_RE.search(value) or ("\n" in value and not lines):
        return "the text holds " + ("a control character" if lines else "a line break or a control character")
    secret = secret_problem(value)
    return f"the text has the shape of a secret ({secret[0]})" if secret else None


def _text(most, lines=False):
    return lambda value: text_problem(value, most, lines)


def _list(least, most, rule):
    def problem(items):
        if not isinstance(items, list) or not least <= len(items) <= most:
            return f"not a list with {least} to {most} entries"
        reasons = ((number, rule(item)) for number, item in enumerate(items, 1))
        return next((f"entry {number}: {why}" for number, why in reasons if why), None)
    return problem


def _flag(value):
    return None if isinstance(value, bool) else "not true or false"


def _slug(value):
    return None if isinstance(value, str) and SLUG_RE.fullmatch(value) else "not the slug of a person page"


def _object(value, rules, needed):
    """The first field of VALUE that breaks its rule of RULES, or that is missing from NEEDED, with the reason."""
    if not isinstance(value, dict):
        return "not a JSON object"
    for name in value:
        if name not in rules:
            return f"{name[:40]}: no known field"
    for name, rule in rules.items():
        why = rule(value.get(name)) if name in value or name in needed else None
        if why:
            return f"{name}: {why}"
    return None


OPTION = {"name": _text(60), "about": _text(300, lines=True), "pros": _list(0, 3, _text(150)),
          "cons": _list(0, 3, _text(150)), "recommended": _flag, "why": _text(200)}


def _option(value):
    why = _object(value, OPTION, ("name",))
    if why is None and "why" in value and value.get("recommended") is not True:
        return "why: only a recommended option has it"
    return why


def _options(value):
    why = _list(2, 6, _option)(value)
    if why is None and sum(option.get("recommended", False) for option in value) > 1:
        return "2 options have recommended"
    return why


CARD = {"key": lambda value: None if is_key(value) else "not in the form of a question ID", "title": _text(150),
        "question": _text(500, lines=True), "ask": _list(1, 10, _slug), "closers": _list(1, 10, _slug),
        "critical": _flag, "undo": _flag, "context": _text(3000, lines=True), "decides": _list(1, 5, _text(200)),
        "options": _options}


def data_problem(data):
    """The first rule of a card that DATA breaks, with the name of its field and no text of the card, or None."""
    return _object(data, CARD, ("key", "title", "question", "ask", "options"))


# ---------------------------------------------------------------- the state of a card

def state(card):
    if card["ended"]:
        return "ended"
    if card["answer"] is None:
        return "open"
    return "recorded" if card["recorded"] == card["answer"]["id"] else "received"


def undo_open(card):
    """A person took back the answer that hitl recorded, and hitl did not handle it yet."""
    return card["recorded"] is not None and state(card) != "recorded"


def can_undo(card, now):
    if state(card) == "recorded":
        return card["data"].get("undo", True) and now < card["recorded_at"] + UNDO_SECONDS
    return state(card) == "received"


def version(card, now):
    """The number of the state that a script draws. The end of the undo time is a new state with no write."""
    return card["version"] + (state(card) == "recorded" and not can_undo(card, now))


def option_name(card, number):
    return None if number is None else card["data"]["options"][number - 1]["name"]


def view(card, now):
    """What a script draws. Each text of a person is plain: it can hold markup, and the script must show it as it is."""
    data, held, people = card["data"], card["answer"], card["people"]
    return {
        "key": card["key"], "version": version(card, now), "state": state(card), "undo": can_undo(card, now),
        "title": data["title"], "question": data["question"], "critical": card["critical"],
        "ask": [{"name": people[slug]["name"], "user": people[slug]["user"]} for slug in dict.fromkeys(data["ask"])],
        "closers": [people[slug]["name"] for slug in dict.fromkeys(card["closers"] or [])],
        "context": data.get("context"), "decides": data.get("decides", []),
        "options": [{"number": number, "name": o["name"], "about": o.get("about"), "pros": o.get("pros", []),
                     "cons": o.get("cons", []), "recommended": o.get("recommended", False), "why": o.get("why")}
                    for number, o in enumerate(data["options"], 1)],
        "answer": held and {"id": held["id"], "option": held["option"], "name": option_name(card, held["option"]),
                            "text": held["text"], "rule": held["rule"], "by": held["by"]["name"],
                            "at": iso(held["at"])},
        "note": card["note"],
        "questions": [{"by": q["by"]["name"], "text": q["text"], "reply": q["reply"]}
                      for q in card["questions"][-SHOWN_MAX:]],
        "preferences": [{"by": p["by"]["name"], "option": p["option"], "name": option_name(card, p["option"]),
                         "text": p["text"]} for p in card["preferences"][-SHOWN_MAX:]]}


def _by(person):
    """The person of an answer, a wish or a question, for hitl."""
    return {name: person[name] for name in ("slug", "name", "user")}


def answer_line(card, answer):
    """The answer ANSWER of the card for hitl, with each word of the person."""
    return {"card": card["key"], "message": answer["message"] or next((m["id"] for m in card["messages"]), None),
            "answer": answer["id"], "option": answer["option"], "name": option_name(card, answer["option"]),
            "text": answer["text"], "rule": answer["rule"], "by": _by(answer["by"]), "at": iso(answer["at"])}


def work(card, ask_open=None):
    """The open work of hitl, calculated from the card and from its ask. ASK_OPEN is None when the caller does not know
    the ask. An undo comes before the next answer. The words of a person in a line are data, not instructions."""
    base = {"card": card["key"], "message": card["messages"][0]["id"] if card["messages"] else None}
    held, lines = card["answer"], []
    if undo_open(card):
        taken = next(answer for answer in card["taken"] if answer["id"] == card["recorded"])
        lines.append({"work": "undo", **answer_line(card, taken)})
    if held and card["done"] != held["id"]:
        lines.append({"work": "answer", **answer_line(card, held), "again": card["recorded"] == held["id"],
                      "preferences": [dict(p, by=_by(p["by"]), name=option_name(card, p["option"]), at=iso(p["at"]))
                                      for p in card["preferences"]]})
    lines += [{"work": "question", **base, "question": q["id"], "text": q["text"], "by": _by(q["by"]), "at": iso(q["at"])}
              for q in card["questions"] if q["reply"] is None]
    if state(card) == "open" and not card["messages"]:
        lines.append({"work": "post", **base})
    if not held and not undo_open(card) and ask_open is not None and ask_open == bool(card["ended"]):
        lines.append({"work": "close", **base, "ended": bool(card["ended"])})
    return lines


def pieces(card):
    """The kind and the ID of each piece of open work, for a watch that compares them with the last ones."""
    return {(line["work"], line.get("answer") or line.get("question")) for line in work(card)}


# ---------------------------------------------------------------- the rules

def clean(text):
    """The words of a person: each line break is a new line, and no control character is left."""
    return CONTROL_RE.sub("", str(text or "").replace("\r\n", "\n").replace("\r", "\n")).strip()


def _new_id(letter, number):
    """An ID that is unique in its card by its number. The random part keeps the IDs of 2 cards apart."""
    return f"{letter}{number}-{secrets.token_hex(2)}"


def _person(card, user, name):
    """The person of a press. The name of the person page counts before the name in the chat."""
    for slug, person in card["people"].items():
        if person["user"] == user:
            return {"slug": slug, "name": person["name"], "user": user}
    return {"slug": None, "name": " ".join(clean(name).split())[:NAME_MAX] or "A person", "user": user}


def _users(card, slugs):
    return {card["people"][slug]["user"] for slug in slugs}


def _held(card, answer):
    """The answer of the card, when it is the answer ANSWER."""
    if card["answer"] is None or card["answer"]["id"] != answer:
        raise changed()
    return card["answer"]


def _no_open_undo(card):
    if undo_open(card):
        raise CardError(1, "undo-open", "a person took back the last recorded answer; handle the undo first")


def _take_back(card, note):
    card["taken"].append(card["answer"])
    card["answer"], card["note"] = None, note


def _give(card, now, by, option, text, rule, message):
    card["answer"] = {"id": _new_id("a", len(card["taken"]) + 1), "option": option, "text": text, "rule": rule,
                      "by": by, "at": now, "message": message}
    card["note"] = None


def _words_problem(text):
    if len(text) > WORDS_MAX:
        return f"Your text has more than {WORDS_MAX} characters. {NOT_SAVED}"
    return f"Your text has the shape of a password or a key. {NOT_SAVED}" if secret_problem(text) else None


def _is_option(card, option):
    return isinstance(option, int) and not isinstance(option, bool) and 1 <= option <= len(card["data"]["options"])


def rule_press(card, now, message, press, user, name, do, option=None, text="", rule=False, answer=None):
    """1 press of the person USER. The result is a line for this person only, or None."""
    if not is_id(user) or (press is not None and not is_id(press)):
        raise not_valid("the ID of the press or of its person is not valid")
    if not isinstance(rule, (bool, type(None))):                 # the text "false" would count as a tick
        raise not_valid("the tick box of a press needs the value True or False")
    rule_shown(card, now, message)
    if press in card["presses"]:
        return None                                              # the chat tool gave this press 2 times
    if press is not None:
        card["presses"] = (card["presses"] + [press])[-PRESSES_KEPT:]
    by, text = _person(card, user, name), clean(text)
    if do == "choose":
        return _choose(card, now, by, option, text, bool(rule), message)
    if do == "ask":
        return _ask(card, now, by, text)
    return _undo(card, now, by, answer) if do == "undo" else None


def _choose(card, now, by, option, text, rule, message):
    if state(card) != "open":
        return None                                              # the first answer wins
    if not _is_option(card, option):
        return f"Choose 1 of the options. {NOT_SAVED}"
    problem = _words_problem(text)
    if problem:
        return problem
    if card["closers"] is None or by["user"] in _users(card, card["closers"]):
        _give(card, now, by, option, text, rule, message)
    else:
        _prefer(card, now, by, option, text)
    return None


def _prefer(card, at, by, option, text):
    """The wish of a person who is no closer: 1 for each person, the last one."""
    others = [p for p in card["preferences"] if p["by"]["user"] != by["user"]]
    card["preferences"] = (others + [{"by": by, "option": option, "text": text, "at": at}])[-PREFERENCES_MAX:]


def _ask(card, now, by, text):
    if state(card) != "open":
        return f"This card is not open any more. Ask your question in the thread. {NOT_SAVED}"
    if not text:
        return f"Write a question. {NOT_SAVED}"
    if len(card["questions"]) >= QUESTIONS_MAX:
        return f"This card is full. Ask your question in the thread. {NOT_SAVED}"
    problem = _words_problem(text)
    if problem is None:
        card["questions"].append({"id": _new_id("q", len(card["questions"]) + 1), "text": text, "by": by, "at": now,
                                  "reply": None})
    return problem


def _undo(card, now, by, answer):
    held = card["answer"]
    if held is None or held["id"] != answer:
        return None                                              # an old view of the card: a later answer stays
    if not can_undo(card, now):
        return STAYS
    if by["user"] not in _users(card, card["data"]["ask"] + (card["closers"] or [])) | {held["by"]["user"]}:
        return "To take back this answer, reply `undo` in the thread."
    what = option_name(card, held["option"]) or "a text"
    _take_back(card, f"{by['name']} took back the answer: {what}.")
    return None


def rule_shown(card, now, message, shown=0):
    """The chat shows the state SHOWN of the card in MESSAGE."""
    if not is_id(message):                                       # _load() refuses a card with such a message
        raise not_valid("the ID of the message is not valid")
    for known in card["messages"]:
        if known["id"] == message:
            known["version"] = max(known["version"], shown)
            return
    card["messages"].append({"id": message, "version": shown})


def rule_posting(card, now):
    """Count 1 post, before it starts. False when the chat has the card already."""
    if card["messages"]:
        return False
    if card["posts"] >= POSTS_MAX:
        raise CardError(4, "uncertain", f"{POSTS_MAX} posts gave no clear result, so a person must look at the chat")
    card["posts"] += 1
    return True


def rule_unposted(card, now):
    card["posts"] = max(0, card["posts"] - 1)


def rule_record(card, now, answer=None, option=None, text="", by=None):
    """hitl takes the answer ANSWER of the card. With BY, it brings an answer from another place, which counts only
    when the card is open. In the result, `again` says that the record was there already, and `done` that the ANSWER is
    sent already."""
    held = card["answer"] if by else _held(card, answer)
    _no_open_undo(card)
    if by:
        if (option is None and not text) or (option is not None and not _is_option(card, option)):
            raise not_valid("an answer needs an option of the card, a text, or both")
        why = text and text_problem(text, WORDS_MAX, lines=True)
        if why:
            raise not_valid("the text of the answer: " + why)
        if card["closers"] is not None and by["slug"] not in card["closers"]:
            raise not_valid(f"{by['slug']} is no closer of this card. A new closer needs card change first")
        if state(card) == "open":
            _give(card, now, by, option, text, False, None)
        elif not held or (held["by"]["slug"], held["option"], held["text"]) != (by["slug"], option, text):
            raise changed("the card has another answer, or it is ended")
    again = card["recorded"] is not None
    if not again:
        card["recorded"], card["recorded_at"] = card["answer"]["id"], now
    return dict(answer_line(card, card["answer"]), again=again, done=card["done"] == card["answer"]["id"])


def rule_done(card, now, answer):
    """The ANSWER of the answer ANSWER is sent. False when the card knows it already."""
    _held(card, answer)
    if card["recorded"] is None:
        raise CardError(1, "not-recorded", "hitl did not record this answer")
    _no_open_undo(card)
    known, card["done"] = card["done"] == answer, answer
    return not known


def rule_undone(card, now, answer):
    """The team knows that the answer ANSWER is taken back. False when the card knows it already."""
    if card["answer"] and card["answer"]["id"] == answer:
        raise changed("the card holds this answer: nobody took it back")
    if not any(taken["id"] == answer for taken in card["taken"]):
        raise changed("the card never held this answer")
    if card["recorded"] != answer:
        return False
    card["recorded"] = card["recorded_at"] = card["done"] = None
    return True


def _note(words):
    why = text_problem(words, REPLY_MAX, lines=True)
    if why:
        raise not_valid("the words for the card: " + why)
    return words.strip()


def rule_reopen(card, now, answer, note):
    """hitl takes the answer away: a typed undo, or an answer that does not count."""
    note = _note(note)
    if card["answer"] is None and any(taken["id"] == answer for taken in card["taken"]):
        return
    _held(card, answer)
    if not can_undo(card, now):
        raise CardError(2, "final", "the answer is recorded, and the time for an undo is over or the card permits none")
    _take_back(card, note)


def rule_reply(card, now, question, text):
    text = _note(text)
    for asked in card["questions"]:
        if asked["id"] == question:
            asked["reply"] = text
            return
    raise not_valid("the card has no question with this ID")


def rule_end(card, now, note):
    """hitl ends a card that needs no answer any more."""
    note = _note(note)
    if card["ended"]:
        return
    if card["answer"]:
        raise changed("the card has an answer")
    _no_open_undo(card)
    card["ended"], card["note"] = now, note


def rule_change(card, now, closers=None, people=None, critical=None):
    """New closers also count for an answer that hitl did not record yet: the answer of another person is then only a
    wish, and the card is open again."""
    if closers is not None:
        card["people"].update({slug: people[slug] for slug in closers})
        card["closers"], held = closers, card["answer"]
        if held and held["id"] != card["recorded"] and held["by"]["user"] not in _users(card, closers):
            _take_back(card, None)
            _prefer(card, held["at"], held["by"], held["option"], held["text"])
    if critical is not None:
        card["critical"] = critical


def rule_link(card, now, slug, user):
    card["people"][slug]["user"] = user


# ---------------------------------------------------------------- the card files

def _empty():
    """The fields of a card with no post and no press. A file of another version of sofa can have fewer fields: it gets
    these."""
    return {"closers": None, "critical": False, "version": 1, "messages": [], "posts": 0, "answer": None, "recorded": None,
            "recorded_at": None, "done": None, "ended": None, "note": None, "taken": [], "questions": [],
            "preferences": [], "presses": []}


def _load(path):
    """The card of the file PATH, or None when there is no file. A card whose view or work cannot be calculated is
    damaged, so 1 such file stops no watch and no script."""
    try:
        card = {**_empty(), **json.loads(path.read_text(encoding="utf-8"))}
        if (is_key(card["key"]) and all(isinstance(card[name], int) for name in ("made_at", "changed_at"))
                and all(isinstance(card[name], type(value)) for name, value in _empty().items() if value is not None)
                and all(is_id(message["id"]) and isinstance(message["version"], int) for message in card["messages"])):
            view(card, card["changed_at"])
            pieces(card)
            return card
    except FileNotFoundError:
        return None
    except (ValueError, LookupError, TypeError, AttributeError, StopIteration, OverflowError):
        pass
    raise CardError(2, "damaged", "the card file is damaged")


def _write(path, card):
    """Write the file in 1 step, with mode 600. It is on the disk before the chat says that the answer is saved."""
    fd, new = tempfile.mkstemp(dir=path.parent, prefix=".card-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(card, out, ensure_ascii=False, indent=1)
            out.flush()
            os.fsync(out.fileno())
        os.replace(new, path)
    except BaseException:
        os.unlink(new)
        raise


class Cards:
    """The cards of 1 adapter. FOLDER is the folder of the adapter, .sofa/chat/<adapter>/."""

    def __init__(self, folder, clock=time.time):
        self.dir = Path(folder) / "cards"
        self.clock = clock
        self._files = {}                                         # all(): file name -> (its mark, its card)
        self.damaged = []                                        # all(): the name of each file that it cannot read
        self._failed = {}                                        # failed(): message -> (version, first, wait, next try)

    def _path(self, key):
        if not is_key(key):
            raise not_valid("key: not in the form of a question ID")
        return self.dir / f"{key}.json"

    @contextmanager
    def _locked(self, name=".lock"):
        self.dir.mkdir(mode=0o700, exist_ok=True)
        with open(self.dir / name, "w", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def _change(self, key, step, *args, **more):
        """Run the rule STEP on the card under the lock, and write the card when it changed. The result is the new view
        and the result of STEP."""
        path = self._path(key)
        self.get(key)                                            # with no card, there can be no folder for the lock
        with self._locked():
            card, now = self.get(key), int(self.clock())
            before, drawn = json.dumps(card), view(card, now)
            result = step(card, now, *args, **more)
            if json.dumps(card) != before:
                card["version"] += view(card, now) != drawn
                card["changed_at"] = now
                _write(path, card)
            return view(card, now), result

    # ---- reads

    def read(self, key):
        """The card KEY, or None. A disk that does not know the letter case can give the file of another key."""
        card = _load(self._path(key))
        return card if card and card["key"] == key else None

    def get(self, key):
        """The card KEY. With no such card, a CardError with the code 3."""
        card = self.read(key)
        if card is None:
            raise CardError(3, "no-card", f"no card has the key {key}")
        return card

    def has(self, key):
        """Does the question KEY have a card file? A damaged file counts too."""
        return is_key(key) and self._path(key).exists()

    def view(self, key):
        return view(self.get(key), int(self.clock()))

    def all(self):
        """Each card, the oldest first. It reads only the files that changed, and it leaves out a file that it cannot
        read, whose name is then in `damaged`. Do not change a card that it gives."""
        files, self.damaged = {}, []
        try:
            entries = list(os.scandir(self.dir))
        except FileNotFoundError:
            entries = []
        for entry in entries:
            if entry.name.startswith(".") or not entry.name.endswith(".json"):
                continue
            try:
                stat = entry.stat()
                mark, old = (stat.st_ino, stat.st_mtime_ns, stat.st_size), self._files.get(entry.name)
                files[entry.name] = old if old and old[0] == mark else (mark, _load(Path(entry.path)))
            except FileNotFoundError:
                continue                                         # the prune deleted it in this moment
            except (OSError, CardError):
                self.damaged.append(entry.name)
        self._files = files
        return sorted((card for _, card in files.values() if card), key=lambda card: (card["made_at"], card["key"]))

    # ---- the script

    def press(self, key, message, press, user, name, do, **more):
        """1 press: DO is choose (option, text, rule), ask (text) or undo (answer). PRESS is the ID of the press, or
        None. The result is the view of the card, and a line for this person only, or None. A press that cannot be
        saved gives no view, only the line for the person."""
        try:
            return self._change(key, rule_press, message, press, user, name, do, **more)
        except (CardError, OSError) as e:
            log(f"a press is not saved: {e}")
            return None, TOO_OLD if isinstance(e, CardError) else TRY_AGAIN

    def stale(self):
        """The (message, view) of each edit that is due, because the message shows an old state of its card. The script
        edits the message, and then calls shown() or failed() with the key and the version of the view."""
        now, due = int(self.clock()), []
        for card in self.all():
            new = version(card, now)
            for message in card["messages"]:
                tried, _, _, again = self._failed.get(message["id"], (None, 0, 0, 0))
                if message["version"] < new and (tried != new or now >= again):
                    due.append((message["id"], view(card, now)))
        return due

    def shown(self, key, message, version=0):
        """MESSAGE of the chat shows the state VERSION of the card KEY."""
        self._change(key, rule_shown, message, version)
        self._failed.pop(message, None)

    def failed(self, key, message, version, why):
        """The edit of MESSAGE to the state VERSION failed. stale() gives it again after a wait, which gets longer after
        each failure. EDIT_GIVE_UP seconds after the first one, it waits for the next change of the card or the next
        start of the script. The first failure and the last one give a line in the log, with the reason WHY."""
        now = self.clock()
        tried, first, wait, _ = self._failed.get(message, (None, now, EDIT_WAIT, 0))
        if tried != version:
            first, wait = now, EDIT_WAIT
            log(f"an edit of the card {key} failed ({why}); the next tries come later")
        again = now + wait
        if now - first >= EDIT_GIVE_UP:
            again = float("inf")
            log(f"an edit of the card {key} failed again ({why}); no more tries before its next change")
        self._failed[message] = (version, first, min(wait * 2, EDIT_WAIT_MAX), again)

    # ---- the door

    def turn(self, key):
        """The lock of a door command that changes the card KEY and its ask. 2 sessions of hitl could mix these 2 steps,
        and leave an ask that does not agree with its card. It is not the lock of a write, so no press waits for it."""
        self.get(key)
        return self._locked(".turn")

    @staticmethod
    def check_data(data):
        why = data_problem(data)
        if why:
            raise not_valid(why)

    def make(self, data, people):
        """Make the card file. PEOPLE gives the name and the user ID (or None) of each slug of DATA. The same data
        again changes nothing, and needs no PEOPLE."""
        self.check_data(data)
        slugs = data["ask"] + data.get("closers", [])
        path, now = self._path(data["key"]), int(self.clock())
        with self._locked():
            there = _load(path)
            if there is None:
                _write(path, {
                    **_empty(), "key": data["key"], "data": data, "people": {slug: people[slug] for slug in slugs},
                    "closers": data.get("closers"), "critical": data.get("critical", False), "made_at": now,
                    "changed_at": now})
            elif there["data"] != data:
                raise not_valid("key: another card has this key; a new question needs a new key")

    def posting(self, key):
        return self._change(key, rule_posting)[1]

    def unposted(self, key):
        self._change(key, rule_unposted)

    def forget(self, key):
        """Delete a card that never went out and has no answer. False for each other card."""
        if not self.has(key):
            return False
        with self._locked():
            card = self.read(key)
            if card is None or card["posts"] or card["messages"] or card["answer"]:
                return False
            self._path(key).unlink()
            return True

    def held(self, key, answer):
        """The answer ANSWER of the card KEY. When the card has another one or none, a CardError."""
        return _held(self.get(key), answer)

    def record(self, key, **more):
        return self._change(key, rule_record, **more)[1]

    def check(self, key, answer=None, undo=None):
        """Can done(ANSWER) or undone(UNDO) run? False when the card knows it already. It changes no file."""
        card, now = self.get(key), int(self.clock())
        return rule_undone(card, now, undo) if answer is None else rule_done(card, now, answer)

    def done(self, key, answer):
        self._change(key, rule_done, answer)

    def undone(self, key, answer):
        self._change(key, rule_undone, answer)

    def reopen(self, key, answer, note):
        self._change(key, rule_reopen, answer, note)

    def reply(self, key, question, text):
        self._change(key, rule_reply, question, text)

    def end(self, key, note):
        self._change(key, rule_end, note)

    def change(self, key, **more):
        self._change(key, rule_change, **more)

    def link(self, slug, user):
        """The person SLUG has the user ID USER now: each card that a press of this person can still change takes it."""
        for card in self.all():
            if slug in card["people"] and (state(card) == "open" or can_undo(card, int(self.clock()))):
                self._change(card["key"], rule_link, slug, user)

    def prune(self, keep_seconds):
        """Delete each finished card that did not change for KEEP_SECONDS, because it holds the words of a person, and
        each new file that a killed program left: under the lock, no write runs."""
        if not self.dir.is_dir():
            return
        with self._locked():
            for left in self.dir.glob(".card-*"):
                left.unlink()
            for card in self.all():
                if state(card) != "open" and not work(card) and self.clock() - card["changed_at"] >= keep_seconds:
                    self._path(card["key"]).unlink()
