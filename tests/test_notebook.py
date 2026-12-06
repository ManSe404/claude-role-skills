"""Notebook header grammar, bilingual records, validation, graph outputs and browser navigation."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import ROOT, load
from test_docs_page import GEN, cli, put

YAML = load(ROOT / "shared/notebook_yaml.py")
CHROME = next((c for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c)), None)


def write(repo: Path, file: str, fields: str, body: str = "") -> Path:
    return put(repo, file, "---\n" + fields.strip() + "\n---\n" + body)


def example(repo: Path) -> None:
    write(
        repo,
        "README.md",
        """
project: Kiln Atlas
prefix: KLA
valid_as_of: 2032-05-18
owner: Workshop council
version: 4
""",
        "# Kiln Atlas\n\nReserve firing times across pottery studios.\n\n1. [How it works](product/vision.md)\n",
    )
    write(
        repo,
        "product/vision.md",
        """
outcome:
  id: KLA-OUT-8
  text: More glazed pieces leave the studio on schedule.
  metric: Late firings per month
  baseline: 28
  today: 19
  target: 10
  unit: firings
quality_goals:
  - {id: KLA-QG-5, name: Slot confirmation, status: violated, target: One minute, today: Two minutes}
  - {id: KLA-QG-6, name: Recovery, status: not measured}
constraints:
  - {id: KLA-CON-8, text: Use the shared kiln.}
non_goals: [Selling clay]
problems:
  - {id: KLA-PR-9, kind: problem, text: Paper bookings overlap., evidence: Studio ledger}
solutions:
  - problem: KLA-PR-9
    name: Reserve a firing window
    status: testing
    assumption: Potters will reserve ahead.
    components: [desk]
    decisions: [KLA-ADR-0018]
open_questions:
  - {id: KLA-OQ-4, text: Who closes late bookings?, due: 2032-05-05}
""",
        "# Vision\n\n## Stakeholders\n\nStudio members and kiln technicians.\n",
    )
    write(
        repo,
        "architecture/personal-data.md",
        """
data:
  - id: KLA-PD-8
    name: Studio alias
    category: Contact
    purpose: Confirm a slot
    subjects: [Potters]
    recipients: [Technicians]
    retention_target: One week
    protection: Studio access
    source: Member form
""",
    )
    write(
        repo,
        "architecture/components/desk.md",
        """
id: desk
name: Booking desk
description: Coordinates the studio firing calendar.
zone: Workshop
kind: service
status: ok
evidence: code
checked: 2031-11-05
goals: [KLA-QG-5]
decisions: [KLA-ADR-0018]
links: [{to: ledger, what: Records reservation via SQL, status: ok}]
personal_data: [{data: KLA-PD-8, retention: Two weeks, status: violates}]
open: [KLA-OQ-4]
""",
        "## What it does\n\nConfirms reservations for KLA-PR-9.\n\n## Runbook\n\nRead the studio log.\n",
    )
    write(
        repo,
        "architecture/components/ledger.md",
        """
id: ledger
name: Reservation ledger
description: Stores the next available firing times.
kind: store
zone: Records
status: partial
decisions: [KLA-ADR-0017]
personal_data: [{data: KLA-PD-8, retention: Unknown, status: check}]
""",
    )
    write(
        repo,
        "architecture/components/potter.md",
        """
id: potter
name: Studio member
kind: user
zone: Studio
status: ok
links: [{to: desk, what: Requests a slot via HTTPS}]
""",
    )
    write(
        repo,
        "architecture/runtime.md",
        """
flows:
  - name: Book a firing
    total: Ends with a reservation.
    steps:
      - {text: Select an open slot., components: [potter, desk], status: ok}
      - {text: Record the slot., ref: KLA-ADR-0018/D3, components: [desk, ledger], status: risk}
""",
    )
    write(
        repo,
        "adr/0018-reminders.md",
        """
id: KLA-ADR-0018
title: Keep a reminder queue
status: proposed
level: system
due: 2032-04-23
components: [desk]
drivers: [KLA-QG-5]
options:
  - name: Send on reservation
    scores: {KLA-QG-5: [p, Occupies a booking slot]}
    verdict: Review
