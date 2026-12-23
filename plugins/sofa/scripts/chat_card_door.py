"""chat_card_door: the card commands of sofa-chat, for a decision card with buttons (chat_cards.py, ADR-0055).

  card post (--file F | --key KEY) [--wait S]
      Check the card data of F, make the card file, post the card and write its 2 keys (hitl.thread.<id> and
      chat.route.<adapter>.<id>). The ask KEY must be open. Print the JSON line of post. --key posts a card whose file
      exists; it posts nothing when the chat has the card. --file does the same when the card file exists. Exit 0 sent,
      1 not sent, 4 uncertain: run it 1 more time with --key. Exit 3: this chat cannot have the card, and there is no
      card file, so post a thread card.
  card todo [--key KEY]
      Print 1 JSON line for each piece of open work: undo, answer, question, post or close. It writes each key that is
      missing. With --key, print 1 line with the state of that card, also with no work.
  card record --key KEY (--answer ID | --by SLUG [--option N] [--text-file F])
      Take the answer ID of a press, or bring an answer that the person SLUG gave in another place. Print the answer.
      The answer of a person who is not on the human team now is refused.
      again true: the record was there already. done true: the ANSWER is sent already.
  card done --key KEY (--answer ID | --undo ID)
      The ANSWER is sent: close the ask. Or the undo is handled: open the ask again.
  card reopen --key KEY --answer ID --note-file F       Take the answer away and show the note.
  card reply --key KEY --question ID --text-file F      Show the answer to a question on the card.
  card close --key KEY --note-file F                    End a card that needs no answer any more, and close its ask.
  card change --key KEY [--closer SLUG]... [--critical yes|no]
      The closers of the command replace all closers of the card.
  adapter try-card [--ask SLUG] [--minutes N]
      Run the script with SOFA_CHAT_TRY=1 in a temporary folder, post 1 sample card to its test place, do the part of
      hitl, and print 1 line for each press. A person looks at the card in the chat tool and presses its buttons.
      At the end, the card loses its buttons. Ctrl+C stops the try at once and leaves the buttons, so a person can see
      what the chat tool says for a press with no script. Exit 130.

Exit 1 of a card command starts with its reason: answer-changed, undo-open or not-recorded. Then run card todo again.
Exit 1 with no such word: a file or the state store failed.
Exit 2: a value is not valid. Exit 3: no card has the key. The same command can run 2 times: the second run changes
nothing. Only card post needs the script; each other command changes the card file, and the script edits the message.
"""

import contextlib
import json
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import chat_contract as cc
import chat_door as cd
from chat_cards import ADAPTER, POSTS_MAX, SAMPLE, CardError, Cards, changed, not_valid, view, work
from chat_door import cards_of

ROUTE_KEY = f"{cd.KV_CHAT}route.{ADAPTER}."
NO_CARDS = "Post a thread card."
TRY_SECONDS = 3                       # the time in which a person sees "Received" in a try


def words(door, name):
    return cd.read_text(door, name).strip()


def say(cards, key, **more):
    card = cards.view(key)
    print(json.dumps(dict({"card": key, "state": card["state"], "answer": card["answer"] and card["answer"]["id"]}, **more)))
    return 0


def user_ids(door):
    """{slug: user ID} of each person with an ID in the generic chat. A store that gives no list is a failure, because
    hitl treats a person with no ID in another way."""
    found = door.kv_list(cd.USER_KEY)
    if found is None:
        raise door.fail("the user IDs cannot be read", 1)
    return {key[len(cd.USER_KEY):]: user for key, user in found.items() if user}


def persons(door, slugs=None):
    """{slug: {"name", "user"}} of SLUGS, or of the whole human team. The user ID is None for a person with no ID in the
    generic chat."""
    pages = {page["slug"]: page.get("name") or page["slug"] for page in door.people()}
    slugs = pages if slugs is None else slugs
    missing = [slug for slug in slugs if slug not in pages]
    if missing:
        raise not_valid(f"no person page has the slug {missing[0]}. Fix: sofa-people list")
    ids = user_ids(door)
    return {slug: {"name": pages[slug], "user": ids.get(slug)} for slug in slugs}


def no_user(people):
    """The field no_user of a JSON line: each person of PEOPLE with no user ID. The card does not mention this person,
    and on a card with a list of closers, a press of them is only a wish."""
    slugs = [slug for slug, person in people.items() if not person["user"]]
    return {"no_user": slugs} if slugs else {}


def write_keys(door, found):
    """The 2 keys of each message of the cards FOUND. They send a typed reply, a reaction and the daily reminder to the
    card, as for a thread card. The card key is the last one, so a message that has it has both."""
    known = door.kv_list(cd.CARD_KEY)
    if known is None:
        print("sofa-chat: the card keys cannot be read; the next card todo writes a missing key", file=sys.stderr)
        return
    for card in found:
        for message in card["messages"]:
            if cd.CARD_KEY + message["id"] not in known:
                door.kv_set(ROUTE_KEY + message["id"], "hitl:card:" + card["key"])
                door.kv_set(cd.CARD_KEY + message["id"], card["key"])


