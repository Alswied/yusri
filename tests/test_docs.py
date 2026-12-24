# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML9: the learning document's links lead somewhere, and every file and module it names exists."""
import re
import unicodedata

from shared import *  # noqa: F403

ROOT = WEB.parent.parent
DOC = ROOT / "docs" / "LEARNING.md"


def anchors(path: pathlib.Path) -> set[str]:
    """GitHub's anchors for a Markdown file's headings."""
    out = set()
    for line in path.read_text("utf-8").splitlines():
        if m := re.match(r"#+\s+(.*)", line):
            text = unicodedata.normalize("NFC", m[1].strip().lower())
            out.add(re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text)))
    return out


def test_every_link_in_how_yusri_learns_leads_somewhere():
    text = DOC.read_text("utf-8")
    links = re.findall(r"\]\(([^)]+)\)", text)
    assert len(links) >= 5  # the public copy drops the links to private docs
    for link in links:
        target, _, anchor = link.partition("#")
        file = (DOC.parent / target).resolve() if target else DOC
        assert file.exists(), link
        if anchor and file.suffix == ".md":
            assert anchor in anchors(file), link


def test_every_module_and_script_it_names_exists():
    text = DOC.read_text("utf-8")
    for name in set(re.findall(r"`((?:household|proof)/[\w/.]+)`", text)) | {"household/learn/matcher.py", "household/learn/forecast.py", "household/learn/backtest.py"}:
        assert (ROOT / name).exists(), name
    for function in ("evaluate", "model", "replay", "best"):
        assert re.search(rf"def {function}\b", (ROOT / "household/learn/matcher.py").read_text() + (ROOT / "household/learn/backtest.py").read_text()), function
    assert text.count("```mermaid") >= 3


def test_it_is_linked_from_the_readme_the_pipeline_and_the_guides():
    for doc in ("README.md", "docs/DATA_PIPELINE.md", "docs/user/README.md", "docs/user/README.de.md"):
        assert "LEARNING.md" in (ROOT / doc).read_text("utf-8"), doc


# W1: the architecture page names only things that exist, and every Mermaid diagram in the docs is one GitHub draws.
ARCH = ROOT / "docs" / "ARCHITECTURE.md"
DIAGRAM_DOCS = [ARCH, ROOT / "docs" / "DATA_PIPELINE.md", ROOT / "docs" / "LEARNING.md", ROOT / "docs" / "user" / "README.md",
                ROOT / "docs" / "user" / "README.de.md", ROOT / "README.md"]


def test_every_link_module_and_route_on_the_architecture_page_exists():
    text = ARCH.read_text("utf-8")
    for link in re.findall(r"\]\(([^)]+)\)", text):
        target, _, anchor = link.partition("#")
        file = (ARCH.parent / target).resolve() if target else ARCH
        assert file.exists(), link
        if anchor and file.suffix == ".md":
            assert anchor in anchors(file), link
    for name in set(re.findall(r"`((?:household|proof|scripts|tests)/[\w/.]+|start\.\w+|Dockerfile|compose\.yaml)`", text)):
        assert (ROOT / name).exists(), name
    for module in set(re.findall(r"\b(\w+)\.py\b", text)):
        assert list(ROOT.glob(f"household/**/{module}.py")) or (ROOT / "tests" / f"{module}.py").exists(), module
    routes = {r["path"] for r in json.loads((ROOT / "tests" / "routes.snapshot.json").read_text())}
    for path in set(re.findall(r"`(/api/[^`]+)`", text)):
        assert path in routes, path
    server = (ROOT / "household" / "server.py").read_text()
    for middleware in ("home_host", "who_guard", "same_origin", "job_header", "daily"):
        assert f"async def {middleware}(" in server, middleware
    for name in ("allowed", "is_home_address"):
        assert f"def {name}(" in (ROOT / "household" / "hosts.py").read_text(), name
    routers = (ROOT / "household" / "routes" / "__init__.py").read_text()
    for router in re.findall(r"\b(\w+)\b", " ".join(re.findall(r'r\d\["([^"]+)"\]', text))):
        assert router in routers, router


def diagrams():
    for doc in DIAGRAM_DOCS:
        for block in re.findall(r"```mermaid\n(.*?)```", doc.read_text("utf-8"), re.S):
            yield doc.name, block