impact:
  removes: [{from: desk, to: ledger}]
  adds: [{from: desk, to: spool, what: Schedules an alert}]
  new_components: [{id: spool, name: Reminder spool, kind: queue, zone: Records}]
""",
        "## Context and problem\n\nTime slots need confirmation.\n",
    )
    put(repo, "adr/0017-slips.md", "# 0017. Print slips\n\nDate: 2031-10-05\n\n## Status\n\nSuperseded\n")
    write(
        repo,
        "architecture/risks.md",
        """
disagreements:
  - {what: Old booking slips, a: KLA-ADR-0018, b: KLA-PR-9, kind: changes a decision, action: Review at the studio}
""",
    )
    put(repo, "product/features/README.md", "| Feature | Status |\n|---|---|\n| Reserve a kiln | Testing |\n")
    put(repo, "roadmap.md", "1. Add weekend slots.\n")


class Structure(HTMLParser):
    def __init__(self, source: str) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.urls: list[str] = []
        self.feed(source)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for k, v in attrs:
            if v and k == "id":
                self.ids.append(v)
            if v and k in {"href", "src"}:
                self.urls.append(v)


def test_subset_and_lines() -> None:
    fields = """# leading comment
plain: a potter's # comment
nested:
  - part: "a # symbol, \\"quoted\\""
    options: {first: [true, False, null, -31], second: 'studio''s kiln'}
  - part: {}
empty:
seq:
- - one
  - two
flow: [
  {key: 'brackets [,]'}, # more on the next line
  "~"]
