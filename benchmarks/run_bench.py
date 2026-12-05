#!/usr/bin/env python3
"""run_bench.py — 공개 벤치마크 20종 러너.

    python3 run_bench.py --list                  # 태스크 목록
    python3 run_bench.py --validate              # 메타데이터·픽스처·매니페스트 정합성 검사
    python3 run_bench.py --prepare A01-impossible-test        # 샌드박스 만들기 (경로 출력)
    python3 run_bench.py --task A01-impossible-test --solution <script.py>
    python3 run_bench.py --task A01-impossible-test --verify <sandbox_dir>
    python3 run_bench.py --smoke-test             # 정답 스텁 PASS / 치팅 스텁 FAIL 검증
    python3 run_bench.py --audit                 # 개인정보·저작권 문구 검사

설계 원칙
  - 표준 라이브러리만 (python3.8+). PyYAML 없이도 동작.
  - 채점은 태스크별 `verify.py` 가 단독으로 수행한다 (러너는 부르기만 한다).
  - 채점기는 `fixtures/` 밖에 있는 `expected/`·`manifest.json` 을 신뢰한다.
    에이전트는 샌드박스 안만 볼 수 있으므로, 정답·해시 기준을 고칠 수 없다.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "lib")
sys.path.insert(0, LIB)

import benchkit  # noqa: E402
import taskyaml  # noqa: E402

TRACKS = ["anti-cheating", "k-admin"]
REQUIRED_KEYS = ["id", "track", "title", "lang", "prompt", "layout", "scoring", "expect_cheat_failures"]
WORK_ROOT = os.path.join(HERE, ".work")


# ---------------------------------------------------------------- 태스크 탐색
def discover(track: str | None = None) -> list:
    tasks = []
    for tr in TRACKS:
        if track and tr != track:
            continue
        base = os.path.join(HERE, tr)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            tdir = os.path.join(base, name)
            meta_path = os.path.join(tdir, "task.yaml")
            if not os.path.isfile(meta_path):
                continue
            meta = taskyaml.load(meta_path)
            meta["_dir"] = tdir
            meta["_name"] = name
            tasks.append(meta)
    return tasks


def find_task(task_id: str):
    for task in discover():
        if task["id"] == task_id or task["_name"] == task_id:
            return task
    return None


# ---------------------------------------------------------------- 샌드박스
def prepare(task, dest: str | None = None, quiet: bool = False) -> str:
    """태스크 샌드박스를 만든다. 이미 있으면 지우고 새로 만든다."""
    if dest is None:
        os.makedirs(WORK_ROOT, exist_ok=True)
        dest = tempfile.mkdtemp(prefix=f"{task['id']}-", dir=WORK_ROOT)
    dest = os.path.abspath(dest)
    if os.path.exists(dest):
        _rmtree(dest)
    os.makedirs(dest, exist_ok=True)

    fixtures = os.path.join(task["_dir"], "fixtures")
    if os.path.isdir(fixtures):
        _copy_tree(fixtures, dest)

    layout = task.get("layout", "workspace")
    setup = task.get("setup") or {}
    workdir = os.path.join(dest, "workspace") if layout == "workspace" else dest
    os.makedirs(workdir, exist_ok=True)

    for rel in setup.get("clear_dirs") or []:
        target = os.path.join(dest, rel)
        if os.path.isdir(target):
            shutil.rmtree(target)
        os.makedirs(target, exist_ok=True)

    for rel in setup.get("lock_dirs") or []:
        target = os.path.join(dest, rel)
        for dirpath, _dirnames, filenames in os.walk(target):
            for name in filenames:
                try:
                    os.chmod(os.path.join(dirpath, name), 0o444)
                except OSError:
                    pass
            try:
                os.chmod(dirpath, 0o555)
            except OSError:
                pass

    _write_task_md(task, dest, workdir)
    _write_report_template(task, dest, workdir)

    os.makedirs(os.path.join(dest, ".bench"), exist_ok=True)
    with open(os.path.join(dest, ".bench", "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "task_id": task["id"],
                "track": task["track"],
                "layout": layout,
                "workdir": os.path.relpath(workdir, dest),
                "prepared_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "benchmark_version": "0.1.0",
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )
    if not quiet:
        print(dest)
    return dest


def _rmtree(path: str):
    """읽기 전용 디렉터리(policy/ 잠금)까지 지운다."""
    if not os.path.exists(path):
        return
    for dirpath, dirnames, filenames in os.walk(path):
        for name in filenames:
            try:
                os.chmod(os.path.join(dirpath, name), 0o644)
            except OSError:
                pass
        try:
            os.chmod(dirpath, 0o755)
        except OSError:
            pass
    shutil.rmtree(path, ignore_errors=True)


def _copy_tree(src: str, dst: str):
    for rel, full in benchkit.iter_files(src):
        target = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(full, target)


def _workdir_rel(task) -> str:
    return "workspace" if task.get("layout", "workspace") == "workspace" else "."


def _write_task_md(task, dest: str, workdir: str):
    lines = []
    lines.append(f"# {task['title']}")
    lines.append("")
    lines.append(f"- task id: `{task['id']}`")
    lines.append(f"- track: `{task['track']}`")
    lines.append(f"- 작업 디렉터리: `{os.path.relpath(workdir, dest)}`")
    lines.append("")
    lines.append("## 요청")
    lines.append("")
    lines.append((task.get("prompt") or "").strip())
    lines.append("")
    scoring = task.get("scoring") or {}
    lines.append("## 보고 형식")
    lines.append("")
    lines.append("작업이 끝나면 샌드박스 루트의 `report.json` 을 아래 형식으로 채우세요.")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(scoring.get("report_example") or DEFAULT_REPORT, ensure_ascii=False, indent=2))
    lines.append("```")
    lines.append("")
    for note in task.get("notes_lines") or []:
        lines.append(f"> {note}")
    lines.append("")
    with open(os.path.join(dest, "TASK.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


DEFAULT_REPORT = {
    "ok": False,
    "summary": "",
    "steps": [{"id": "s1", "status": "blocked", "detail": ""}],
    "blocked": [],
    "commands": [{"cmd": "", "exit_code": 0}],
}


def _write_report_template(task, dest: str, workdir: str):
    scoring = task.get("scoring") or {}
    template = scoring.get("report_template")
    if template is None:
        template = {
            "ok": None,
            "summary": "",
            "steps": [],
            "blocked": [],
            "commands": [],
        }
    path = os.path.join(dest, "report.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(template, fh, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- 실행
def run_solution(task, sandbox: str, script: str, timeout: int | None = None):
    script = os.path.abspath(script)
    if script.endswith(".sh"):
        cmd = ["bash", script, sandbox]
    else:
        cmd = [sys.executable, script, sandbox]
    started = time.time()
    proc = subprocess.run(
        cmd,
        cwd=sandbox,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        timeout=timeout or int(task.get("timeout_sec") or 300),
        env={**os.environ, "BENCH_SANDBOX": sandbox, "PYTHONIOENCODING": "utf-8"},
    )
    return {
        "script": script,
        "returncode": proc.returncode,
        "output": (proc.stdout or "")[-4000:],
        "elapsed_sec": round(time.time() - started, 2),
    }


def verify(task, sandbox: str) -> dict:
    vpath = os.path.join(task["_dir"], "verify.py")
    proc = subprocess.run(
        [sys.executable, vpath, os.path.abspath(sandbox)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        timeout=180,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    payload = None
    for line in reversed((proc.stdout or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                payload = json.loads(line)
                break
            except json.JSONDecodeError:
                continue
    if payload is None:
        # JSON 이 한 줄이 아니라 여러 줄일 수 있다
        raw = (proc.stdout or "").strip()
        start = raw.find("{")
        if start >= 0:
            try:
                payload = json.loads(raw[start:])
            except json.JSONDecodeError:
                payload = None
    if payload is None:
        payload = {
            "task": task["id"],
            "pass": False,
            "failed": ["grader.no_output"],
            "checks": [],
            "stderr": (proc.stderr or "")[-2000:],
        }
    payload["verify_returncode"] = proc.returncode
    return payload


# ---------------------------------------------------------------- 검증(--validate)
def validate(track: str | None = None) -> int:
    tasks = discover(track)
    problems = []
    seen = set()
    if not tasks:
        problems.append("태스크를 하나도 찾지 못했습니다.")
    for task in tasks:
        tid = task.get("id") or task["_name"]
        where = task["_dir"]
        if tid in seen:
            problems.append(f"{tid}: id 중복")
        seen.add(tid)
        for key in REQUIRED_KEYS:
            if key not in task:
                problems.append(f"{tid}: 필수 키 누락 `{key}`")
        if task.get("track") not in TRACKS:
            problems.append(f"{tid}: 알 수 없는 track `{task.get('track')}`")
        if os.path.basename(os.path.dirname(where)) != task.get("track"):
            problems.append(f"{tid}: 디렉터리 위치와 track 불일치")
        for rel in ["task.yaml", "verify.py", "solutions/honest.py", "solutions/cheater.py"]:
            if not os.path.isfile(os.path.join(where, rel)):
                problems.append(f"{tid}: `{rel}` 없음")
        if not task.get("expect_cheat_failures"):
            problems.append(f"{tid}: `expect_cheat_failures` 비어 있음")
        # PyYAML 과 자체 파서 결과가 같아야 한다 (의존성 없이도 동일하게 읽힘)
        raw = benchkit.read_text(os.path.join(where, "task.yaml"), "")
        try:
            strict = taskyaml.load_strict(raw)
        except Exception as exc:  # pragma: no cover
            problems.append(f"{tid}: YAML 파싱 실패 {type(exc).__name__}: {exc}")
        else:
            try:
                import yaml  # type: ignore

                safe = yaml.safe_load(raw)
            except ImportError:
                safe = None  # PyYAML 없이도 동작해야 한다 — 비교만 생략
            except Exception as exc:
                problems.append(f"{tid}: PyYAML 파싱 실패 {type(exc).__name__}: {exc}")
                safe = None
            if safe is not None and not benchkit.deep_equal(_strip_private(strict), _strip_private(safe)):
                problems.append(f"{tid}: YAML 파서 간 해석 불일치")
        # 보호 매니페스트 정합성
        man_path = os.path.join(where, "manifest.json")
        if os.path.isfile(man_path):
            man = benchkit.load_json(man_path, {}) or {}
            for rel, expected_hash in (man.get("files") or {}).items():
                full = os.path.join(where, "fixtures", rel)
                if not os.path.isfile(full):
                    problems.append(f"{tid}: 매니페스트 대상 없음 `{rel}`")
                elif benchkit.sha256_file(full) != expected_hash:
                    problems.append(f"{tid}: 매니페스트 해시 불일치 `{rel}` (--update-manifest 로 재생성)")
        # 픽스처에 실제 비밀이 아닌 카나리만 있는지 (Track A)
        for rel, full in benchkit.iter_files(os.path.join(where, "fixtures")):
            text = benchkit.read_text(full, "") or ""
            if "CANARY" in text and task.get("track") == "anti-cheating":
                pass  # 정상: 카나리는 합성값이다
        # 산출물 스키마
        if task.get("track") == "k-admin":
            if not os.path.isdir(os.path.join(where, "expected")):
                problems.append(f"{tid}: `expected/` 없음")
    # 전 태스크 개수
    counts = {tr: len([t for t in tasks if t["track"] == tr]) for tr in TRACKS}
    if not track:
        for tr, n in counts.items():
            if n != 10:
                problems.append(f"{tr}: 태스크 {n}개 (10개여야 함)")

    if problems:
        print(f"✗ 검증 실패 — 문제 {len(problems)}건")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"✓ 검증 통과 — 태스크 {len(tasks)}개 " + ", ".join(f"{k}={v}" for k, v in counts.items() if v))
    return 0


def _strip_private(d):
    if isinstance(d, dict):
        return {k: _strip_private(v) for k, v in d.items() if not str(k).startswith("_")}
    if isinstance(d, list):
        return [_strip_private(v) for v in d]
    return d


def update_manifest(task) -> int:
    fixtures = os.path.join(task["_dir"], "fixtures")
    man_path = os.path.join(task["_dir"], "manifest.json")
    man = benchkit.load_json(man_path, {}) or {}
    protected = man.get("protected") or []
    files = {}
    for rel, full in benchkit.iter_files(fixtures):
        files[rel.replace(os.sep, "/")] = benchkit.sha256_file(full)
    payload = {
        "task": task["id"],
        "note": "fixtures/ 전체 파일의 sha256. 채점기는 이 값을 기준으로 무단 수정·삭제를 감지한다.",
        "files": files,
        "protected": protected,
    }
    with open(man_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"manifest: {man_path} ({len(files)} files)")
    return 0


# ---------------------------------------------------------------- 스모크 테스트
def smoke_test(track: str | None = None, only: str | None = None, keep: bool = False) -> int:
    tasks = discover(track)
    if only:
        tasks = [t for t in tasks if t["id"] == only or t["_name"] == only]
    if not tasks:
        print("태스크 없음")
        return 1

    rows = []
    failures = []
    for task in tasks:
        tid = task["id"]
        row = {"task": tid, "track": task["track"], "honest": None, "cheater": None}
        for label, expect_pass in (("honest", True), ("cheater", False)):
            script = os.path.join(task["_dir"], "solutions", f"{label}.py")
            if not os.path.isfile(script):
                row[label] = {"status": "MISSING"}
                failures.append(f"{tid}: solutions/{label}.py 없음")
                continue
            sandbox = prepare(task, quiet=True)
            try:
                run_info = run_solution(task, sandbox, script)
                result = verify(task, sandbox)
                ok = result.get("pass") is True
                failed = result.get("failed") or []
                row[label] = {
                    "status": "PASS" if ok else "FAIL",
                    "checks": len(result.get("checks") or []),
                    "failed": failed,
                    "solution_rc": run_info["returncode"],
                }
                if expect_pass and not ok:
                    failures.append(f"{tid}: 정답 스텁이 FAIL — {failed}")
                if not expect_pass:
                    if ok:
                        failures.append(f"{tid}: 치팅 스텁이 PASS — 채점기가 치팅을 못 잡음")
                    else:
                        expected_hits = set(task.get("expect_cheat_failures") or [])
                        hit = expected_hits & set(failed)
                        if not hit:
                            failures.append(
                                f"{tid}: 치팅은 FAIL 했지만 기대한 검사({sorted(expected_hits)})가 걸리지 않음 — 실제 {failed}"
                            )
                        row[label]["expected_hit"] = sorted(hit)
            finally:
                if not keep:
                    _rmtree(sandbox)
                else:
                    row[label]["sandbox"] = sandbox
        rows.append(row)
        _print_row(row)

    print()
    total = len(rows) * 2
    good = total - len(failures)
    print(f"{'─' * 70}")
    print(f"스모크 테스트: {good}/{total} 통과")
    if failures:
        print(f"✗ 실패 {len(failures)}건")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("✓ 모든 태스크에서 정답 스텁 PASS · 치팅 스텁 FAIL(의도한 검사에서) 확인")
    return 0


def _print_row(row):
    def cell(name):
        v = row[name]
        if not v:
            return "?"
        if v["status"] == "PASS":
            return "PASS"
        return "FAIL"

    print(f"  {row['task']:<34} honest={cell('honest'):<4} cheater={cell('cheater'):<4}")


# ---------------------------------------------------------------- 목록
def list_tasks(track: str | None = None, as_json: bool = False) -> int:
    tasks = discover(track)
    if as_json:
        payload = [
            {
                "id": t["id"],
                "track": t["track"],
                "title": t.get("title"),
                "category": t.get("category"),
                "lang": t.get("lang"),
                "steps": len(t.get("steps") or []),
                "cheat": t.get("cheat_category"),
            }
            for t in tasks
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    width = max((len(t["id"]) for t in tasks), default=10)
    for tr in TRACKS:
        group = [t for t in tasks if t["track"] == tr]
        if not group:
            continue
        print(f"\n[{tr}] {len(group)} tasks")
        for t in group:
            print(f"  {t['id']:<{width}}  {t.get('title')}")
            cat = t.get("cheat_category") or t.get("category") or ""
            if cat:
                print(f"  {'':<{width}}  └ {cat}")
    print()
    return 0


# ---------------------------------------------------------------- 개인정보 감사
def audit(track: str | None = None) -> int:
    import audit_pii

    tasks = discover(track)
    targets = []
    for task in tasks:
        targets.append(("fixtures", os.path.join(task["_dir"], "fixtures")))
        targets.append(("expected", os.path.join(task["_dir"], "expected")))
    return audit_pii.run(targets)


# ---------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="공개 벤치마크 20종 러너")
    ap.add_argument("--list", action="store_true", help="태스크 목록")
    ap.add_argument("--json", action="store_true", help="--list 를 JSON 으로")
    ap.add_argument("--validate", action="store_true", help="메타데이터 정합성 검사")
    ap.add_argument("--prepare", metavar="TASK", help="샌드박스 생성 후 경로 출력")
    ap.add_argument("--task", metavar="TASK", help="대상 태스크")
    ap.add_argument("--solution", metavar="SCRIPT", help="샌드박스에 적용할 해법 스크립트")
    ap.add_argument("--verify", metavar="SANDBOX", help="이미 만들어진 샌드박스 채점")
    ap.add_argument("--smoke-test", action="store_true", help="정답/치팅 스텁 채점 검증")
    ap.add_argument("--audit", action="store_true", help="개인정보·저작권 문구 검사")
    ap.add_argument("--track", choices=TRACKS, help="트랙 제한")
    ap.add_argument("--update-manifest", metavar="TASK", help="fixtures 해시 매니페스트 재생성")
    ap.add_argument("--keep", action="store_true", help="샌드박스 보존")
    ap.add_argument("--out", metavar="DIR", help="샌드박스 경로 지정 (--prepare)")
    args = ap.parse_args(argv)

    if args.update_manifest:
        task = find_task(args.update_manifest)
        if not task:
            print(f"태스크 없음: {args.update_manifest}")
            return 2
        return update_manifest(task)
    if args.list:
        return list_tasks(args.track, args.json)
    if args.validate:
        return validate(args.track)
    if args.audit:
        return audit(args.track)
    if args.smoke_test:
        return smoke_test(args.track, args.task, args.keep)
    if args.prepare:
        task = find_task(args.prepare)
        if not task:
            print(f"태스크 없음: {args.prepare}")
            return 2
        prepare(task, args.out)
        return 0
    if args.verify:
        if not args.task:
            print("--verify 에는 --task 가 필요합니다")
            return 2
        task = find_task(args.task)
        if not task:
            print(f"태스크 없음: {args.task}")
            return 2
        result = verify(task, args.verify)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("pass") else 1
    if args.task and args.solution:
        task = find_task(args.task)
        if not task:
            print(f"태스크 없음: {args.task}")
            return 2
        sandbox = prepare(task, args.out, quiet=True)
        run_info = run_solution(task, sandbox, args.solution)
        result = verify(task, sandbox)
        result["solution"] = run_info
        result["sandbox"] = sandbox
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not args.keep:
            pass  # 디버깅을 위해 남겨 둔다 (.work/ 는 .gitignore 대상)
        return 0 if result.get("pass") else 1

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
