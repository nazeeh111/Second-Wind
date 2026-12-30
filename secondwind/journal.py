"""An append-only lab notebook. Availability dates and local arrival order are independent."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path

from .contrasts import changes_in_cases, compare_cases
from .discovery import Finder
from .language import suggestion, topic
from .planner import Index, Search, active_at
from .questions import proposals
from .schema import check, day, loads, relate, validate

SCHEMA = 1


class Conflict(ValueError):
    pass


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def fingerprint(value):
    return sha256(canonical(value).encode()).hexdigest()


def inspect(events, as_of=None):
    live = active_at(events, as_of)
    index = Index(live)
    output = []
    for item in live:
        if item["type"] == "idea":
            answer = Search(index, item).run()
            if item["id"].startswith("next.") and item.get("source", "").startswith(
                "Local panel · "
            ):
                from .screen_watch import latest
                from .replication import filename,reviews

                answer["screen_id"] = latest(index, item)
                answer["replications"]=reviews(index,item["id"],answer["screen_id"])
                if answer["screen_id"]:
                    src=index.by_id[answer["screen_id"]]["screen"]
                    if src["proof"]["state"] in ("already","reopened"):
                        answer["followup_filename"]=filename(src)
                answer["questions"] = []
            elif "photometry" in item:
                from .transits import timing_checks, timing_outcomes

                answer["timing_checks"] = timing_checks(answer, index)
                answer["timing_outcomes"] = timing_outcomes(answer, index)
                answer["questions"] = []
            else:
                answer["questions"] = proposals(index, answer)
            answer["suggestion"] = suggestion(topic(item))
            output.append(answer)
    reader = Finder(index).learn(output)
    for result in output:
        result.update(reader.find(result["idea"]))
        origin = result["idea"].get("origin")
        if origin:
            result["origin_state"] = (
                "withdrawn"
                if origin not in index.by_id
                else "challenged"
                if origin in index.challenges
                else "active"
            )
            for section in ("leads", "analogies", "experience", "mentions"):
                result[section] = [r for r in result[section] if r["id"] != origin]
    return output


def changes(before, after):
    previous = {r["idea"]["id"]: r for r in before}
    current = {r["idea"]["id"]: r for r in after}
    alerts = []
    for key in sorted(previous.keys() | current.keys()):
        old, new = previous.get(key, {}), current.get(key, {})
        oldstate, newstate = old.get("status", "absent"), new.get("status", "absent")

        def evidence(r):
            return sorted(
                {k for p in r.get("plans", []) for k in p["ids"]}
                | set((r.get("partial") or {}).get("ids", []))
            )

        def leaders(r):
            hits = [k["id"] for k in r.get("leads", [])[:3] if k["score"] >= 0.18]
            hits.extend(
                k["id"]
                for kind in ("analogies", "experience", "mentions")
                for k in r.get(kind, [])
            )
            if r.get("origin_state") == "active":
                hits.append(r["idea"]["origin"])
            return list(dict.fromkeys(hits))

        def tested(r):
            return {t["id"] for p in r.get("plans", []) for t in p["trials"]}

        tested_now = sorted(tested(new) - tested(old))
        no_longer_backed = sorted(tested(old) - tested(new))
        added = sorted(set(evidence(new)) - set(evidence(old)))
        removed = sorted(set(evidence(old)) - set(evidence(new)))
        found = [k for k in leaders(new) if k not in leaders(old)]
        lost_leads = [k for k in leaders(old) if k not in leaders(new)]
        if (
            newstate != oldstate
            or added
            or tested_now
            or no_longer_backed
            or removed
            or found
            or lost_leads
            or old.get("plan_count") != new.get("plan_count")
            or old.get("bounded") != new.get("bounded")
            or old.get("screen_id") != new.get("screen_id")
            or old.get("replications") != new.get("replications")
        ):
            alerts.append(
                dict(
                    id=key,
                    title=(new or old)["idea"]["title"],
                    before=oldstate,
                    after=newstate,
                    support=added,
                    trials=tested_now,
                    inactive_trials=no_longer_backed,
                    lost=removed,
                    leads=found,
                    retired=lost_leads,
                    **({"followup": ("Later check withdrawn" if len(new.get("replications",[]))<len(old.get("replications",[]))
                                     else "Later check passed" if new["replications"][-1]["passed"]
                                     else "Later check missed a limit")}
                       if [r["id"] for r in old.get("replications",[])] != [r["id"] for r in new.get("replications",[])] else {}),
                )
            )
    return alerts


class Journal:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction(True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            tables = {
                x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if not version and not tables:
                db.execute(
                    "CREATE TABLE events(seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
                    "body TEXT NOT NULL, received TEXT NOT NULL)"
                )
                db.execute("CREATE TABLE notices(seq INTEGER PRIMARY KEY, body TEXT NOT NULL)")
                db.execute(f"PRAGMA user_version={SCHEMA}")
            else:
                check(
                    version == SCHEMA and tables == {"events", "notices"},
                    "Unrecognized notebook. Existing data has been left alone.",
                )
                check(db.execute("PRAGMA quick_check").fetchone()[0] == "ok", "Damaged notebook.")
                db.execute("SELECT seq,id,body,received FROM events LIMIT 1").fetchone()

    @contextmanager
    def transaction(self, write=False):
        db = sqlite3.connect(self.path, timeout=12, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def revision(self):
        with self.transaction() as db:
            return db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]

    @staticmethod
    def records(db, through=None):
        if through is not None:
            check(type(through) is int and through >= 0, "Invalid revision.")
        return [
            (n, loads(raw), received)
            for n, raw, received in db.execute(
                "SELECT seq,body,received FROM events WHERE seq<=? ORDER BY seq",
                (through if through is not None else 2**63 - 1,),
            )
        ]

    def all(self, through=None):
        with self.transaction() as db:
            return [e for _, e, _ in self.records(db, through)]

    def add(self, batch, expected=None, *, seed=False, imported=False, after_checks=False):
        if isinstance(batch, dict):
            batch = [batch]
        check(
            isinstance(batch, list) and len(batch) <= 5000,
            "Expected a batch of up to 5000 records.",
        )
        for e in batch:
            validate(e)
        with self.transaction(True) as db:
            rows = self.records(db)
            revision = rows[-1][0] if rows else 0
            existing = {e["id"]: e for _, e, _ in rows}
            fresh = []
            for e in batch:
                key = e["id"]
                if key in existing:
                    old = existing[key]
                    # Feeds without publication dates use first observation as availability.
                    if canonical(old) == canonical(e) or (
                        imported
                        and key.startswith("feed.")
                        and canonical(old) == canonical({**e, "date": old["date"]})
                    ):
                        continue
                    raise Conflict(
                        f"Record {key} already has different content. Append a new ID."
                    )
                relate(e, existing)
                if e["type"] == "trial":
                    scene = active_at(list(existing.values()), e["date"])
                    visible = Index(scene)
                    goal = visible.by_id.get(e["idea"])
                    check(goal, "The project was inactive on the trial date.")
                    # A finding needs a grounded support set. A strict subset may now
                    # suffice, so include the historical set when enumerating witnesses.
                    visible.trials[e["idea"]].append(e)
                    report = Search(visible, goal).run()
                    check(
                        e["id"] not in report["orphan_trials"],
                        "The named set cannot support a trial under the stated conditions.",
                    )
                existing[key] = e
                fresh.append(e)
            if not fresh:
                return dict(revision=revision, added=[], changes=[])
            if expected is not None and (type(expected) is not int or expected != revision):
                # A capability can be registered independently of newly finished local
                # measurements. Check the entire intervening suffix inside this transaction.
                # All ordinary edits and decisions still require an exact revision.
                safe = (
                    after_checks
                    and type(expected) is int
                    and 0 <= expected < revision
                    and all(
                        e["type"] in ("evidence", "trial")
                        and e["id"].startswith(("recheck.", "fold."))
                        and e.get("source", "").startswith(
                            ("Local recheck · ", "Local phase screen · ")
                        )
                        for n, e, _ in rows
                        if n > expected
                    )
                )
                if not safe:
                    raise Conflict(
                        "The notebook changed. Refresh and review the latest decision before saving."
                    )
            if seed and rows:
                raise Conflict("Seed only an empty notebook.")
            prior = [e for _, e, _ in rows]
            before = inspect(prior) if not seed else []
            after = inspect(prior + fresh)
            delta = changes(before, after)
            delta.extend(
                changes_in_cases(
                    compare_cases(active_at(prior)), compare_cases(active_at(prior + fresh))
                )
            )
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            db.executemany(
                "INSERT INTO events(id,body,received) VALUES(?,?,?)",
                [(e["id"], canonical(e), now) for e in fresh],
            )
            head = db.execute("SELECT max(seq) FROM events").fetchone()[0]
            if delta and not seed:
                db.execute("INSERT INTO notices VALUES(?,?)", (head, canonical(delta)))
            return dict(revision=head, added=[e["id"] for e in fresh], changes=delta)

    def preview(self, key, *, through=None, as_of=None):
        events = self.all(through)
        check(
            any(e["id"] == key for e in active_at(events, as_of, include_withdrawals=True)),
            "Record is outside this view or already inactive.",
        )
        before = inspect(events, as_of)
        when = as_of or date.today().isoformat()
        without = events + [dict(type="withdraw", target=key, date=when, id="preview/only")]
        after = inspect(without, as_of)
        a = compare_cases(active_at(events, as_of))
        b = compare_cases(active_at(without, as_of))
        return dict(
            without=key,
            changes=changes(before, after) + changes_in_cases(a, b),
            ideas=after,
            combinations=b,
        )

    def since(self, revision, *, through=None, as_of=None, earlier=None):
        """Compare an actual notebook prefix with a later one, including late arrivals.

        Dates can also be held fixed on both sides to isolate what the newly entered
        records changed. Use one consistent read of the append-only history.
        """
        cutoff = day(as_of) if as_of else date.today().isoformat()
        before_date = day(earlier) if earlier else cutoff
        check(before_date <= cutoff, "The dates must run forward.")
        with self.transaction() as db:
            rows = self.records(db, through)
        n = rows[-1][0] if rows else 0
        check(
            type(revision) is int and 0 <= revision <= n, "Choose a valid earlier record number."
        )
        before = [e for j, e, _ in rows if j <= revision]
        after = [e for _, e, _ in rows]
        return changes(inspect(before, before_date), inspect(after, cutoff)) + changes_in_cases(
            compare_cases(active_at(before, before_date)), compare_cases(active_at(after, cutoff))
        )

    def between(self, earlier, later):
        """Replay the entire evidence graph on both sides of a publication or expiry."""
        day(earlier)
        day(later)
        check(earlier <= later, "The interval must run forward.")
        rows = self.all()
        return changes(inspect(rows, earlier), inspect(rows, later)) + changes_in_cases(
            compare_cases(active_at(rows, earlier)), compare_cases(active_at(rows, later))
        )

    def snapshot(self, *, through=None, as_of=None):
        cutoff = day(as_of) if as_of else date.today().isoformat()
        with self.transaction() as db:
            head = db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]
            rows = self.records(db, through)
            rev = rows[-1][0] if rows else 0
            notes = (
                []
                if as_of
                else [
                    dict(revision=i, changes=loads(v))
                    for i, v in db.execute(
                        "SELECT seq,body FROM notices WHERE seq<=? ORDER BY seq DESC LIMIT 60",
                        (rev,),
                    )
                ]
            )
        seen = [e for _, e, _ in rows if e["date"] <= cutoff]
        live = {x["id"] for x in active_at(seen, cutoff, include_withdrawals=True)}
        challenges = {x["target"] for x in seen if x["type"] == "challenge" and x["id"] in live}
        history = [
            dict(
                seq=n,
                received=ts,
                record=e,
                active=e["id"] in live,
                challenged=e["id"] in challenges,
            )
            for n, e, ts in rows
            if e["date"] <= cutoff
        ]
        return dict(
            revision=rev,
            head=head,
            as_of=cutoff,
            ideas=inspect(seen, cutoff),
            combinations=compare_cases(active_at(seen, cutoff)),
            history=history,
            notices=notes,
            archive_digest=fingerprint(seen),
        )