last: {}"""
    h = YAML.header("---\n" + fields + "\n---\n# Body\n")
    assert h.body == "# Body\n"
    assert h.fields == {
        "plain": "a potter's",
        "nested": [
            {"part": 'a # symbol, "quoted"', "options": {"first": [True, False, None, -31], "second": "studio's kiln"}},
            {"part": {}},
        ],
        "empty": None,
        "seq": [["one", "two"]],
        "flow": [{"key": "brackets [,]"}, "~"],
        "last": {},
    }
    assert h.lines[("nested", 0, "options", "first", 2)] == 6
    assert h.lines[("flow", 1)] == 14
    assert YAML.header("# Only text") is None


@pytest.mark.parametrize(
    ("bad", "line"),
    [
        ("a: &anchor value", 3),
        ("a: *anchor", 3),
        ("a: !!str 4", 3),
        ("a: |\n  block", 3),
        ("a: >-", 3),
        ("a: 4.2", 3),
        ("a: 0x11", 3),
        ("a: `word", 3),
        ("a:\n\tb: x", 4),
        ("a: [x, y", 3),
        ("a: {x: 1, x: 2}", 3),
        ("a: one\na: two", 4),
        ("a: 'open", 3),
        ('a: "\\z"', 3),
        ('a: "ok"tail', 3),
        ("a: hello\n  world", 4),
        ("a: text: another", 3),
        ("a: {<<: 9}", 3),
        ("? [a,b]\n: c", 3),
        ("%YAML 1.2", 3),
        ("a: [x,,z]", 3),
        ("a: {} trailing", 3),
        ("a: []\n...", 4),
        ("a: [\n  x,\n  &alias y]", 5),
    ],
)
def test_refused_subset(bad: str, line: int) -> None:
    with pytest.raises(YAML.HeaderError) as error:
        YAML.header("---\n# file line two\n" + bad + "\n---\n")
    assert error.value.line == line


def test_two_independent_language_sets_and_escape(tmp_path: Path) -> None:
    html = []
    for lang in ("en", "sr"):
        repo = tmp_path / lang
        sr = lang == "sr"
        write(
            repo,
            "README.md",
            (
                "projekat: Atelier\nprefiks: ATL\nvazi: 2033-01-11"
                if sr
                else "project: Atelier\nprefix: ATL\nvalid_as_of: 2033-01-11"
            ),
        )
        write(repo, "architecture/personal-data.md", "podaci: []" if sr else "data: []")
        write(
            repo,
            "architecture/components/wheel.md",
            (
                "id: wheel\nnaziv: '<script>run()</script>'\nvrsta: servis\nzona: '<frame>'\nstanje: radi"
                if sr
                else "id: wheel\nname: '<script>run()</script>'\nkind: service\nzone: '<frame>'\nstatus: ok"
            ),
        )
        write(
            repo,
            "adr/0021-wheel.md",
            (
                "id: ATL-ADR-0021\nnaslov: Clay\nstatus: predložen"
                if sr
                else "id: ATL-ADR-0021\ntitle: Clay\nstatus: proposed"
            ),
        )
        put(repo, "guides/firing.md", "# Firing\n\n[Outside](https://example.org/)\n")
        result = GEN.content(repo, generate=True).decode()
        assert f'<html lang="{lang}">' in result
        assert (">Zašto</a>" if sr else ">Why</a>") in result
        assert "<script>run()" not in result and "&lt;script&gt;run()&lt;/script&gt;" in result
        assert not any(re.match(r"^(?:\w+:|//)", url) for url in Structure(result).urls)
        html.append(Structure(result).ids)
    assert html[0] == html[1]
    assert len(html[0]) == len(set(html[0]))


def test_validation_cards_and_impacts(tmp_path: Path) -> None:
    example(tmp_path)
    book = GEN.checked(tmp_path)
    assert book.errors == []
    assert {w["code"] for w in book.warnings} == {
        "quality-goal",
        "retention",
        "overdue-question",
        "overdue-decision",
        "stale-component",
        "disagreement",
    }
    assert len(book.cards) == 3
    assert {w["message"].split(" · ")[-1] for w in book.warnings if w["code"] == "retention"} == {"check", "violates"}
    assert all(w["line"] > 0 and (tmp_path / w["file"]).is_file() for w in book.warnings)
    html = GEN.content(tmp_path, generate=True)
    assert GEN.content(tmp_path, generate=True) == html
    before, after = html.split(b'data-impact="before"')[1].split(b'data-impact="after"')
    assert b'data-a="desk" data-b="ledger"' in before and b'data-k="spool"' not in before
    assert b'data-a="desk" data-b="spool"' in after and b'data-a="desk" data-b="ledger"' not in after
    assert b"Old booking slips" in html and b'class="disagreement changes"' in html
    assert b"Occupies a booking slot" in html and b"KLA-ADR-0018/D3</a>" in html
    parsed = Structure(html.decode())
    assert {u[1:] for u in parsed.urls if u.startswith("#")} <= set(parsed.ids)
    assert b"50%" in html and b'class="matrix-cell tone-red"' in html and b'class="privacy-lock"' in html


def test_each_notebook_status_has_a_shared_pill_tone(tmp_path: Path) -> None:
    from notebook_text import ENUMS, TONES

    example(tmp_path)
    page = GEN.Page(GEN.checked(tmp_path))
    for group in (
        "component_status",
        "goal_status",
        "solution_status",
        "step_status",
        "decision_status",
        "retention_status",
        "disagreement_kind",
    ):
        for value in ENUMS[group]:
            assert f'class="pill tone-{TONES[value]}"' in page.status(group, value)
    for value, expected in [
        ("ok", "green"),
        ("met", "green"),
        ("partial", "amber"),
        ("testing", "amber"),
        ("risk", "red"),
        ("down", "red"),
        ("violated", "red"),
        ("violates", "red"),
        ("changes a decision", "red"),
        ("unchecked", "muted"),
        ("planned", "muted"),
        ("superseded", "muted"),
        ("proposed", "blue"),
    ]:
        assert TONES[value] == expected
    arch = page.architecture()
    assert arch.index('class="legend"') < arch.index('class="drawing"') < arch.index('class="card component-panel"')
    assert '<span class="what">Records reservation via SQL</span> <span class="pill tone-green">ok' in arch


def test_brief_pairs_problems_with_their_own_solutions(tmp_path: Path) -> None:
    example(tmp_path)
    path = tmp_path / "docs/product/vision.md"
    path.write_text(
        path.read_text()
        .replace("solutions:\n", "  - {id: KLA-PR-10, kind: opportunity, text: Use the idle kiln.}\nsolutions:\n")
        .replace("due: 2032-05-05", "owner: Studio lead, due: 2032-05-05")
    )
    page = GEN.Page(GEN.checked(tmp_path)).why()
    assert 'class="card metric tone-red"><b>0 / 2' in page
    assert 'role="progressbar"' in page and 'aria-valuenow="50"' in page
    first, second = page.split('class="problem-row"')[1:]
    for value in (
        "problem",
        "Paper bookings overlap.",
        'Studio <a href="#component-ledger">ledger</a>',
        "Reserve a firing window",
        'class="pill tone-amber">testing',
        "Potters will reserve ahead.",
        'class="chip"><a href="#component-desk"',
        'class="chip"><a href="#decision-KLA-ADR-0018"',
    ):
        assert value in first
    assert "opportunity" in second and "No solutions recorded" in second and "Reserve a firing window" not in second
    for value in (
        'class="card-grid audience"',
        "For whom",
        "What it is not",
        "Studio lead",
        "2032-05-05",
        'data-filter="status"',
        'data-status="testing"',
        'tone-amber">Testing',
    ):
        assert value in page


def test_flow_and_privacy_fields_are_in_the_static_page(tmp_path: Path) -> None:
    example(tmp_path)
    html = GEN.Page(GEN.checked(tmp_path)).architecture()
    assert 'class="flow-grid"><article class="card flow-card"' in html
    assert 'data-step="desk ledger"' in html and 'tone-red">risk' in html and "<dt>Total</dt>" in html
    assert 'data-privacy="fact-KLA-PD-8"' in html and 'aria-controls="fact-KLA-PD-8"' in html
    assert 'class="matrix-cell tone-red">Two weeks' in html and 'class="matrix-cell tone-amber">Unknown' in html
    fields = html.split('class="privacy-detail"', 1)[1].split("</tr>", 1)[0]
    for value in ("Contact", "Confirm a slot", "Potters", "Technicians", "One week", "Studio access", "Member form"):
        assert value in fields


def test_component_detail_includes_connections_holding_and_source_sections(tmp_path: Path) -> None:
    example(tmp_path)
    path = tmp_path / "docs/architecture/components/desk.md"
    path.write_text(path.read_text() + "\n## Where it runs\n\nStudio kiosk.\n\n## Code\n\nstudio.py\n")
    page = GEN.Page(GEN.checked(tmp_path)).architecture()
    detail = page.split('id="component-desk"', 1)[1].split("</article>", 1)[0]
    for value in (
        'tone-green">ok',
        "code",
        "2031-11-05",
        "Workshop",
        "Requests a slot via HTTPS",
        "Records reservation via SQL",
        "KLA-ADR-0018",
        "KLA-QG-5",
        "KLA-PD-8",
        "Two weeks",
        'tone-red">violates',
        "KLA-OQ-4",
        "studio.py",
        "Runbook",
    ):
        assert value in detail
    assert detail.count("Studio kiosk.") == 1 and detail.index("Studio kiosk.") < detail.index("What it does")


def test_decision_compares_like_scaled_drawings_and_driver_scores(tmp_path: Path) -> None:
    example(tmp_path)
    page = GEN.Page(GEN.checked(tmp_path)).decisions()
    assert '<th scope="col">Due</th>' in page and 'data-label="Due"><div>2032-04-23' in page
    assert '<dt>Drivers</dt><dd><span class="chip">' in page
    assert 'class="pill tone-amber">p</span> Occupies a booking slot' in page and "Review" in page
    boxes = re.findall(r'<figure data-impact="(?:before|after)">.*?<svg [^>]*viewBox="([^"]+)"', page, re.S)
    assert len(boxes) == 2 and boxes[0] == boxes[1]


@pytest.mark.parametrize(
    ("file", "old", "new", "kind"),
    [
        ("README.md", "project:", "projekat:", "mixed-language"),
        ("architecture/components/desk.md", "code", "kod", "mixed-language"),
        ("README.md", "owner:", "invented:", "unknown-field"),
        ("architecture/components/desk.md", "zone: Workshop", "", "missing-field"),
        ("architecture/runtime.md", "status: risk", "status: late", "invalid-value"),
        ("architecture/runtime.md", "desk, ledger", "desk, missing", "unknown-reference"),
        ("adr/0018-reminders.md", "KLA-ADR-0018", "OUTSIDE-ADR-0018", "wrong-prefix"),
        ("adr/0018-reminders.md", "KLA-ADR-0018", "KLA-ADR-3", "invalid-id"),
        ("product/vision.md", "KLA-QG-6", "KLA-QG-5", "duplicate-id"),
        ("product/vision.md", "status: violated", "status: &alias violated", "yaml"),
        ("architecture/components/desk.md", "retention: Two weeks", "retention: [1,2]", "invalid-value"),
        ("adr/0018-reminders.md", "[p, Occupies", "[a, Occupies", "invalid-value"),
    ],
)
def test_errors_fail_before_writing(tmp_path: Path, file: str, old: str, new: str, kind: str) -> None:
    example(tmp_path)
    path = tmp_path / "docs" / file
    src = path.read_text()
    assert old in src
    path.write_text(src.replace(old, new))
    check = cli("check", tmp_path)
    assert check.returncode == 1
    issues = json.loads(check.stdout)
    assert any(i["code"] == kind and i["file"] == "docs/" + file and i["line"] >= 1 for i in issues["errors"])
    assert cli(tmp_path).returncode == 1
    assert (tmp_path / "docs/index.html").exists() == (kind == "unknown-reference")
    assert not (tmp_path / "docs/diagrams").exists()


def test_unknown_component_is_both_an_error_and_a_disagreement(tmp_path: Path) -> None:
    example(tmp_path)
    path = tmp_path / "docs/adr/0018-reminders.md"
    path.write_text(path.read_text().replace("components: [desk]", "components: [shelf]"))
    book = GEN.checked(tmp_path)
    assert any(i["code"] == "unknown-reference" and i["message"] == "shelf" for i in book.errors)
    assert any(c["kind"] == "changes a decision" and "shelf" in c["what"] for c in book.cards)

    assert cli(tmp_path).returncode == 1
    page = (tmp_path / "docs/index.html").read_text()
    assert "Decision names an unknown component" in page and "Errors · 1" in page


def test_mermaid_ownership_positions_and_determinism(tmp_path: Path) -> None:
    example(tmp_path)
    manual = put(tmp_path, "diagrams/context.md", "# Kept by hand\n")
    write(
        tmp_path,
        "diagrams/layout.md",
        """