# ---------------------------------------------------------------- the post

def no_cards(door):
    """Why the chat of the team has no cards with buttons now, or None when it has them."""
    if door.target() != ADAPTER or door.kv_get(cd.CARDS_KEY) != "1":
        return "this chat has no cards with buttons"
    return "the cards with buttons turn on at the next adapter start" if cd.cards_wait(door) else None


def new_people(door, data):
    """The persons of a new card. It needs an open ask, and a person whose press can be the answer. After an undo,
    sofa-post would still write the approved text of a public issue, because its record is never replaced."""
    asks = door.open_asks()
    if asks is None:
        raise door.fail("the open asks cannot be read", 1)
    if data["key"] not in asks:
        raise not_valid("key: no open ask has this ID. Run sofa-state ask open first")
    if str(asks[data["key"]].get("story")).startswith("public-issue-") and data.get("undo", True):
        raise not_valid("undo: a card about a public issue needs false, because its Approve record is never replaced")
    people = persons(door, data["ask"] + data.get("closers", []))
    if "closers" in data and not any(people[slug]["user"] for slug in data["closers"]):
        raise CardError(3, "no-cards", f"no closer has a user ID in this chat, so no press can count. {NO_CARDS}")
    door.folder(ADAPTER)                                         # the first card can come before the first send
    return people


def card_of_file(door, cards, name):
    """The key of the card data in the file NAME. With no card file, it makes one. With a card file, the data must be
    the same, and the chat can have the card, so the switch of the cards does not matter."""
    try:
        data = json.loads(cd.read_file(door, name))
    except ValueError as e:
        raise not_valid(f"the card file is not JSON ({type(e).__name__})") from None
    there = isinstance(data, dict) and cards.has(data.get("key"))
    why = None if there else no_cards(door)
    if why:
        raise CardError(3, "no-cards", f"{why}. {NO_CARDS}")
    cards.check_data(data)
    cards.make(data, None if there else new_people(door, data))
    return data["key"]


def cmd_post(door, args):
    wait, cards = cd.check_wait(door, args.wait), cards_of(door)
    key = card_of_file(door, cards, args.file) if args.file else args.key
    if no_cards(door) and cards.forget(key):
        raise CardError(3, "no-cards", f"this chat has no cards with buttons any more. {NO_CARDS}")
    result = {"entry": "none", "state": "sent"}
    if cards.posting(key):
        try:
            _, result = cd.send(door, {"op": "card", "key": key}, wait, ADAPTER)
        except door.fail:
            cards.unposted(key)                                  # nothing went out
            raise
        if result["state"] == "not-sent":
            cards.unposted(key)
        elif result["state"] == "sent" and cc.is_id(result.get("id")):
            cards.shown(key, result["id"])                       # for a script that writes its result line itself
    card = cards.get(key)
    if card["messages"]:                                         # also after an uncertain result: the script wrote it
        result = {"entry": result["entry"], "state": "sent", "id": card["messages"][0]["id"]}
        write_keys(door, [card])
    elif result["state"] != "not-sent":
        result.update(state="uncertain", error="the script gave no ID of the message")
    result.update(no_user(card["people"]))
    return cd.print_result(ADAPTER, result, f"Run sofa-chat card post --key {key} 1 more time" if card["posts"] < POSTS_MAX
                           else f"{POSTS_MAX} posts gave no clear result, so a person must look at the chat")


# ---------------------------------------------------------------- the work of hitl

def name_people(door, people):
    """Give each of PEOPLE the slug that `user find` gives now, or None for a person who is not on the human team. The
    card holds only the persons of its post: one of them can leave the team later, and a person of the team who is not
    on the card can press it. The answer of a person with no slug does not count."""
    team = sorted(persons(door).items()) if people else []
    for by in people:                                            # with no user ID, hitl brought the answer of this slug
        by["slug"] = next((slug for slug, person in team
                           if (person["user"] == by["user"] if by["user"] else slug == by["slug"])), None)


def todo_lines(door, found, asks):
    """The open work of the cards FOUND."""
    lines = [dict(line, adapter=ADAPTER) for card in found
             for line in work(card, None if asks is None else card["key"] in asks)]
    name_people(door, [line["by"] for line in lines if "by" in line]
                + [wish["by"] for line in lines for wish in line.get("preferences", [])])
    return lines


