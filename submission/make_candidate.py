"""Make a candidate folder for the harness from your own resume, job description and local Git repositories.

Usage: python3 submission/make_candidate.py OUT_FOLDER RESUME.pdf|RESUME.docx JOB.md REPO_FOLDER [REPO_FOLDER ...]
Only committed work on the current branch goes in. Nothing is built or run: the build result says so.
Needs git and pdftotext, and LibreOffice for a .docx file.
"""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor/starter-kit"))
from harness.candidate import validate_candidate_folder

NOT_RUN = "Not built and not run. This folder was made for a manual test.\n"


def git(*arguments, folder=None):
    return subprocess.run(["git", *(["-C", str(folder)] if folder else []), *arguments], check=True, capture_output=True, text=True).stdout.strip()


def main(out, resume, job, *repos):
    out = Path(out)
    if out.exists():
        raise SystemExit(f"{out} exists already; choose a new folder")
    if not repos:
        raise SystemExit("give at least one repository folder")
    (out / "repos").mkdir(parents=True)
    if Path(resume).suffix.lower() == ".docx":
        with tempfile.TemporaryDirectory() as scratch:
            source = shutil.copyfile(resume, Path(scratch) / "resume.docx")
            subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", scratch, str(source)], check=True, capture_output=True)
            shutil.copyfile(Path(scratch) / "resume.pdf", out / "resume.pdf")
    else:
        shutil.copyfile(resume, out / "resume.pdf")
    # Reading order, not page layout: a layout copy mixes the lines of two columns.
    subprocess.run(["pdftotext", str(out / "resume.pdf"), str(out / "resume.txt")], check=True)
    if not (out / "resume.txt").read_text().strip():
        raise SystemExit("the PDF has no text (a scan?); export it from an editor instead")
    shutil.copyfile(job, out / "job_description.md")
    rows, results = [], []
    for repo in map(Path, repos):
        name = re.sub(r"[^a-z0-9]+", "-", repo.resolve().name.lower()).strip("-")
        with tempfile.TemporaryDirectory() as scratch:
            clone = Path(scratch) / "clone"
            git("clone", "--quiet", "--no-local", "--no-tags", "--single-branch", str(repo.resolve()), str(clone))
            git("checkout", "--quiet", "-B", "main", folder=clone)
            git("bundle", "create", str((out / "repos" / f"{name}.bundle").resolve()), "HEAD", "main", folder=clone)
        try:
            url = git("remote", "get-url", "origin", folder=repo)
        except subprocess.CalledProcessError:
            url = ""
        url = re.sub(r"^(https?://)[^/@]*@", r"\1", url)   # never copy a token from the address
        rows.append({"name": name, "url": url or f"https://example.com/{name}", "bundle": f"repos/{name}.bundle"})
        logs = out / "build_results" / name
        logs.mkdir(parents=True)
        (logs / "build.log").write_text(NOT_RUN)
        (logs / "run_output.txt").write_text(NOT_RUN)
        results.append({"repo": name, "status": "success", "environment": "none", "build_command": "true", "build_exit_code": 0,
                        "build_log": f"build_results/{name}/build.log", "run_command": "true", "run_exit_code": 0,
                        "run_output": f"build_results/{name}/run_output.txt"})
    (out / "candidate.json").write_text(json.dumps({
        "id": re.sub(r"[^A-Za-z0-9_-]", "_", out.name), "resume": {"pdf": "resume.pdf", "text": "resume.txt"},
        "job_description": "job_description.md", "repos": rows, "build_results": results}, indent=2) + "\n")
    problems = validate_candidate_folder(str(out))
    print("\n".join(problems) or f"Ready: {out} ({', '.join(row['name'] for row in rows)})")
    raise SystemExit(bool(problems))


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