zones: {Workshop: {x: 70, y: 92, w: 280, h: 120}}
nodes: {desk: {x: 82, y: 108}}
links: {desk>ledger: {x: 357, y: 144}}
""",
    )
    assert cli(tmp_path).returncode == 0
    html = (tmp_path / "docs/index.html").read_text()
    assert 'class="arch-svg nested down manual"' in html and 'data-x="70"' in html and 'x="357" y="144"' in html
    container = manual.with_name("container.md")
    flow = manual.with_name("flow-book-a-firing.md")
    assert "subgraph" in container.read_text() and "db_ledger" in container.read_text()
    assert 'usr_potter -->|"1. Select an open slot."| svc_desk' in flow.read_text()
    assert manual.read_text() == "# Kept by hand\n"
    for p in (container, flow):
        assert (
            p.read_text().splitlines()[0].startswith("<!-- Generated")
            and "architecture/components/" in p.read_text().splitlines()[0]
        )
    stamp = flow.stat().st_mtime_ns
    assert json.loads(cli(tmp_path).stdout)["changed"] is False and flow.stat().st_mtime_ns == stamp
    assert cli(tmp_path, "--check").returncode == 0
    manual.unlink()
    runtime = tmp_path / "docs/architecture/runtime.md"
    runtime.write_text(runtime.read_text().replace("Book a firing", "Fire stoneware"))
    assert cli(tmp_path).returncode == 0
    assert not flow.exists() and flow.with_name("flow-fire-stoneware.md").exists()
    assert (
        "svc_project" in manual.read_text()
        and "usr_potter" in manual.read_text()
        and "db_ledger" not in manual.read_text()
    )


@pytest.mark.skipif(CHROME is None, reason="needs Chrome or Chromium")
def test_notebook_navigation_in_chrome(tmp_path: Path) -> None:
    example(tmp_path)
    with (tmp_path / "docs/product/features/README.md").open("a") as features:
        features.write("| Loan tools | Planned |\n")
    assert cli(tmp_path).returncode == 0
    path = tmp_path / "docs/index.html"
    script = """