def cmd_todo(door, args):
    cards = cards_of(door)
    found = cards.all() if args.key is None else [cards.get(args.key)]
    for name in cards.damaged:
        print(f"sofa-chat: the card file {name} is damaged or not readable", file=sys.stderr)
    if not found:
        return 0
    write_keys(door, found)
    asks = door.open_asks()
    if asks is None:
        print("sofa-chat: the open asks cannot be read, so no work of the kind close is shown", file=sys.stderr)
    lines = todo_lines(door, found, asks)
    if args.key is not None:
        card, = found
        lines = [dict(view(card, int(time.time())), adapter=ADAPTER, recorded=card["recorded"], done=card["done"],
                      messages=[message["id"] for message in card["messages"]],
                      ask_open=None if asks is None else args.key in asks, work=lines)]
    for line in lines:
        print(json.dumps(line, ensure_ascii=False))
    return 0


def cmd_record(door, args):
    cards = cards_of(door)
    if args.by is not None:
        by = dict(persons(door, [args.by])[args.by], slug=args.by)
        line = cards.record(args.key, by=by, option=args.option, text=words(door, args.text_file) if args.text_file else "")
    elif args.option is not None or args.text_file:
        raise not_valid("--option and --text-file need --by")
    else:
        by = dict(cards.held(args.key, args.answer)["by"])
        name_people(door, [by])
        if by["slug"] is None:                                   # before the write, because a record can be final
            raise changed("the person of this answer is not on the human team now")
        line = dict(cards.record(args.key, answer=args.answer), by=by)
    print(json.dumps(line, ensure_ascii=False))
    return 0


def close_ask(door, key):
    """An ask that is closed already is no error."""
    try:
        door.ask("close", key)
    except door.fail:
        asks = door.open_asks()
        if asks is None or key in asks:
            raise


def cmd_done(door, args):
    """The ask changes first, and the file second. After a stop between them, card todo gives the work again."""
    cards = cards_of(door)
    with cards.turn(args.key):
        if cards.check(args.key, answer=args.answer, undo=args.undo):
            if args.undo is None:
                close_ask(door, args.key)
                cards.done(args.key, args.answer)
            else:
                door.ask("reopen", args.key)
                cards.undone(args.key, args.undo)
    return say(cards, args.key)


def cmd_reopen(door, args):
    cards = cards_of(door)
    cards.reopen(args.key, args.answer, words(door, args.note_file))
    return say(cards, args.key)


def cmd_reply(door, args):
    cards = cards_of(door)
    cards.reply(args.key, args.question, words(door, args.text_file))
    return say(cards, args.key)


def cmd_close(door, args):
    """The file changes first, and the ask second. So no press comes in for a question whose ask is closed."""
    cards, note = cards_of(door), words(door, args.note_file)
    with cards.turn(args.key):
        cards.end(args.key, note)
        close_ask(door, args.key)
    return say(cards, args.key)


def cmd_change(door, args):
    if not args.closer and args.critical is None:
        raise not_valid("give --closer or --critical")
    cards, people = cards_of(door), persons(door, args.closer) if args.closer else {}
    cards.change(args.key, closers=args.closer, people=people,
                 critical=None if args.critical is None else args.critical == "yes")
    return say(cards, args.key, **no_user(people))


# ---------------------------------------------------------------- the try of a person

def news(before, card):
    """A line for each press that the sample card got after its state BEFORE. No line holds a word of a person."""
    lines = []
    for name, line in (("questions", "a question"), ("preferences", "a wish of a person who is no closer"),
                       ("taken", "an undo")):
        lines += [line] * (len(card[name]) - len(before[name]))
    held, old = card["answer"], before["answer"]
    if held and (old is None or held["id"] != old["id"]):
        lines.append(f"option {held['option']}" + (", with a text" if held["text"] else "")
                     + (", as a rule" if held["rule"] else ""))
    return lines


def play_hitl(cards, card):
    """Do the part of hitl for the sample card CARD."""
    for todo in work(card):
        if todo["work"] == "question":
            cards.reply(card["key"], todo["question"], "This is a try. No team reads your question.")
        elif todo["work"] == "undo":
            cards.undone(card["key"], todo["answer"])
        elif todo["work"] == "answer" and time.time() - card["answer"]["at"] >= TRY_SECONDS:
            with contextlib.suppress(CardError):                 # the person took the answer back in this moment
                cards.record(card["key"], answer=todo["answer"])
                cards.done(card["key"], todo["answer"])


def end_try(cards, key):
    """The buttons go away, because no script handles a press after the try."""
    over = "The try is over. Nobody reads this card any more."
    held = cards.get(key)["answer"]
    if held:
        cards.reopen(key, held["id"], over)
    play_hitl(cards, cards.get(key))                             # this undo, or an undo of the last moment
    cards.end(key, over)


