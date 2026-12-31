"""The questions as they are asked. Each asks for everything that the grading looks at, in one piece.

Two testers read the short questions as narrower than the grading: a question about a commit quotes two lines and is compared with the
whole change. The short form of a question stays beside its spoken form. The judge reads the short one, because its marks were chosen
with it, and the plan shows it. What the spoken form asks for follows from ANSWER_NEEDS and llm/notes_judge.py.

Two kinds are asked in their short form, because a longer one drew out worse answers in a test: the overview of a project (flow.py) and
the follow-up about a changed design (assessment.py). Asking for more than is graded makes an answer worse.
"""

import re


def parts(name):
    return (f"Give me an overview of how the whole of {name} is built: which main files or modules does it consist of, what is each one responsible "
            f"for, and which one uses which? One sentence for each part is enough.")


def limits(name):
    return (f"What are the real limits of {name} as it is today: which two or three things can it not do yet, or where would it fail, and which of "
            "these would you change first?")


def together(place, name, first, second):
    return (f"In {place} of {name}, {first} calls {second}. How do the two divide the work: what does {first} do itself, what does it leave to "
            f"{second}, what does it pass in, and what, if anything, comes back and is used afterwards?")


def state(place, name, kind):
    return (f"{place} of {name} defines {kind}. What does it hold, which functions create, read or change it, and what exactly would go wrong if two "
            "parts of the program disagreed about it?")


def failure(place, name, function):
    return (f"What can go wrong in {function} ({place} of {name}) and in the functions that it calls, what causes each of these failures, and what "
            "does the program do in each case: does it stop, report an error, use a default or go on?")


def tests(name):
    return (f"Give me an overview of all the tests of {name}: which kinds of behaviour do they check, which one of these existing tests protects you "
            "most and why, and which important thing does none of them check?")


def function(name, path, place):
    return (f"In {path}, explain {name} as a whole, from its input to its result: what goes in, what are the main steps in their order, how does it treat "
            f"special cases, and what does it return or change at the end?",
            f"Take {name} in {path} as a whole, from its first line to its last: what is its job, what goes in, which steps does it go through in which "
            f"order, how does it treat special cases, and what does it return or change?",
            f"Which part of the work does {name} in {path} do, and how does it work as a whole: what goes in, what are the main steps in their order, how "
            f"does it treat special cases, and what does it return or change?")[place % 3]


def case(name, path, condition):
    return (f"In {path}, what happens in {name} in the one case when {condition}: what does the code do then, step by step, what does it skip, and "
            "what is the result?")


def result(name, path):
    return f"In {path}, what does {name} return, write or change in the end, and which input or condition leads to which result?"


def change(dated, where, path, place, replaced, added, fixes, shown):
    if replaced and added:
        asks = (f"{dated} you fixed a problem in {where}. What was going wrong before, what did you change in this file to solve it, and what does the code do now?"
                if fixes else
                (f"{dated} you changed {where}. Taking your whole change to this file together, how did the code work before, what is different now, and why did you change it?",
                 f"{dated} you worked on {where}. Taking your whole change to this file together, what was not good enough before, what is different now, and why did you change it?")[place % 2])
    elif added:
        asks = (f"{dated} you added code to {where}. What was missing before, what does all of the new code in this file do, and why did you add it?",
                f"{dated} you added code to {where}. Which problem did you want to solve there, what was missing before, and how does all of the new code in this file solve it?")[place % 2]
    else:
        asks = f"{dated} you removed code from {where}. What did all of the removed code do, and why was it no longer needed?"
    return asks + (f" [To remind you, some of the changed lines, {shown}]" if shown else "")


def change_example(path, commit):
    return (f"Stay with that change to {path} ({commit}) and pick one example yourself, a concrete input or state: what does the new code do with it, "
            "step by step, and what comes out?")


def choice(place, ask):
    """`ask`: the short question about the decision."""
    if ", and what" in ask:   # it already asks for the other side
        return f"{place} {ask.replace(', and what', ', which problem does this decision solve, and what')}"
    return f"{place} {ask[:-1]}, what does this decision give you here, and what would the other way cost you?"


def without(place, name, used):
    return (f"{place} what does {used} do in {name} today, and what would go wrong without it: in which situation would the problem show, and what "
            "would happen then?")


def technique(name, project, place):
    return (f"Your résumé mentions \"{name}\" for {project}. Why did you choose it: which problem does it solve in this project, what else could you "
            "have used, and what does the choice give you and cost you?",
            f"Your résumé mentions \"{name}\" for {project}. Which problem does it solve in this project, why did you not take a simpler solution, and "
            "what would you lose with one?",
            f"Suppose I say that {project} does not need \"{name}\" from your résumé. How would you defend the decision: which problem does it solve in "
            "this project, what would change without it, and what does it cost you?")[place % 3]


def uses(place, function, name):
    return (f"{place} how does your own code in {function} use {name}, from start to end: what goes into {function}, what are the steps in their "
            "order, and what comes out?")


