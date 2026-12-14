# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stars and rewards for children's routines (KR1). A tick on a routine that belongs to a child earns that child the
routine's stars (1 unless a parent chose another number, 0 for none). The first tick snapshots its owner, name and
stars; later routine edits never rewrite that award. Unticking removes it; reticking restores the same award.
Only ticks from the day stars began count, so nobody gets stars for the
past. A parent sets rewards per child ("Kino = 20") and marks one as given ("Eingelöst"), which takes its stars off.
Nothing is redeemed by itself, and a child can't change stars or rewards (household/pin.py lets a child only read)."""

from . import db

HISTORY = 40  # entries on a child's rewards page


def since(conn) -> str:
    """The day stars began: set when Yusri learned stars (migration 48), so earlier ticks earn nothing."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'stars_since'").fetchone()
    return row["value"] if row else "9999-12-31"


def earned(conn, person_id: int) -> int:
    row = conn.execute("SELECT COALESCE(SUM(earned_stars), 0) AS n FROM routine_ticks "
                       "WHERE done = 1 AND earned_person_id = ?", (person_id,)).fetchone()
    return row["n"]


def spent(conn, person_id: int) -> int:
    return conn.execute("SELECT COALESCE(SUM(stars), 0) AS n FROM reward_redemptions WHERE person_id = ?", (person_id,)).fetchone()["n"]


def balance(conn, person_id: int) -> int:
    """Available stars, floored at zero if a tick was taken back after redemption."""
    return max(0, earned(conn, person_id) - spent(conn, person_id))


def children(conn) -> list:
    """Everyone a star card is for: a birth date and not an admin, as pin.who counts a child."""
    return conn.execute("SELECT id, nickname AS name FROM people WHERE born_on IS NOT NULL AND role != 'admin' AND removed_at IS NULL ORDER BY born_on DESC, id").fetchall()


def rewards(conn, person_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT id, name, stars, effect FROM rewards WHERE person_id = ? AND removed_at IS NULL ORDER BY stars, id", (person_id,))]


def reward_goal(offers, have):
    return next((r for r in offers if r["stars"] > have), offers[-1] if offers else None)


def celebration(conn, award):
    """Which celebration a tick plays: the dearest reward whose stars the child's count has just come to again, counting
    in steps of that reward (Hadi, 10 Dec 2026). With rewards at 1, 2 and 5 stars, ticks 1 to 6 play the 1-, 2-, 1-, 2-,
    5- and 2-star celebrations: 4 is two steps of 2, and the fifth star is the first time 5 is reached. Before, only the
    tick that first reached a reward's stars played it, so once a child had more stars than every reward, every tick
    showed the plain stars. A tick of several stars counts every number it passes. With no reward reached, plain stars."""
    pid, amount = award["earned_person_id"], award["earned_stars"]
    if not pid or not amount:
        return None
    after = balance(conn, pid)
    before = max(after - amount, 0)
    reached = [r for r in rewards(conn, pid) if r["stars"] > 0 and after // r["stars"] > before // r["stars"]]
    return (reached[-1]["effect"] or "stars") if reached else "stars"


def card(conn, person: dict) -> dict:
    """One child's stars and the next reward: the cheapest one not reached yet, or else the dearest one reached."""
    have, offers = balance(conn, person["id"]), rewards(conn, person["id"])
    goal = reward_goal(offers, have)
    # The rewards come with the card. They are already read here for the goal, and Home's Little wins needs them for
    # its milestone markers: without them Home asked /api/stars/<id> once per child after its other answers were in,
    # a whole extra round trip on a phone before it could draw (Hadi, 5 Dec 2026).
    return {"person_id": person["id"], "name": person["name"], "stars": have,
            "next": goal and goal | {"reached": goal["stars"] <= have, "missing": max(goal["stars"] - have, 0)},
            "rewards": [r | {"reached": r["stars"] <= have} for r in offers],
            "reachable": sum(r["stars"] <= have for r in offers)}


def history(conn, person_id: int) -> list[dict]:
    """What earned and what spent stars, newest first: each ticked time and each reward given."""
    got = conn.execute("SELECT on_date AS day, at, earned_name AS name, earned_stars AS n FROM routine_ticks "
                       "WHERE done = 1 AND earned_person_id = ? AND earned_stars > 0 ORDER BY on_date DESC, at DESC LIMIT ?",
                       (person_id, HISTORY)).fetchall()
    gave = conn.execute("SELECT substr(d.at, 1, 10) AS day, d.at, COALESCE(d.name, w.name) AS name, -d.stars AS n FROM reward_redemptions d JOIN rewards w ON w.id = d.reward_id "
                        "WHERE d.person_id = ? ORDER BY d.at DESC LIMIT ?", (person_id, HISTORY)).fetchall()
    both = [dict(r) | {"kind": "redeemed"} for r in gave] + [dict(r) | {"kind": "earned"} for r in got]  # same moment: the giving shows first
    # `day` is a local calendar date for ticks but a UTC date for redemptions. Sort by their shared timestamp,
    # otherwise a late-evening local tick can appear newer than a redemption just after UTC midnight.
    return sorted(both, key=lambda e: (e["at"], e["kind"] == "redeemed"), reverse=True)[:HISTORY]


def redeem(conn, reward_id: int, by: int | None) -> int:
    """A parent's word that a reward was given: its stars come off. Refused when there aren't enough."""
    row = conn.execute("SELECT id, person_id, name, stars FROM rewards WHERE id = ? AND removed_at IS NULL", (reward_id,)).fetchone()
    if row is None:
        raise KeyError("not_found")
    if balance(conn, row["person_id"]) < row["stars"]:
        raise ValueError("not_enough_stars")
    return conn.execute("INSERT INTO reward_redemptions (reward_id, person_id, name, stars, by_person, at) VALUES (?, ?, ?, ?, ?, ?)",
                        (reward_id, row["person_id"], row["name"], row["stars"], by, db.now())).lastrowid