def test_every_diagram_is_one_github_draws():
    """No Mermaid renderer here, so the mistakes that stop GitHub drawing one: an unknown kind, an odd quote, brackets
    that don't close, a node called end, a semicolon in a message (it ends the line)."""
    found = list(diagrams())
    assert len(found) >= 12
    for doc, block in found:
        lines = [x for x in block.splitlines() if x.strip()]
        kind = lines[0].split()[0]
        assert kind in ("flowchart", "sequenceDiagram", "graph"), (doc, lines[0])
        for line in lines:
            assert line.count('"') % 2 == 0, (doc, line)
            bare = re.sub(r'"[^"]*"', "", line)
            for a, b in ("[]", "()", "{}"):
                assert bare.count(a) == bare.count(b), (doc, line)
            assert not re.match(r"\s*end\s*[\[({]", line), (doc, line)
            if kind == "sequenceDiagram" and re.search(r"->>|-->>|->|-->", line):
                assert ";" not in line and "#" not in line, (doc, line)


def test_about_shows_the_licence_the_credits_from_notice_and_the_docs(client):
    c, _ = client
    a = c.get("/api/about").json()
    # Changed on purpose (Hadi, 11 December 2026): he chose AGPL-3.0-or-later over Apache-2.0 for the open
    # release, so that others cannot sell a closed copy of the paid phone apps. LICENSE and NOTICE say the rest.
    assert a["credits"]["licence"] == "AGPL-3.0-or-later" and a["credits"]["copyright"].startswith("Copyright")
    named = {p["name"].lower() for p in a["credits"]["packages"]}
    assert {"fastapi", "pillow", "tzdata"} <= named and a["credits"]["separate"] == "Ollama" and a["docs"].endswith("/docs")


def test_about_offers_the_source_code_to_everyone_it_is_served_to(client):
    """Anyone who opens Yusri over the home network is offered its source, and the page gets the address from the
    server, so it is changed in one place (household/routes/about.py SOURCE) when the public repository exists."""
    c, _ = client
    source = c.get("/api/about").json()["source"]
    assert source.startswith("https://") and "github.com" in source
    page = (ROOT / "household" / "web" / "pages" / "settings.js").read_text("utf-8")
    assert 'href: a.source' in page and 't("about_source_open")' in page, "About must link the source it is given"
    assert source not in page, "the address belongs in about.py alone, not written into the page"
    for lang in ("en", "de"):
        text = (ROOT / "household" / "web" / "i18n" / f"{lang}.js").read_text("utf-8")
        for key in ("about_source", "about_source_hint", "about_source_open"):
            assert f"{key}:" in text, (lang, key)


def test_notice_credits_every_package_yusri_installs():
    deps = re.search(r"^dependencies = \[(.*?)\]", (ROOT / "pyproject.toml").read_text(), re.M)[1]
    notice = (ROOT / "NOTICE").read_text().lower()
    for dep in re.findall(r'"([\w.-]+)', deps):
        assert dep.lower() in notice, dep


def test_no_package_yusri_installs_is_under_a_strong_copyleft_licence():
    """Everything Yusri installs, with every dependency of a dependency, must stay usable in the **paid phone apps**,
    which are closed: permissive, or weak copyleft used unchanged (LGPL in pi-heif's wheels, MPL in certifi).
    A GPL or AGPL package fails here. Yusri itself is AGPL-3.0-or-later since 11 December 2026, and an AGPL
    dependency would be fine for *this* repository — but not for a closed app, so the bar stays where it was."""
    import importlib.metadata as md
    import tomllib
    name = lambda r: re.split(r"[<>=!~;\[ ]", r, maxsplit=1)[0].lower().replace("_", "-")  # noqa: E731
    seen, todo = set(), [name(d) for d in tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]]
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        try:
            dist = md.distribution(n)
        except md.PackageNotFoundError:
            continue  # only needed on older Pythons (exceptiongroup)
        todo += [name(r) for r in dist.requires or [] if "extra ==" not in r]
        m = dist.metadata
        said = " ".join([m.get("License-Expression") or "", (m.get("License") or "")[:200], *(m.get_all("Classifier") or [])])
        strong = re.search(r"(?<!L)GPL|General Public License", said.replace("Lesser General Public License", "LGPL"))
        assert not strong or re.search(r"\bLGPL", said) and n == "pi-heif", (n, said[:120])
    assert {"fastapi", "pillow", "pi-heif", "certifi", "starlette"} <= seen


