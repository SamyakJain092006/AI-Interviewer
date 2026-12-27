"""Compare ways to choose the function an interview opens with. No model and no answer labels.

Usage: python3 tests/realistic/compare_openings.py [CANDIDATE_FOLDER...]
Result on 2026-12-27: neither PageRank on calls nor the mix of both was good enough, so the interviewer kept shared words.
Judged by two signals that no method uses: the number of commits that shaped the function, as a percentile inside its
project, and whether the project's documentation names it.
"""

import contextlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "vendor/starter-kit")]
from ai_interviewer import general_questions as general
from ai_interviewer.repository import GitReadError
from ai_interviewer.retrieval import terms


def overlap_rank(functions, query, everything):
    query = terms(query).keys()

    def key(function):
        excerpt = function.excerpt
        return (general.peripheral(excerpt.source.path)[0], general.weak_name(function.name),
                -len(query & terms(f"{function.name} {excerpt.text}").keys()), excerpt.source.path, excerpt.first)
    return sorted(functions, key=key)


def centrality(functions, *, damping=0.85, rounds=40):
    """PageRank over calls between functions, matched by name and followed in both directions.

    A function is central when many others use it or when it brings many others together. Names shared by several
    functions divide their weight, because a call by name cannot tell which one is meant.
    """
    named = {}
    for index, function in enumerate(functions):
        named.setdefault(function.name.rpartition("::")[2], []).append(index)
    edges = [{} for _ in functions]
    for index, function in enumerate(functions):
        code = general._LITERAL.sub(" ", function.excerpt.text)
        for name in set(re.findall(rf"({general._NAME})\s*(?:::<[^>\n]*>)?\(", code)) & named.keys():
            others = [other for other in named[name] if other != index]
            for other in others:
                edges[index][other] = edges[index].get(other, 0) + 1 / len(others)
                edges[other][index] = edges[other].get(index, 0) + 1 / len(others)
    size, weight = len(functions), [1 / max(1, len(functions))] * len(functions)
    totals = [sum(edge.values()) for edge in edges]
    for _ in range(rounds):
        loose = sum(value for value, total in zip(weight, totals) if not total) / max(1, size)
        fresh = [(1 - damping) / size + damping * loose] * size
        for index, edge in enumerate(edges):
            for other, part in edge.items():
                fresh[other] += damping * weight[index] * part / totals[index]
        weight = fresh
    return dict(zip(functions, weight))


def _words(text):
    """Words of code and prose. cancelOrder and cancel_order both give cancel and order."""
    return terms(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)).keys()


def rank_functions(functions, query_text, everything=None):
    """Own source first, then the sum of two ranks: words shared with the résumé and the job, and centrality."""
    weight, query = centrality(everything or functions), _words(query_text)

    def places(score):
        order = sorted({score[function] for function in functions}, reverse=True)
        return {function: order.index(score[function]) for function in functions}

    shared = places({function: len(query & _words(f"{function.name} {function.excerpt.text}")) for function in functions})
    central = places({function: round(weight[function], 9) for function in functions})
    return sorted(functions, key=lambda item: (general.peripheral(item.excerpt.source.path)[0], general.weak_name(item.name),
                                               -(1 / (60 + shared[item]) + 1 / (60 + central[item])),
                                               item.excerpt.source.path, item.excerpt.first))


def central_rank(functions, query, everything):
    weight = centrality(everything)
    return sorted(functions, key=lambda item: (general.peripheral(item.excerpt.source.path)[0], general.weak_name(item.name),
                                               -round(weight[item], 9), item.excerpt.source.path, item.excerpt.first))


def methods():
    return {"shared words": overlap_rank, "calls": central_rank, "both": rank_functions}


def signals(project, functions):
    """(commit percentile, named in the documentation) for each function."""
    snapshot, lines, commits = project.repository.snapshot, {}, {}
    for function in functions:
        source = function.excerpt.source
        if source.path not in lines:
            try:
                lines[source.path] = snapshot.blame_lines(source, timeout=20)
            except GitReadError:
                lines[source.path] = {}
        commits[function] = len({lines[source.path].get(n) for n in range(function.excerpt.first, function.excerpt.last + 1)} - {None})
    documents = "\n".join(source.text for source in project.repository.sources
                          if source.path.casefold().endswith((".md", ".rst", ".txt", ".adoc")))
    counts = sorted(commits.values())
    return {function: (sum((n < commits[function]) + 0.5 * (n == commits[function]) for n in counts) / len(counts),
                       re.search(rf"(?<!\w){re.escape(function.name)}(?!\w)", documents) is not None) for function in functions}


def projects(folder, scratch):
    """The projects as the interviewer prepares them, with the text the question is matched against."""
    from ai_interviewer.interviewer import Interviewer
    from harness import run
    system, script = Interviewer(), Path(scratch) / f"{folder.name}.json"
    script.write_text(json.dumps({"turns": []}))
    with contextlib.redirect_stdout(io.StringIO()):
        run(system, candidate=str(folder), script=str(script), out_dir=str(Path(scratch) / folder.name), mode="copilot")
    for project in system.preparation.projects:
        if project.repository is not None:
            yield project, " ".join([*(claim.text for claim in project.match.claims), *system.preparation.requirements])


def main(folders):
    totals = {}
    with tempfile.TemporaryDirectory() as scratch:
        for folder in folders:
            for project, query in projects(folder, scratch):
                compare(folder, project, query, totals)
    for name, rows in totals.items():
        print(f"{name:13} projects {len(rows)}  first pick: commits {sum(r[0] for r in rows) / len(rows):.1%}, named {sum(r[1] for r in rows)}"
              f"  first three: commits {sum(r[2] for r in rows) / len(rows):.1%}, named {sum(r[3] for r in rows)}")


def compare(folder, project, query, totals):
    functions = [function for source in project.repository.sources for function in general.function_pool(source)]
    if len(functions) < 4:
        return
    everything = [function for source in project.repository.sources for function in general.function_pool(source, min_lines=1)]
    known = signals(project, functions)
    print(f"{folder.name} {project.brief['name']} ({len(functions)} functions)")
    for name, rank in methods().items():
        picks = rank(functions, query, everything)[:3]
        first, named = known[picks[0]]
        totals.setdefault(name, []).append((first, named, sum(known[item][0] for item in picks) / len(picks),
                                            sum(known[item][1] for item in picks)))
        print(f"   {name:13}", " | ".join(f"{item.name} ({item.excerpt.source.path.rpartition('/')[2]}, {known[item][0]:.0%}{', named' if known[item][1] else ''})"
                                        for item in picks))


if __name__ == "__main__":
    main([Path(name) for name in sys.argv[1:]] or sorted((ROOT / "vendor/starter-kit/candidates").iterdir())
         + sorted((ROOT / "runs/unseen/candidates").iterdir()))