def cmd_try_card(door, args):
    command = door.command()
    if command is None or door.kv_get(cd.CARDS_KEY) != "1":      # a script with no try mode would use the chat of the team
        raise door.fail("no script with cards is set. Fix: sofa-chat adapter set --can-card -- COMMAND. The team gets no "
                        "card with buttons before the next adapter start", 3)
    if not 0 < args.minutes <= 60:
        raise door.fail("--minutes must be above 0 and not above 60", 2)
    slug = args.ask or "sofa"
    people = persons(door, [slug]) if args.ask else {slug: {"name": "sofa", "user": None}}
    base = Path(tempfile.mkdtemp(prefix="sofa-chat-try-"))
    log = base.with_name(base.name + ".log")
    cards, key, code = Cards(base), SAMPLE["key"], 0
    cards.make(dict(SAMPLE, ask=[slug]), people)
    card = cards.get(key)                                        # before the post, so a fast first press gets its line

    def tell(line):
        print(f"{datetime.now():%H:%M:%S} {line}", flush=True)

    proc = cd.start_apart(door, command, base, "SOFA_CHAT_TRY", log)
    try:
        if cd.wait_heartbeat(proc, base / "heartbeat", cd.START_WAIT) is not True:
            raise door.fail(f"the script did not start in the try mode. Read {log}", 1)
        result = cc.send(base, {"op": "card", "key": key}, cd.DEFAULT_WAIT)
        if result["state"] != "sent":
            raise door.fail(f"the sample card is {result['state']} ({result.get('error', 'no reason given')}). "
                            f"Read {log}", 1)
        tell(f"the card is in the chat: {result.get('id')}")
        end = time.monotonic() + args.minutes * 60
        while time.monotonic() < end and proc.poll() is None:
            before, card = card, cards.get(key)
            for line in news(before, card):
                tell(line)
            play_hitl(cards, card)
            time.sleep(0.2)
        end_try(cards, key)
        done = cd.edits_done(cards, proc, cd.DEFAULT_WAIT)
        if proc.poll() is not None:
            raise door.fail(f"the script ended in the try (exit {proc.returncode}). Read {log}", 1)
        tell("the try is over" + ("" if done else ", and the last edit did not reach the chat"))
    except KeyboardInterrupt:
        code = 130
        tell("the try is stopped: the card keeps its buttons, and no script gets a press")
    finally:
        cd.stop_apart(proc)
        shutil.rmtree(base, ignore_errors=True)                  # it holds the words of a person; the log does not
    log.unlink()                                                 # a failure keeps it
    return code


# ---------------------------------------------------------------- the parser

def register(sub, adapter, common, door):
    """Add the commands to the parser of sofa-chat. ADAPTER is the parser group of the adapter commands."""
    def leaf(parent, name, run):
        def call(args):
            try:
                return run(door, args)
            except CardError as e:
                raise door.fail(f"{e.reason}: {e}", e.code) from None
            except OSError as e:
                raise door.fail(f"the card file cannot be read or written ({type(e).__name__})", 1) from None

        p = parent.add_parser(name, parents=[common])
        p.set_defaults(run=call)
        return p

    card = sub.add_parser("card").add_subparsers(dest="action", required=True)

    def change(name, run):
        p = leaf(card, name, run)
        p.add_argument("--key", required=True)
        return p

    p = leaf(card, "post", cmd_post)
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("--file", help="the card data (references/chat-cards.md gives each field)")
    what.add_argument("--key", help="the key of a card whose file exists")
    p.add_argument("--wait", type=float, default=cd.DEFAULT_WAIT, help="seconds to wait for the result (default 30)")
    leaf(card, "todo", cmd_todo).add_argument("--key")
    p = change("record", cmd_record)
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("--answer", help="the ID of the answer that card todo printed")
    what.add_argument("--by", metavar="SLUG", help="the person who answered in another place")
    p.add_argument("--option", type=int, help="the number of the option, with --by")
    p.add_argument("--text-file", help="the words of the person, with --by")
    p = change("done", cmd_done)
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("--answer", help="the ID of the answer whose ANSWER is sent")
    what.add_argument("--undo", help="the ID of the answer that a person took back")
    p = change("reopen", cmd_reopen)
    p.add_argument("--answer", required=True)
    p.add_argument("--note-file", required=True)
    p = change("reply", cmd_reply)
    p.add_argument("--question", required=True)
    p.add_argument("--text-file", required=True)
    change("close", cmd_close).add_argument("--note-file", required=True)
    p = change("change", cmd_change)
    p.add_argument("--closer", action="append", metavar="SLUG", help="a person whose press is the answer; repeat it for each closer, "
                   "because the list replaces the old one")
    p.add_argument("--critical", choices=("yes", "no"))
    p = leaf(adapter, "try-card", cmd_try_card)
    p.add_argument("--ask", metavar="SLUG", help="the person whom the sample card mentions")
    p.add_argument("--minutes", type=float, default=10.0, help="the time of the try (default 10)")