def test_every_file_that_states_a_licence_states_the_project_licence():
    """Hadi chose AGPL-3.0-or-later on 11 December 2026 (0.1.248). The sweep that rewrote the headers was driven by a
    list of file extensions, so `Dockerfile` — which has none — kept its Apache-2.0 line and silently contradicted
    LICENSE in a published file. Another session found it by counting instead of grepping. This test counts: it walks
    every file git tracks, whatever it is called, so the next licence change cannot miss one. It also fails when a
    file carries two different SPDX lines."""
    import subprocess

    # Split so this file's own source does not match the pattern it searches for: the first version of this test
    # failed on itself, which is funny but would have hidden a real file behind the noise.
    TAG = "SPDX-License" "-Identifier:"
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True)
    wrong, seen = [], 0
    for rel in out.stdout.split("\0"):
        p = ROOT / rel
        if not rel or not p.is_file():
            continue
        try:
            text = p.read_text(errors="ignore")
        except OSError:
            continue
        # The identifier is a comment, so it carries the file's own comment syntax: CSS closes with */, HTML with -->.
        # It can also sit inside a Python string in a test, where the line ends in an escaped newline and a quote.
        # So take the first run of identifier characters after the tag instead of stripping the tail: on 12 December
        # 2026 the stripping version read 'AGPL-3.0-or-later\\n"' as a different licence and failed on correct data.
        said = {m for m in re.findall(re.escape(TAG) + r"\s*([A-Za-z0-9.+-]+)", text)}
        if not said:
            continue
        seen += 1
        if said != {"AGPL-3.0-or-later"}:
            wrong.append((rel, sorted(said)))
    assert not wrong, f"these files do not state AGPL-3.0-or-later: {wrong}"
    # The guard is only worth something if it is actually reading the tree; 200 is far below today's count.
    assert seen > 200, f"only {seen} files were read, so this test has stopped looking"


# The kinds of file that must carry a header. `Dockerfile` has no extension, which is how it was missed.
LICENSED = (".py", ".js", ".cjs", ".sh", ".ps1", ".css")
LICENSED_NAMES = ("Dockerfile",)


def test_every_source_file_states_the_licence_at_all():
    """The other half: the test above only reads files that already say something, so a source file with no header
    is waved through, and a new one claiming nothing is as wrong as one claiming Apache-2.0. Measured on
    11 December 2026: a new `household/*.py` with no header passed the test above."""
    import subprocess

    TAG = "SPDX-License" "-Identifier:"
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True)
    bare, looked = [], 0
    for rel in out.stdout.split("\0"):
        p = ROOT / rel
        if not rel or not p.is_file() or not (p.suffix in LICENSED or p.name in LICENSED_NAMES):
            continue
        looked += 1
        if TAG not in p.read_text(errors="ignore"):
            bare.append(rel)
    assert not bare, f"these source files carry no {TAG} header at all: {bare}"
    assert looked > 200, f"only {looked} source files were read, so this test has stopped looking"


# Places as they were called before Settings became one list (24 Dec 2026). The changelog and the roadmap tell history and keep them;
# the house rules is the lead developer's.
OLD_PLACES = re.compile(r"Phones & access|Handys & Zugang|Téléphones (?:&|et) accès|Teléfonos y acceso|الهواتف والوصول|Moving to a new computer|Umzug auf einen neuen Computer|Déménage(?:r|ment) vers un nouvel ordinateur|"
                        r"Mudanza a un ordenador nuevo|الانتقال إلى حاسوب جديد|(?:Open on your phone|Auf dem Handy öffnen)|More (?:→|->|,) (?:Household|Add-ons|My profile|Me|System)\b|Mehr (?:→|,) (?:Haushalt|Erweiterungen|Mein Profil|System)\b")


def test_no_text_names_a_place_that_is_called_something_else_today():
    kept = {"CHANGELOG.md", "the house rules", "the roadmap", "tests/test_docs.py", "tests/test_training.py"}
    files = [p for p in ROOT.rglob("*") if p.suffix in (".md", ".py", ".js", ".sh", ".css", ".cjs", ".yml", ".json") and p.is_file()
             and not {".venv", "node_modules", ".git", ".claude", "data"} & set(p.relative_to(ROOT).parts)]
    assert len(files) > 200
    found = [f"{p.relative_to(ROOT)}: {m[0]}" for p in files if str(p.relative_to(ROOT)) not in kept for m in OLD_PLACES.finditer(p.read_text(encoding="utf-8", errors="ignore"))]
    assert found == []