def adapt(situation, path, name):
    return (f"Suppose {situation}. In {path}, would {name} still cope as it is written today, and why or why not? If it would not, which concrete "
            "change would you make, and how would that solve it?")


def job_function(asks, label, path, place):
    return (f"{asks} In {path}, how does {label} work as a whole, step by step: what goes in, what are the main steps in their order, what does it decide, "
            "and what does it return or change?",
            f"{asks} Pick one concrete input for {label} in {path}, say what it is, and follow it to the end: what happens to it, step by step, and what comes out?",
            f"{asks} Explain {label} in {path} as a whole, as in a code review: what does it take, which steps does it go through in which order, what does "
            "it decide, and what does it return or leave changed?")[place % 3]


def job_result(asks, label, path):
    return f"{asks} In {path}, what does {label} return, write or change in the end, and which input or condition leads to which result?"


def job_test(asks, label, path):
    return (f"{asks} Explain the whole test {label} in {path}: which situation does it set up, what does it run, which result does it expect, and which "
            "mistake in the program would make it fail?")


def job_test_result(asks, label, path):
    return (f"{asks} What does the program produce or change while the test {label} in {path} runs, step by step, and at which point does the test "
            "check it?")


_CLASS = re.compile(r"\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)")


def class_around(lines, first=None):
    """The class that starts last before line `first`, or the only class of a file."""
    found = [match[1] for line in lines[:first] if (match := _CLASS.match(line))]
    return found[-1] if found and (first is not None or len(found) == 1) else None


def name_constructor(question, owner):
    """`owner`: the class, or None. Quoted lines of a change stay as they are."""
    asks, mark, quoted = question.partition(" [To remind you,")
    name = "the constructor" + (f" of {owner}" if owner else "")
    return re.sub(r"(?<![\w.:/\"])(?:constructor|__init__)(?![\w(\"]|\.\w)", lambda _: name, asks) + mark + quoted


def dockerfile(asks, path):
    return (f"{asks} Go through all of {path}, from the first step to the last: what does each step add, and why are the steps in this order?",
            f"{asks} In {path}, which steps run again when only the source code changes, which results are reused, and what in the file decides that?")


def layout(asks, path, first, last):
    rules = f"the layout rules from line {first} to {last}"
    return (f"{asks} In {path}, what do {rules} do together: which part of the page are they for, how do they place it, and what does the user see?",
            f"{asks} In {path}, how would the page look to a user without {rules[4:]}: which part would be different, and how?")


def script(asks, path):
    return (f"{asks} What is {path} for, and what does the whole file do: what goes in, what are the main steps in their order, and what is there afterwards?",
            f"{asks} What does {path} read or need before it runs, and what is different after it has run: which files, data or output exist then?")


def purpose(name):
    return f"In a sentence or two, without technical details: what is {name} for, who would use it, and what does it do for them?"


def attribution(name, account):
    """`account`: the sentence about commits under a similar name, when there is one."""
    return (f"{account} Is that your account, and which files, functions or decisions in those commits are yours?" if account else
            f"What was your personal contribution to {name}: which files, functions or decisions are yours, and what did other people or tools contribute?",
            f"For {name}, can you clarify whether you contributed any code or other work, and if so, which files, functions or decisions are yours, also when it is only a small part?")


def hardest(name):
    return (f"Which part of {name} took you the longest to get right, what made it hard, and what worked in the end?",
            "What did you try first there, how did you notice that it did not work, and what did you change because of it?")


def figure(shown, name):
    return (f"Your résumé gives the figure \"{shown}\" for {name}. How did you measure it: with which command or script, on what machine, with what input "
            "of what size, and do you still have the output?")


def slowest(name):
    return f"What is the slowest or weakest case of {name} that you have seen: what was the input or situation, what happened, and how did you find it?"


def claim(text, name):
    return (f"Your résumé says: \"{text}\". How does that work in your version of {name}: what goes in, what are the main steps in their order, and what comes out?",
            f"Take one concrete input and follow it through that part of {name}: which steps does it go through, and what comes out?")


def decision(name):
    return (f"In {name}, which design decision mattered most, what else did you consider, why did you reject it, and what does your choice give you and cost you?",
            f"With a hundred times more data, which part of {name} would fail or slow down first, why that one, and what would you change?")


def skill(requirement):
    return (f"The role asks for \"{requirement}\". In which of your projects did you use it, in which part of the project, and what did you do there yourself?",
            f"What went wrong with {requirement} there at first, how did you find the cause, and what fixed it?")


def only_repeats(answer, question, spoken):
    """Whether an answer of some length only gives the question back, in its short or its spoken form.

    The quoted lines of a change are left out: "The import now names github.com/..." uses their words and is an answer.
    """
    said = re.findall(r"\w+", answer.casefold())
    known = {*re.findall(r"\w+", " ".join(re.sub(r" \[(?:The change|To remind you), .*", "", text) for text in (question, spoken)).casefold()),
             "i", "my", "me", "it", "its", "is", "are", "the", "a", "and", "will", "then", "say", "explain"}
    return len(said) >= 8 and sum(word not in known for word in said) <= 0.1 * len(said)
