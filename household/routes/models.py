# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The AI model and where it runs: this computer or an AI server, and setting one up. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import json
import os

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import aisetup, db, hosts, models as fitting, place, prep, selftest, server, similar
from ..learn import matcher
from ..models import CATALOG, fit, ModelError, Models
from ..schemas import ByIn, ModelIn, ModelSettingsIn, PlaceCheckIn, PlaceIn


def hardware(*args, **kwargs):  # looked up on server each call, so a test can stand in a fake
    return server.hardware(*args, **kwargs)


def own_address(*args, **kwargs):  # looked up on server each call, so a test can stand in a fake
    return server.own_address(*args, **kwargs)


class ReadingIn(BaseModel):
    by: int
    steps: list[str] = Field(default=[], max_length=8)
    reread: bool = False
    bigger: str | None = Field(None, max_length=80, pattern=r"^[\w.:/-]*$")  # ML6: the model a failed reading goes to


class LearnIn(BaseModel):
    by: int
    matcher: bool = False
    categories: bool = False


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    ai_place = ctx.ai_place
    apply_place = ctx.apply_place
    check_other = ctx.check_other
    data_dir = ctx.data_dir
    keep_alive = ctx.keep_alive
    machine = ctx.machine
    models = ctx.models
    other_url = ctx.other_url
    others = ctx.others
    reader = ctx.reader
    reserve_gb = ctx.reserve_gb
    save_setting = ctx.save_setting
    setting = ctx.setting
    take_check = ctx.take_check
    admin_or_403 = lambda *a, **k: ctx.admin_or_403(*a, **k)  # noqa: E731

    def model_call(fn, *args):
        try:
            return fn(*args)
        except ModelError as exc:
            raise HTTPException(409, str(exc)) from exc
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise HTTPException(503, "model_unavailable") from exc

    def models_at(where: str) -> Models:
        if where == "here":
            return models
        if not others["models"]:
            raise HTTPException(409, "no_other_computer")
        return others["models"]

    def active_at(where: str) -> str:
        return reader.model if where == "here" else (setting("model_other") or getattr(reader, "other_model", None)
                                                     or (ai_place["check"] or {}).get("model"))

    @router.get("/api/models")
    def list_models(c: Db, where: str = Query("here", pattern="^(here|other)$")):
        """The AI models on this computer and in the catalogue, with memory, speed and the one that suits it."""
        scores = {r["model"]: {"reads": r["reads"], "accuracy": round(r["kept"] / r["lines"], 3) if r["lines"] else None}
                  for r in c.execute("SELECT model, COUNT(*) AS reads, SUM(lines_unchanged) AS kept, SUM(lines_unchanged + lines_edited "
                                     "+ lines_added + lines_removed) AS lines FROM extractions WHERE status = 'confirmed' GROUP BY model")}
        if where == "other":
            there = {"memory_gb": None, "budget_gb": None, "runs_on": "other", "chip": place.where_name(models_at("other").url)}
            tests = selftest.latest(c, test_place("other"))
            return model_call(models_at("other").view, active_at("other"), data_dir, scores, there, tests) | {
                "where": "other", "suggest": selftest.suggestion(tests, active_at("other")), "test": test_state()}
        tests = selftest.latest(c, "here")
        view = model_call(models.view, reader.model, data_dir, scores, machine, tests)
        return view | {"suggest": selftest.suggestion(tests, reader.model), "test": test_state(), "picked": setting("model_picked"), "slow_seconds": fitting.SLOW_SECONDS, "settings": {
            "reserve_gb": reserve_gb(), "keep_alive": keep_alive(), "keep_alive_default": fitting.keep_alive_default(machine),
            "keep_alive_choices": fitting.KEEP_ALIVE_CHOICES}}

    @router.put("/api/models/settings")
    def model_settings(body: ModelSettingsIn, c: Db):
        """The memory kept free for the rest of the computer, and how long a model stays loaded after its last answer."""
        if body.keep_alive is not None and body.keep_alive not in fitting.KEEP_ALIVE_CHOICES:
            raise HTTPException(422, "bad_choice")
        with db.tx(c):
            if body.reserve_gb is not None:
                save_setting(c, "ai_reserve_gb", round(body.reserve_gb, 1))
            if body.keep_alive is not None:
                save_setting(c, "ai_keep_alive", body.keep_alive)
        if body.keep_alive is not None and hasattr(reader, "keep_alive"):
            reader.keep_alive = f"{body.keep_alive}m"
        return {"reserve_gb": body.reserve_gb if body.reserve_gb is not None else reserve_gb(),
                "keep_alive": body.keep_alive if body.keep_alive is not None else keep_alive()}

    def listed(model_id: str) -> dict | None:
        """The catalogue's entry, or None for any other model: the catalogue is only a hint (AI3)."""
        return next((entry for entry in CATALOG if entry["id"] == model_id), None)

    @router.post("/api/models/install")
    def install_model(body: ModelIn):
        """Downloads an AI model through Ollama."""
        entry = listed(body.id)  # a model the catalogue doesn't know: its size shows once Ollama has it
        if entry and body.where == "here" and fit(entry["size_gb"], hardware()["budget_gb"]) == "too_big":
            raise HTTPException(409, "too_big")  # the AI server's memory isn't known here: Ollama there decides
        return models_at(body.where).install(body.id)

    @router.post("/api/models/use")
    def use_model(body: ModelIn, c: Db):
        """Chooses the AI model Yusri uses."""
        at = models_at(body.where)
        if body.id not in model_call(at.installed):
            raise HTTPException(409, "not_installed")
        if not model_call(at.can_read_images, body.id):
            raise HTTPException(409, "no_vision")
        with db.tx(c):
            if body.where == "other":
                save_setting(c, "model_other", body.id)
            else:
                save_setting(c, "model", body.id)
                c.execute("DELETE FROM settings WHERE key = 'model_picked'")  # a person chose it now
        if body.where == "other":
            if hasattr(reader, "other_model"):
                reader.other_model = body.id
            check_other()
        else:
            reader.model = body.id
        return {"active": body.id}

    @router.post("/api/models/free")
    def free_model(body: ModelIn):
        """Unloads the AI model from memory now."""
        at = models_at(body.where)
        if body.id not in model_call(at.loaded):
            raise HTTPException(409, "not_loaded")
        model_call(at.free_memory, body.id)
        return {"ok": True}

    @router.delete("/api/models/{model_id:path}")
    def remove_model(model_id: str, force: bool = False, where: str = Query("here", pattern="^(here|other)$")):
        """Deletes an AI model from this computer."""
        if model_id not in model_call(models_at(where).installed):
            raise HTTPException(404, "not_found")
        if model_id == active_at(where) and not force:
            raise HTTPException(409, "model_in_use")
        model_call(models_at(where).remove, model_id)
        return {"removed": model_id}

    def test_place(where: str) -> str:
        """Results are kept per computer: 'here', or the AI server's address."""
        return "here" if where == "here" else (setting("ai_other") or "other")

    def test_state() -> dict | None:
        s = selftest.status()
        return s and {k: s[k] for k in ("key", "done", "of", "read", "result")}

    @router.post("/api/models/test", status_code=202)
    def test_model(body: ModelIn):
        """A short self-test on made-up receipts (AI3): lines right and seconds per receipt, here or on the AI server.
        Never the family's photos. Kept per model and computer; a family scan waits only for one receipt."""
        at = models_at(body.where)
        if body.id not in model_call(at.installed):
            raise HTTPException(409, "not_installed")
        if not model_call(at.can_read_images, body.id):
            raise HTTPException(409, "no_vision")
        place_key = test_place(body.where)

        def job(progress):
            result = selftest.run(selftest.reader_like(reader, body.id, body.where), progress)
            conn = db.connect(data_dir / "household.db")
            try:
                return selftest.save(conn, body.id, place_key, result)
            finally:
                conn.close()

        state = selftest.start(f"{body.where}:{body.id}", job)
        if not state:
            raise HTTPException(409, "test_running")
        return test_state()

    @router.get("/api/models/test")
    def test_status():
        """How far a model's self-test on made-up receipts has come, and its result."""
        return test_state() or {}

    def last_answer(c) -> dict | None:
        """The newest AI call the family made: a typed request or a receipt, with the computer and model that answered."""
        row = c.execute("SELECT at, model, ai_host FROM (SELECT at, model, ai_host FROM requests WHERE ai_host IS NOT NULL "
                        "UNION ALL SELECT created_at AS at, model, ai_host FROM extractions WHERE ai_host IS NOT NULL) "
                        "ORDER BY at DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def place_view(c) -> dict:
        return {"where": setting("ai_where") or "here", "other": setting("ai_other"),
                "other_model": active_at("other") if setting("ai_other") else None,
                "check": ai_place["check"], "last": last_answer(c), "every": place.EVERY, "advanced_on": advanced_on(c)}

    def advanced_on(c) -> bool:
        """Whether any advanced setting is on, so the row to them says so instead of hiding it."""
        r = ctx.reading_setting(c)
        return bool(r["steps"] or r["reread"] or r["bigger"] or any(ctx.learned(c).values()))

    def today_match(raw: str, store: str | None, older: list[dict]) -> int | None:
        """Today's matching, for comparing the learned matcher: the same printed name seen before, else the closest
        saved name by letters (similar.py)."""
        seen = {e["raw"].casefold(): e["product_id"] for e in older}
        if raw.casefold() in seen:
            return seen[raw.casefold()]
        names_ = {e["product_id"]: e["product"] for e in older}
        score, pid = max(((similar.closeness(similar.plain(raw), similar.plain(n)), p) for p, n in names_.items()), default=(0, None))
        return pid if score else None

    @router.get("/api/reading")
    def reading(c: Db):
        """What the AI is reading right now, if anything."""
        return ctx.reading_setting(c) | {"choices": list(prep.STEPS)}

    @router.put("/api/reading")
    def set_reading(body: ReadingIn, c: Db):
        """An admin keeps the preparing steps the benchmark showed help (ML5), and reading a doubtful receipt twice."""
        with db.tx(c):
            admin_or_403(c, body.by)
            value = {"steps": [x for x in prep.STEPS if x in body.steps], "reread": body.reread, "bigger": body.bigger or None}
            c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('reading', ?, ?) ON CONFLICT (key) DO UPDATE "
                      "SET value = excluded.value, updated_at = excluded.updated_at", (json.dumps(value), db.now()))
        ctx.apply_reading(value)
        return value

    @router.get("/api/learn")
    def learn_status(c: Db):
        """Yusri's own small models (ML1, ML2): whether each is on, and how they did on the family's own history (the
        newest 20% of receipt lines, learned from the rest) against today's matching."""
        return {"on": ctx.learned(c), "test": matcher.evaluate(c, today_match)}

    @router.put("/api/learn")
    def set_learn(body: LearnIn, c: Db):
        """Switches the small models learned from the family's data on or off."""
        with db.tx(c):
            admin_or_403(c, body.by)
            value = {"matcher": body.matcher, "categories": body.categories}
            c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('learned', ?, ?) ON CONFLICT (key) DO UPDATE "
                      "SET value = excluded.value, updated_at = excluded.updated_at", (json.dumps(value), db.now()))
        return {"on": value}

    @router.get("/api/ai-place")
    def get_place(c: Db):
        """Where the AI runs: this computer or another computer in the home."""
        return place_view(c)

    def try_server(c, by: int | None, text: str | None, speed: bool) -> dict:
        """An admin's address for the AI server: checked first, saved only once it answers. Only home addresses are
        accepted, so a typo can't send family data to the internet."""
        admin_or_403(c, by)
        try:
            url = hosts.home_url(text or setting("ai_other") or "")
        except hosts.NotHome as exc:
            raise HTTPException(422, str(exc)) from exc
        same = url == setting("ai_other")
        result = place.check(url, setting("model_other") if same else None, speed)
        if not result["ok"]:
            return place_view(c) | {"check": result, "saved": False}  # nothing changes until it answers
        with db.tx(c):
            save_setting(c, "ai_where", "other")
            save_setting(c, "ai_other", url)
            if not same:
                c.execute("DELETE FROM settings WHERE key = 'model_other'")  # a new server: its own models decide
        apply_place()
        take_check(url, result)
        return place_view(c) | {"saved": True}

    @router.put("/api/ai-place")
    def set_place(body: PlaceIn, c: Db):
        """This computer, or the AI server (saved only once it answers)."""
        if body.where == "other":
            return try_server(c, body.by, body.other, speed=False)
        admin_or_403(c, body.by)
        with db.tx(c):
            save_setting(c, "ai_where", "here")
        apply_place()
        ai_place["check"] = None
        return place_view(c)

    def reach_yusri(request: Request, address: str) -> str:
        """How the AI server reaches Yusri: this computer's home address and the plain-HTTP port it was opened on (over
        HTTPS or on localhost, the port Yusri listens on, since plain HTTP always keeps working beside it)."""
        url, listening = request.url, (request.scope.get("server") or (None, None))[1]
        local = (url.hostname or "") in ("localhost", "127.0.0.1", "::1")
        if url.scheme == "http" and not local:
            port = url.port or 80
        else:
            port = listening or int(os.environ.get("HOUSEHOLD_PORT", "8080"))
        return f"http://{address}:{port}"

    @router.get("/api/ai-server/steps")
    def ai_server_steps(request: Request, system: str = Query(pattern="^(macos|linux|windows)$"), language: str = Query("en", pattern="^(en|de|fr|es|ar)$")):
        """How to make another computer an AI server: one line that fetches the setup script from Yusri, with this
        computer's address filled in, and the steps by hand. Yusri never installs anything on another computer (AI4)."""
        address = own_address()
        try:
            return {"system": system, "address": address, **aisetup.steps(system, address, language, base=reach_yusri(request, address))}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    def script(name: str) -> Response:
        """The setup script itself, for the AI server to fetch with the one line. It holds nothing private."""
        return Response((aisetup.SCRIPTS / name).read_bytes(), media_type="text/plain; charset=utf-8",
                        headers={"content-disposition": f'attachment; filename="{name}"', "cache-control": "no-store"})

    @router.get("/api/ai-server/script.sh")
    def ai_server_script_sh():
        """The setup script for an AI server on macOS or Linux, filled in for this home."""
        return script("ai-server.sh")

    @router.get("/api/ai-server/script.ps1")
    def ai_server_script_ps1():
        """The setup script for an AI server on Windows, filled in for this home."""
        return script("ai-server.ps1")

    @router.post("/api/ai-server/find")
    def ai_server_find(body: ByIn, c: Db):
        """Find AI servers: one short knock on Ollama's port at every address in this computer's home network, only
        when an admin taps it. Only home addresses are tried; nothing is sent but the knock. The answer says which
        network was searched and whether that was the whole of it, because a home network can be wider than Yusri
        can knock on and "nothing answered" would otherwise be a claim about addresses nobody looked at."""
        admin_or_403(c, body.by)
        return place.find(own_address())

    @router.post("/api/ai-place/check")
    def check_place(c: Db, body: PlaceCheckIn | None = None):
        """The Check button: reachability, Ollama version, models, images, and a 10-second speed test. With an address,
        it also saves it once it answers."""
        if body and body.other and body.other.strip():
            return try_server(c, body.by, body.other, speed=True)
        if not other_url():
            raise HTTPException(409, "no_other_computer")
        check_other(speed=True)
        return place_view(c)

    app.include_router(router)
