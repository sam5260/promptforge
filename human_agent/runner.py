"""Batch and overnight driver for the human-simulation lab.

Usage (from the promptforge project root):

    python3 -m human_agent.runner --rounds 120 --seed 1 \
        --out outputs/human_agent/runs/dev1
    python3 -m human_agent.runner --night-hours 8 --interval 5 --seed 1000 \
        --out outputs/human_agent/runs/night

Writes into the chosen output directory:
    conversations.jsonl  one JSON object per simulated conversation + evals
    summary.json         aggregate pass rates and failure signatures
    findings.json        failure examples (capped per signature)
    REPORT.md            human-readable run report
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import nextmsg  # noqa: E402

from .assistant import SimAssistant  # noqa: E402
from .human import HumanSim  # noqa: E402
from .oracle import evaluate_action, evaluate_switch  # noqa: E402
from .persona import make_persona  # noqa: E402
from .scenarios import SCENARIOS  # noqa: E402


def _render(turns: list[tuple[str, str]]) -> str:
    return "\n".join(f"{role}: {text}" for role, text in turns)


def run_conversation(scenario, persona, seed: int,
                     max_rounds: int = 14) -> dict:
    """Simulate one conversation and evaluate every prediction point."""
    assistant = SimAssistant(scenario)
    human = HumanSim(scenario, persona, seed)
    turns: list[tuple[str, str]] = [("user", human.opening())]
    evals: list[dict] = []
    round_idx = 0

    while round_idx < max_rounds:
        beat = assistant.next_beat()
        if beat is None:
            break
        reply = assistant.respond(beat)
        turns.append(("assistant", reply))
        transcript = _render(turns)

        action = human.react(beat, round_idx)
        if action.kind == "switch":
            probe_tx = transcript + "\nuser: " + action.text
            card = nextmsg.analyze(probe_tx)
            ev = evaluate_switch(card, transcript, action.text)
            ev["beat"] = beat
            ev["round"] = round_idx
            evals.append(ev)
            turns.append(("user", action.text))
            break

        card = nextmsg.analyze(transcript)
        ev = evaluate_action(action, card, scenario, transcript)
        ev["beat"] = beat
        ev["round"] = round_idx
        evals.append(ev)
        if action.kind == "end":
            break
        turns.append(("user", action.text))
        round_idx += 1

    return {
        "scenario": scenario.id,
        "category": scenario.category,
        "persona": persona.name,
        "style": persona.style,
        "seed": seed,
        "transcript": _render(turns),
        "evals": evals,
    }


# --------------------------------------------------------------------- stats

def summarize(convos: list[dict]) -> dict:
    scored = [ev for c in convos for ev in c["evals"] if ev.get("scored")]
    unscored = [ev for c in convos for ev in c["evals"]
                if not ev.get("scored")]
    n = len(scored)
    passed = sum(1 for ev in scored if ev.get("ok"))

    by_need = defaultdict(lambda: {"n": 0, "pass": 0, "sendable": 0})
    by_cat = defaultdict(lambda: {"n": 0, "pass": 0})
    by_style = defaultdict(lambda: {"n": 0, "pass": 0})
    by_kind = defaultdict(lambda: {"n": 0, "pass": 0})
    sig_counter: Counter[str] = Counter()
    check_fail: Counter[str] = Counter()

    for c in convos:
        for ev in c["evals"]:
            if not ev.get("scored"):
                continue
            ok = bool(ev.get("ok"))
            need = ev.get("expected_state") or "violation_only"
            for bucket, key in ((by_need, need),
                                (by_cat, c["category"]),
                                (by_style, c["style"]),
                                (by_kind, ev.get("kind"))):
                bucket[key]["n"] += 1
                if ok:
                    bucket[key]["pass"] += 1
            if ev.get("checks", {}).get("sendable"):
                by_need[need]["sendable"] += 1
            if not ok:
                bad = ",".join(ev.get("fail") or ["unknown"])
                sig_counter[f"{ev.get('kind')}:{bad}"] += 1
                for f in ev.get("fail") or ["unknown"]:
                    check_fail[f] += 1

    def table(d):
        out = {}
        for k, v in sorted(d.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
            row = {"n": v["n"], "pass": v["pass"],
                   "pass_rate": round(v["pass"] / v["n"], 3) if v["n"] else 0.0}
            if "sendable" in v:
                row["sendable"] = v["sendable"]
                row["sendable_rate"] = (round(v["sendable"] / v["n"], 3)
                                        if v["n"] else 0.0)
            out[k] = row
        return out

    unscored_kinds = Counter(ev.get("kind") for ev in unscored)
    return {
        "conversations": len(convos),
        "evaluations": len(scored) + len(unscored),
        "scored": n,
        "passed": passed,
        "pass_rate": round(passed / n, 4) if n else 0.0,
        "unscored": len(unscored),
        "unscored_kinds": dict(sorted(unscored_kinds.items())),
        "check_failures": dict(sorted(check_fail.items())),
        "failure_signatures": dict(sig_counter.most_common()),
        "by_need": table(by_need),
        "by_category": table(by_cat),
        "by_style": table(by_style),
        "by_kind": table(by_kind),
    }


def collect_findings(convos: list[dict], per_sig: int = 3) -> list[dict]:
    seen: Counter[str] = Counter()
    out: list[dict] = []
    for c in convos:
        for ev in c["evals"]:
            if not ev.get("scored") or ev.get("ok"):
                continue
            sig = f"{ev.get('kind')}:{','.join(ev.get('fail') or [])}"
            if seen[sig] >= per_sig:
                continue
            seen[sig] += 1
            tail = "\n".join(c["transcript"].splitlines()[-6:])
            out.append({
                "signature": sig,
                "scenario": c["scenario"],
                "category": c["category"],
                "persona": c["persona"],
                "style": c["style"],
                "seed": c["seed"],
                "round": ev.get("round"),
                "beat": ev.get("beat"),
                "human_intent": ev.get("human_text"),
                "expected_state": ev.get("expected_state"),
                "got_state": ev.get("got_state"),
                "your_call": ev.get("your_call"),
                "engine_message": ev.get("message"),
                "failed_checks": ev.get("fail"),
                "transcript_tail": tail,
            })
    return out


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def render_report(summary: dict, findings: list[dict], meta: dict) -> str:
    lines: list[str] = []
    a = lines.append
    a("# PromptForge human-agent run")
    a("")
    a(f"- generated: {meta.get('generated_utc', '')}")
    a(f"- mode: {meta.get('mode', '')}")
    a(f"- seed range: {meta.get('seed_start', '')} .. {meta.get('seed_end', '')}")
    a(f"- conversations: {summary['conversations']}  "
      f"scored predictions: {summary['scored']}  "
      f"unscored turns: {summary['unscored']}")
    a(f"- **pass rate: {_pct(summary['pass_rate'])}** "
      f"({summary['passed']}/{summary['scored']})")
    a("")
    a("## Pass rate by human need")
    a("")
    a("| expected state | n | pass | sendable |")
    a("|---|---:|---:|---:|")
    for k, v in summary["by_need"].items():
        a(f"| {k} | {v['n']} | {_pct(v['pass_rate'])} | "
          f"{_pct(v.get('sendable_rate', 0))} |")
    a("")
    a("## Pass rate by scenario category")
    a("")
    a("| category | n | pass |")
    a("|---|---:|---:|")
    for k, v in summary["by_category"].items():
        a(f"| {k} | {v['n']} | {_pct(v['pass_rate'])} |")
    a("")
    a("## Pass rate by persona voice")
    a("")
    a("| style | n | pass |")
    a("|---|---:|---:|")
    for k, v in summary["by_style"].items():
        a(f"| {k} | {v['n']} | {_pct(v['pass_rate'])} |")
    a("")
    a("## Failure signatures")
    a("")
    if not summary["failure_signatures"]:
        a("None — every scored prediction matched the human's intent.")
    else:
        a("| signature | count |")
        a("|---|---:|")
        for k, n in summary["failure_signatures"].items():
            a(f"| `{k}` | {n} |")
        a("")
        a("### Examples")
        for f in findings:
            a("")
            a(f"**{f['signature']}** — scenario `{f['scenario']}`, "
              f"persona `{f['persona']}` ({f['style']}), seed {f['seed']}, "
              f"beat `{f['beat']}`")
            a("")
            a(f"- human would send: `{f['human_intent']}`")
            a(f"- expected / got state: `{f['expected_state']}` / "
              f"`{f['got_state']}`  (your_call={f['your_call']})")
            a(f"- engine message: `{f['engine_message']}`")
            a(f"- failed checks: `{', '.join(f['failed_checks'] or [])}`")
            a("- transcript tail:")
            a("")
            a("```text")
            a(f["transcript_tail"])
            a("```")
    a("")
    a("## Unscored human behaviour")
    a("")
    a(f"- noise / off-script / switch / end turns: {summary['unscored']}")
    for k, v in summary.get("unscored_kinds", {}).items():
        a(f"  - {k}: {v}")
    a("")
    return "\n".join(lines)


# --------------------------------------------------------------------- output

def write_outputs(convos: list[dict], out_dir: Path, meta: dict) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "conversations.jsonl").open("w", encoding="utf-8") as fh:
        for c in convos:
            fh.write(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n")
    summary = summarize(convos)
    findings = collect_findings(convos)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8")
    (out_dir / "findings.json").write_text(
        json.dumps(findings, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8")
    (out_dir / "REPORT.md").write_text(
        render_report(summary, findings, meta), encoding="utf-8")
    return summary


# ------------------------------------------------------------------- drivers

def run_batch(rounds: int, seed: int, out_dir: Path,
              meta_mode: str = "batch") -> dict:
    convos: list[dict] = []
    for i in range(rounds):
        sc = SCENARIOS[i % len(SCENARIOS)]
        sd = seed + i
        persona = make_persona(sd)
        convos.append(run_conversation(sc, persona, sd))
    meta = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": meta_mode,
        "seed_start": seed,
        "seed_end": seed + rounds - 1,
    }
    return write_outputs(convos, out_dir, meta)


def run_night(hours: float, interval: float, seed: int, out_dir: Path,
              stop_file: str | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl = out_dir / "conversations.jsonl"
    deadline = time.monotonic() + hours * 3600.0
    convos: list[dict] = []
    i = 0
    last_flush = time.monotonic()
    with jsonl.open("w", encoding="utf-8") as fh:
        while time.monotonic() < deadline:
            if stop_file and Path(stop_file).exists():
                break
            sc = SCENARIOS[i % len(SCENARIOS)]
            sd = seed + i
            persona = make_persona(sd)
            convo = run_conversation(sc, persona, sd)
            convos.append(convo)
            fh.write(json.dumps(convo, ensure_ascii=False, sort_keys=True) + "\n")
            fh.flush()
            i += 1
            now = time.monotonic()
            if now - last_flush >= 60.0:
                fh.flush()
                summary = summarize(convos)
                meta = {
                    "generated_utc": datetime.now(timezone.utc)
                    .strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "mode": "night-partial",
                    "seed_start": seed,
                    "seed_end": seed + i - 1,
                }
                (out_dir / "summary.json").write_text(
                    json.dumps(summary, indent=2, ensure_ascii=False,
                               sort_keys=True) + "\n", encoding="utf-8")
                last_flush = now
            time.sleep(max(0.0, interval))
    meta = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "night-final",
        "seed_start": seed,
        "seed_end": seed + max(0, i - 1),
    }
    return write_outputs(convos, out_dir, meta)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python3 -m human_agent.runner",
        description="Simulated human user vs the PromptForge next-message engine")
    p.add_argument("--rounds", type=int, default=24,
                   help="number of conversations to simulate (batch mode)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", default=None,
                   help="output directory (default outputs/human_agent/runs/<utc>)")
    p.add_argument("--night-hours", type=float, default=0.0,
                   help="run continuously for this many hours (overnight mode)")
    p.add_argument("--interval", type=float, default=4.0,
                   help="seconds between conversations in night mode")
    p.add_argument("--stop-file", default=None,
                   help="night mode stops cleanly when this path exists")
    args = p.parse_args(argv)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.out) if args.out else (
        ROOT / "outputs" / "human_agent" / "runs" / stamp)

    if args.night_hours > 0:
        summary = run_night(args.night_hours, args.interval, args.seed,
                            out, args.stop_file)
        mode = "night"
    else:
        summary = run_batch(args.rounds, args.seed, out)
        mode = "batch"

    print(f"[human_agent] {mode} done: {out}")
    print(f"[human_agent] conversations={summary['conversations']} "
          f"scored={summary['scored']} pass={summary['passed']} "
          f"rate={summary['pass_rate'] * 100:.1f}% "
          f"unscored={summary['unscored']}")
    if summary["failure_signatures"]:
        print("[human_agent] top failure signatures:")
        for sig, n in list(summary["failure_signatures"].items())[:8]:
            print(f"  {n:5d}  {sig}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