<script>
const q = s => document.querySelector(s);
const count = s => document.querySelectorAll(s).length;
const click = s => q(s).dispatchEvent(new MouseEvent("click", {bubbles:true, cancelable:true}));
const navigate = id => { location.hash=id; window.dispatchEvent(new Event("hashchange")); };
const visible = el => !!el.getClientRects().length;
let out = [q(".view.active").id, visible(q("[data-pick=desk]")), !visible(q("[data-summary=desk]"))];
click('.node-link[href="#summary-desk"]');
const panel = q(".summary.active");
out.push(panel.dataset.summary, visible(panel), panel.querySelector(".pill").textContent,
  ["Coordinates the studio", "code", "2031-11-05", "KLA-QG-5", "KLA-ADR-0018", "KLA-OQ-4"]
    .every(t => panel.innerText.includes(t)), panel.querySelector('a[href="#component-desk"]') !== null);
q('[data-step="desk ledger"]').focus();
out.push(count(".comp.selected"), q('.comp[data-k="ledger"]').classList.contains("selected"));
click('[data-step="potter desk"]');
out.push(q('.comp[data-k="potter"]').classList.contains("selected"));
click("[data-privacy] td");
out.push(visible(q(".privacy-detail")), q("[data-privacy] a").getAttribute("aria-expanded"));
navigate("component-desk"); out.push(q(".detail.active").id);
navigate("decisions"); const filter = q("#decisions [data-filter=status]"); filter.value = "proposed";
filter.dispatchEvent(new Event("change"));
out.push(count("#decisions tr[data-status]:not([hidden])"), !q("#why tr[data-status]").hidden);
navigate("decision-KLA-ADR-0018");
const frames = [...document.querySelectorAll(".comparison svg")].map(s => s.getBoundingClientRect());
out.push(frames[0].width > 0 && frames[0].width === frames[1].width && frames[0].height === frames[1].height);
navigate("why"); const featureFilter = q("#why [data-filter=status]"); featureFilter.value = "planned";
featureFilter.dispatchEvent(new Event("change"));
out.push(q("#why tr[data-status=testing]").hidden, !q("#why tr[data-status=planned]").hidden,
  count("#decisions tr[data-status]:not([hidden])") === 1);
