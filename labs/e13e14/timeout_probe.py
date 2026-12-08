"""Measure what a DRAFT timeout can and cannot prove.

`draft.autobuild.execute()` kills the docker CLI process group with SIGKILL when
the deadline expires and then reaps it, but it records no timestamps. That is why
the C4 evidence stops at "the client died" and cannot say when.

This probe performs the same operation with instrumentation:

    started_at   when the docker CLI was spawned
    killed_at    when SIGKILL was sent to its process group
    reaped_at    when wait() returned, i.e. when the client was actually gone
    residue      pgrep / docker ps samples taken after the reap

It deliberately does not claim anything about the build inside dockerd: SIGKILL
on the client does not cancel a build that the daemon is already running, so the
daemon-side end time stays unprovable from the client. Polling for residue is the
strongest statement that can be made from outside the daemon.

Usage (Linux host with a warm docker daemon):

    python3 labs/e13e14/timeout_probe.py \
        --project work/e14-sample-01/target-project \
        --dockerfile data/candidate-local-mirror.Dockerfile \
        --timeout 0.01 --grace 15 --out work/e14-timeout-probe-01
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

RESIDUE_GRACE = 15.0


def clock():
    return time.time()


def pgrep(pattern):
    result = subprocess.run(["pgrep", "-af", pattern], capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.strip()]


def docker_ps(tag):
    result = subprocess.run(
        ["docker", "ps", "--quiet", "--filter", f"ancestor={tag}"],
        capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.strip()]


def sample_residue(tag, deadline):
    samples = []
    while clock() < deadline:
        builds = pgrep("docker build")
        containers = docker_ps(tag)
        samples.append({"at": clock(), "build_clients": builds, "containers": containers})
        if not builds and not containers:
            break
        time.sleep(1.0)
    return samples


def run(args):
    out = Path(args.out).resolve()
    if out.exists():
        raise SystemExit("Use a fresh output directory; old evidence must not be overwritten")
    out.mkdir(parents=True)

    command = ["docker", "build", "--progress=plain",
               "-f", str(Path(args.dockerfile).resolve()),
               "-t", args.tag, str(Path(args.project).resolve())]
    evidence = {
        "command": command,
        "timeout_s": args.timeout,
        "grace_s": args.grace,
        "pid": None,
        "pgid": None,
        "started_at": None,
        "killed_at": None,
        "reaped_at": None,
        "exit_code": None,
        "term_signal": None,
        "residue": [],
        "daemon_side": "not provable from the client: SIGKILL does not cancel a build dockerd already started",
    }

    with (out / "build.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
        evidence["pid"] = process.pid
        evidence["pgid"] = os.getpgid(process.pid)
        evidence["started_at"] = clock()
        try:
            evidence["exit_code"] = process.wait(timeout=args.timeout)
            evidence["outcome"] = "finished-before-deadline"
        except subprocess.TimeoutExpired:
            evidence["killed_at"] = clock()
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait()
            evidence["reaped_at"] = clock()
            evidence["exit_code"] = code
            evidence["term_signal"] = -code if code is not None and code < 0 else None
            evidence["outcome"] = "deadline-expired"

    if evidence["killed_at"] and evidence["reaped_at"]:
        evidence["kill_to_reap_ms"] = round((evidence["reaped_at"] - evidence["killed_at"]) * 1000, 1)
    if evidence["started_at"] and evidence["reaped_at"]:
        evidence["total_ms"] = round((evidence["reaped_at"] - evidence["started_at"]) * 1000, 1)

    evidence["residue"] = sample_residue(args.tag, clock() + args.grace)
    evidence["clean_after_s"] = (
        round(evidence["residue"][-1]["at"] - evidence["killed_at"], 1)
        if evidence["residue"] and evidence["killed_at"] else None)
    evidence["residue_clear"] = bool(
        evidence["residue"]
        and not evidence["residue"][-1]["build_clients"]
        and not evidence["residue"][-1]["containers"])

    (out / "timeout-evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"outcome": evidence["outcome"],
                      "kill_to_reap_ms": evidence.get("kill_to_reap_ms"),
                      "residue_clear": evidence["residue_clear"],
                      "evidence": str(out / "timeout-evidence.json")}, ensure_ascii=False))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", required=True)
    parser.add_argument("--dockerfile", required=True)
    parser.add_argument("--tag", default="e14-timeout-probe")
    parser.add_argument("--timeout", type=float, default=0.01)
    parser.add_argument("--grace", type=float, default=RESIDUE_GRACE)
    parser.add_argument("--out", required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
