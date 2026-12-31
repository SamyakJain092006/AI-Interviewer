"""Add to the facts which declared packages stand on an import line, by a plain text search in a fresh clone.

usage: python3 -m tests.bonus.real.imported FACTS.json
Also lists the file endings in the project, so that a language counts as absent only when no file has its ending.
"""

import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory



def spelled(package):
    """How the package is written on an import line. Python and Java packages often import under another name, which this misses on purpose."""
    name = package.rsplit(":", 1)[0] if ":" in package else package
    return {package, name, name.replace("-", "_"), name.replace("-", "/")}


def main(facts):
    rows = json.loads(Path(facts).read_text())
    for row in rows:
        with TemporaryDirectory(dir="/dev/shm") as folder:
            done = subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{row['repo']}", f"{folder}/r"], capture_output=True)
            if done.returncode:
                continue
            files = subprocess.run(["git", "-C", f"{folder}/r", "ls-files"], capture_output=True, text=True).stdout.splitlines()
            row["endings"] = sorted({PurePosixPath(name).suffix.casefold() for name in files})
            found = set()
            code = [name for name in files if PurePosixPath(name).suffix.casefold() in
                    {".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".java", ".kt", ".go", ".rs", ".cs", ".rb", ".php", ".c", ".cc", ".cpp", ".h", ".hpp"}]
            for name in code:
                try:
                    lines = Path(folder, "r", name).read_text(errors="ignore").splitlines()
                except OSError:
                    continue
                heads = [line for line in lines if re.match(r"""\s*(?:from|import|export|use|using|require|gem|#\s*include|extern|\}\s*from|const|let|var|_?\s*")""", line)]
                for package in row["dependencies"]:
                    if package not in found and any(re.search(rf"""(?:['"\s<]){re.escape(name)}(?:['"/.;:\s>]|$)""", line) for name in spelled(package) for line in heads):
                        found.add(package)
            row["imported"] = sorted(found)
        print(len(row["dependencies"]), len(row["imported"]), flush=True)
    Path(facts).write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