navigate("check"); out.push(q(".view.active").id);
const phone = document.createElement("iframe");
phone.style.cssText = "width:400px;height:800px;border:0";
phone.onload = () => {
  const doc = phone.contentDocument, box = el => el.getBoundingClientRect();
  out.push(box(phone).width === 400,
    doc.documentElement.scrollWidth <= doc.documentElement.clientWidth,
    Array.from(doc.querySelectorAll(".view, .detail, .privacy-detail")).every(el => box(el).height > 0),
    box(doc.querySelector(".filters")).height > 0);
  const nativeFilter = doc.querySelector("#why [data-filter=status]");
  nativeFilter.value = "planned";
  out.push(box(doc.querySelector("#why tr[data-status=testing]")).height === 0,
    box(doc.querySelector("#why tr[data-status=planned]")).height > 0);
  document.body.insertAdjacentHTML("beforeend", '<pre id="result">'+JSON.stringify(out)+'</pre>');
};
phone.srcdoc = SOURCE_WITHOUT_SCRIPT;
document.body.append(phone);
</script>"""
    source = path.read_text()
    no_script = re.sub(r"<script>.*?</script>", "", source, flags=re.S)
    script = script.replace("SOURCE_WITHOUT_SCRIPT", json.dumps(no_script))
    path.write_text(source.replace("</body>", script + "</body>"))
    assert CHROME
    done = subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            f"--user-data-dir={tmp_path / 'profile'}",
            "--virtual-time-budget=2000",
            "--dump-dom",
            path.as_uri() + "#architecture",
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )
    # The script's own source holds the same tag, so only a result outside a script counts.
    found = re.findall(r'<pre id="result">([^<]+)</pre>', re.sub(r"<script>.*?</script>", "", done.stdout, flags=re.S))
    assert found, done.stderr[-1000:]
    assert json.loads(found[-1]) == [
        "architecture",
        True,
        True,
        "desk",
        True,
        "ok",
        True,
        True,
        2,
        True,
        True,
        True,
        "true",
        "component-desk",
        1,
        True,
        True,
        True,
        True,
        True,
        "check",
        True,
        True,
        True,
        True,
        True,
        True,
    ]


def test_unmeasured_outcome_boundary_dates_and_missing_header(tmp_path: Path) -> None:
    example(tmp_path)
    doc = tmp_path / "docs/product/vision.md"
    doc.write_text(doc.read_text().replace("  today: 19\n", "").replace("2032-05-05", "2032-05-18"))
    doc = tmp_path / "docs/architecture/components/desk.md"
    from datetime import date, timedelta

    day = date.fromisoformat("2032-05-18") - timedelta(days=90)
    doc.write_text(doc.read_text().replace("2031-11-05", str(day)))
    codes = {w["code"] for w in GEN.checked(tmp_path).warnings}
    assert "unmeasured-outcome" in codes and not {"stale-component", "overdue-question"} & codes
    put(tmp_path, "architecture/personal-data.md", "A line of prose.\n")
    assert any(i["code"] == "missing-header" for i in GEN.checked(tmp_path).errors)


def test_prose_references_and_decision_disagreement(tmp_path: Path) -> None:
    example(tmp_path)
    file = tmp_path / "docs/adr/0018-reminders.md"
    file.write_text(file.read_text() + "\nRevisit KLA-ADR-0017. Ask about KLA-OQ-999.\n")
    book = GEN.checked(tmp_path)
    assert any(c["reason"] == "Uses a superseded decision" and c["file"] == "adr/0018-reminders.md" for c in book.cards)
    (error,) = book.errors
    assert error["message"] == "KLA-OQ-999" and error["line"] == len(file.read_text().splitlines())


def test_hand_diagram_protects_source_behind_symlink(tmp_path: Path) -> None:
    example(tmp_path)
    external = tmp_path / "hand.md"
    external.write_text("A personal drawing\n")
    folder = tmp_path / "docs/diagrams"
    folder.mkdir()
    (folder / "context.md").symlink_to(external)
    assert cli(tmp_path).returncode == 0
    assert (folder / "context.md").is_symlink() and external.read_text() == "A personal drawing\n"


def test_html_escapes_content_across_all_views(tmp_path: Path) -> None:
    example(tmp_path)
    replacements = {
        "README.md": ["Kiln Atlas", "Workshop council"],
        "product/vision.md": ["Slot confirmation", "Paper bookings overlap.", "Reserve a firing window"],
        "architecture/components/desk.md": ["Booking desk", "Records reservation via SQL"],
        "architecture/personal-data.md": ["Studio alias", "Confirm a slot"],
        "architecture/runtime.md": ["Book a firing", "Select an open slot."],
        "architecture/risks.md": ["Old booking slips"],
        "adr/0018-reminders.md": ["Keep a reminder queue", "Send on reservation", "Occupies a booking slot"],
    }
    for file, labels in replacements.items():
        path = tmp_path / "docs" / file
        text = path.read_text()
        for label in labels:
            text = text.replace(label, label + " <probe>")
        path.write_text(text)
    with (tmp_path / "docs/product/vision.md").open("a") as stream:
        stream.write("\n[External](https://example.org/) and [malformed](javascript:invalid).\n")
    html = GEN.content(tmp_path, generate=True).decode()
    assert "<probe>" not in html and "&lt;probe&gt;" in html
    for labels in replacements.values():
        for label in labels:
            assert label + " &lt;probe&gt;" in html
    assert not any(re.match(r"^(?:\w+:|//)", u) for u in Structure(html).urls)
    container = (tmp_path / "docs/diagrams/container.md").read_text()
    assert "<probe>" not in container and "#60;probe#62;" in container
