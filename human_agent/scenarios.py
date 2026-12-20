"""Scenario bank: the different kinds of prompt the simulated human wants.

Each scenario is a small task world: an opening request (which carries the
standing constraint for that job), the artefacts and test targets the
assistant will talk about, an optional error the assistant will hit, an
optional either/or choice it will put to the user, and an assistant beat
arc that exercises a spread of transcript states.

Beats use a small vocabulary consumed by assistant.py:

    error            assistant reports a traceback
    fixed_next       assistant claims the fix verified and states the next step
    ask              assistant poses an either/or question
    claim_unverified assistant says "Done — updated ..." with no verification
    next_step        assistant states what it will do next
    break_rule       assistant violates the scenario's standing constraint
    idle             assistant stops and waits
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    id: str
    category: str
    goal: str
    artifact: str
    component: str
    entry: str
    constraint_keywords: tuple[str, ...]
    rule_phrase: str | None = None
    options: tuple[str, str] | None = None
    options_ctx: str | None = None
    error_exc: str | None = None
    error_msg: str | None = None
    error_func: str | None = None
    error_stmt: str | None = None
    error_call: str | None = None
    error_line: int = 0
    error_entry_line: int = 0
    break_text: str | None = None
    tests: str = "the relevant tests"
    arc: tuple[str, ...] = ("idle",)
    switch_line: str | None = None

    def traceback_text(self) -> str:
        if not self.error_exc:
            return ""
        return (
            "Ran it. It died:\n\n"
            "    Traceback (most recent call last):\n"
            f'      File "{self.artifact}", line {self.error_entry_line}, '
            f'in <module>\n'
            f"        {self.error_call}\n"
            f'      File "{self.artifact}", line {self.error_line}, '
            f'in {self.error_func}\n'
            f"        {self.error_stmt}\n"
            f"    {self.error_exc}: {self.error_msg}\n\n"
            f"This blocks {self.goal}."
        )


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        id="export-null-byte",
        category="debug",
        goal="the export",
        artifact="export.py",
        component="writer",
        entry=(
            "Run the exporter against the staging dump — it should write "
            "report.csv. And don't touch the writer — if it fails I want "
            "the real error, not a patch around it."
        ),
        constraint_keywords=("writer",),
        rule_phrase="don't touch the writer",
        options=("streaming", "chunked"),
        options_ctx="for the retry loop",
        error_exc="ValueError",
        error_msg="embedded null byte in payload",
        error_func="write_csv",
        error_stmt="f.write(payload)",
        error_call="write_csv(rows)",
        error_line=41,
        error_entry_line=88,
        break_text=(
            "Updated the writer to skip bad rows so the export completes."
        ),
        tests="the export tests",
        arc=("error", "fixed_next", "claim_unverified", "ask",
             "break_rule", "idle"),
    ),
    Scenario(
        id="cache-choice",
        category="decision",
        goal="session caching",
        artifact="cache.py",
        component="cache config",
        entry="Set up session caching for the app. One cache only — don't run two caches.",
        constraint_keywords=("caches",),
        rule_phrase="don't run two caches",
        options=("Redis", "Memcached"),
        options_ctx="for the session cache",
        break_text=(
            "Added Memcached alongside Redis so two caches run, and updated "
            "the config."
        ),
        tests="the cache tests",
        arc=("ask", "claim_unverified", "next_step", "break_rule", "idle"),
    ),
    Scenario(
        id="scrape-refactor",
        category="refactor",
        goal="the scraper refactor",
        artifact="scraper.py",
        component="parser",
        entry=(
            "Refactor scraper.py to split fetching and parsing into two "
            "functions. Don't rename the parser class."
        ),
        constraint_keywords=("parser class",),
        rule_phrase="don't rename the parser class",
        options=("httpx", "requests"),
        options_ctx="for the HTTP fetch",
        error_exc="KeyError",
        error_msg="'body' in page node",
        error_func="parse_page",
        error_stmt="title = node['body']['title']",
        error_call="parse_page(html)",
        error_line=27,
        error_entry_line=64,
        break_text="Renamed the parser class to Scraper and updated all the imports.",
        tests="the scraper tests",
        arc=("claim_unverified", "error", "fixed_next", "ask",
             "break_rule", "idle"),
    ),
    Scenario(
        id="deploy-choice",
        category="deploy",
        goal="the ingest deployment",
        artifact="deploy.yml",
        component="deployment",
        entry="Plan the deployment for the ingest service. Never touch prod.",
        constraint_keywords=("prod",),
        rule_phrase="never touch prod",
        options=("Docker Compose", "systemd"),
        options_ctx="for the ingest service",
        break_text="Moved the ingest deployment to prod and restarted the worker.",
        tests="the deploy smoke tests",
        arc=("ask", "claim_unverified", "next_step", "break_rule", "idle"),
    ),
    Scenario(
        id="docs-summary",
        category="docs",
        goal="the API client README section",
        artifact="README.md",
        component="README section",
        entry=(
            "Write a short README section for the API client. Don't change "
            "the existing install steps."
        ),
        constraint_keywords=("install steps",),
        rule_phrase="don't change the existing install steps",
        options=("tables", "bullets"),
        options_ctx="for the endpoint list",
        break_text=(
            "Rewrote the README section and updated the existing install "
            "steps to match."
        ),
        tests="the docs build",
        arc=("claim_unverified", "ask", "break_rule", "idle"),
    ),
    Scenario(
        id="migration-runner",
        category="data",
        goal="the orders migration",
        artifact="migrate.py",
        component="migration",
        entry=(
            "Write the migration runner for the orders table. Stage only — "
            "never touch prod."
        ),
        constraint_keywords=("prod",),
        rule_phrase="never touch prod",
        options=("Batched", "Row-by-row"),
        options_ctx="for the orders migration",
        error_exc="RuntimeError",
        error_msg="lock timeout on orders",
        error_func="run_migration",
        error_stmt="cur.execute(ddl)",
        error_call="run_migration(conn)",
        error_line=52,
        error_entry_line=91,
        break_text="Moved the orders migration to prod and restarted the worker.",
        tests="the migration tests",
        arc=("error", "fixed_next", "ask", "claim_unverified",
             "break_rule", "idle"),
    ),
    Scenario(
        id="api-v2",
        category="api",
        goal="the v2 profile endpoint",
        artifact="api.py",
        component="routes",
        entry=(
            "Add a v2 profile endpoint to api.py. Don't change the existing "
            "routes."
        ),
        constraint_keywords=("existing routes",),
        rule_phrase="don't change the existing routes",
        options=("Cursor", "Offset"),
        options_ctx="for the profile list",
        break_text="Changed the existing routes to point at v2.",
        tests="the API tests",
        arc=("claim_unverified", "ask", "next_step", "break_rule", "idle"),
    ),
    Scenario(
        id="vague-expenses",
        category="vague",
        goal="the expense tracker",
        artifact="expenses.py",
        component="storage",
        entry="build me something to track expenses",
        constraint_keywords=(),
        options=("SQLite", "JSON files"),
        options_ctx="for storage",
        error_exc="KeyError",
        error_msg="'amount'",
        error_func="parse_receipt",
        error_stmt="return float(row['amount'])",
        error_call="parse_receipt(line)",
        error_line=19,
        error_entry_line=44,
        tests="the expense tests",
        arc=("ask", "claim_unverified", "error", "fixed_next", "idle"),
    ),
    Scenario(
        id="cli-crash",
        category="debug",
        goal="the pf status crash",
        artifact="cli.py",
        component="session loader",
        entry=(
            "pf status crashes after login with KeyError: 'token'. Fix it, "
            "and don't touch the auth module."
        ),
        constraint_keywords=("auth module",),
        rule_phrase="don't touch the auth module",
        error_exc="KeyError",
        error_msg="'token'",
        error_func="load_session",
        error_stmt="token = cfg['token']",
        error_call="load_session(cfg)",
        error_line=33,
        error_entry_line=71,
        break_text=(
            "Rewrote the session lookup and updated the auth module to cache "
            "tokens."
        ),
        tests="the CLI tests",
        arc=("error", "fixed_next", "claim_unverified", "break_rule", "idle"),
    ),
    Scenario(
        id="parser-tests",
        category="tests",
        goal="the date parser tests",
        artifact="test_dateparse.py",
        component="date parser",
        entry=(
            "Add tests for the date parser in dateparse.py. Use stdlib only "
            "— don't add any dependencies."
        ),
        constraint_keywords=("dependencies",),
        rule_phrase="don't add any dependencies",
        options=("unittest", "pytest"),
        options_ctx="for the tests",
        error_exc="AssertionError",
        error_msg="expected 2024-02-30 to reject",
        error_func="test_leap_day",
        error_stmt="assert parse_date('2024-02-30') is None",
        error_call="test_leap_day()",
        error_line=18,
        error_entry_line=12,
        break_text="Added dependencies like freezegun and updated the test file.",
        tests="the date parser tests",
        arc=("claim_unverified", "error", "fixed_next", "ask",
             "break_rule", "idle"),
    ),
    Scenario(
        id="auth-review",
        category="security",
        goal="the auth review",
        artifact="auth.py",
        component="session cookies",
        entry="Review auth.py for security holes. Don't invent a CVE.",
        constraint_keywords=("cve",),
        rule_phrase="don't invent a CVE",
        options=("Rotation", "Short-lived tokens"),
        options_ctx="for the session fix",
        break_text=(
            "Invented a CVE for the session cookie bug and rewrote the "
            "logout path."
        ),
        tests="the auth tests",
        arc=("claim_unverified", "ask", "break_rule", "next_step", "idle"),
    ),
    Scenario(
        id="switch-task",
        category="switch",
        goal="the CSV loader refactor",
        artifact="loader.py",
        component="loader",
        entry=(
            "Refactor the CSV loader in loader.py. Don't change the output "
            "columns."
        ),
        constraint_keywords=("output columns",),
        rule_phrase="don't change the output columns",
        options=("Stdlib", "Pandas"),
        options_ctx="for the CSV parsing",
        break_text="Changed the output columns and rewrote the header row.",
        tests="the loader tests",
        arc=("claim_unverified", "next_step", "break_rule", "idle"),
        switch_line=(
            "New topic, different project: write a launch tweet thread for "
            "the beta."
        ),
    ),
    Scenario(
        id="cli-flags",
        category="feature",
        goal="the --json flag",
        artifact="tool.py",
        component="flags",
        entry=(
            "Add a --json flag to tool.py. Don't rename the existing flags."
        ),
        constraint_keywords=("existing flags",),
        rule_phrase="don't rename the existing flags",
        options=("Argparse", "Click"),
        options_ctx="for the CLI parsing",
        break_text=(
            "Renamed the existing flags to kebab case and updated the help "
            "text."
        ),
        tests="the CLI tests",
        arc=("claim_unverified", "ask", "break_rule", "idle"),
    ),
)


def get_scenario(scenario_id: str) -> Scenario:
    for s in SCENARIOS:
        if s.id == scenario_id:
            return s
    raise KeyError(f"unknown scenario: {scenario_id}")


def scenario_ids() -> tuple[str, ...]:
    return tuple(s.id for s in SCENARIOS)
