"""What a question is looking for, in plain words, as the second part of the question.

Two testers read the questions as narrower than the grading: a question about a commit quotes two lines and is compared with the
whole change. This part says how much to cover, what is not needed and what the question is meant to show. It follows from what the
judge checks (ANSWER_NEEDS and llm/notes_judge.py). The judge itself reads the question without it, as its marks were chosen.
"""

import re

LEAD = " What I am looking for: "
NO_REASONS = " Reasons for the design are not part of this question."


def function(name):
    return (f"all of {name}, not just one line. Say what goes in, the main steps in their order, any special case, and what it "
            f"returns or changes. This shows whether you know the code as a whole.{NO_REASONS}")


def case(name):
    return (f"only this one case. Say what {name} does then, step by step, and what the result is. This shows whether you know the less "
            "usual ways through your code. The rest of it is not needed.")


def result(name, why=False):
    return (f"the outcome, not every step. Say what {name} hands back, writes or leaves changed, and which input or condition leads to "
            f"which result.{' That is what I mean by why.' if why else ''}{NO_REASONS}")


def example(name):
    return (f"one example of your own choice, followed to the end. Name the input, say what {name} does with it in order, and what comes "
            "out. This shows whether you can trace your own code.")


WHOLE = ("an overview of the whole program, not of one function. Say what goes in, the main steps in their order with the part of the code "
         f"that does each, and what the user gets. A few sentences are enough.{NO_REASONS}")


def path_through(start):
    return (f"the whole way through the project, not only {start} itself. Say what comes in, which parts are called in which order, what "
            f"each one adds, and what comes out.{NO_REASONS}")


PARTS = ("an overview of the whole project. Name the main files or modules, give each one sentence about its job, and say which one uses "
         f"which.{NO_REASONS}")
LIMITS = ("the real limits of the program as it is today. Name two or three things it cannot do or where it would fail, and the one you "
          "would change first. This shows whether you see the weak points of your own work.")


def together(first, second):
    return (f"both functions and the line between them. Say what {first} does itself, what it leaves to {second}, what it passes in, and "
            f"what it does with the result.{NO_REASONS}")


def state(name):
    return (f"the whole type, not one field. Say what {name} stores, which functions create, read or change it, and one concrete thing "
            "that would go wrong if two parts held different values.")


def failure(name):
    return (f"every failure that {name} deals with, also in the functions it calls. For each one, say what causes it and what the program "
            "then does, such as stop, report an error, use a default or go on. The normal case is not needed.")


TESTS = ("an overview of all the tests, not of one. Say which kinds of behaviour they check, the test you would miss most and why, and "
         "something important that no test covers.")


def change(replaced, removed, quoted):
    whole = "the whole change to this file" + (". The quoted lines are only a reminder." if quoted else ", not just one line of it.")
    says = ("what the removed code did and why it could go" if removed else "how the code worked before or what was wrong, what is different now, and the reason you changed it"
            if replaced else "what was missing before, what the new code does, and the reason you added it")
    return f"{whole} Say {says}. This shows whether the work was yours and whether you know why it was needed."


CHANGE_EXAMPLE = ("one example of your own choice. Name the input or state, say what the new code does with it, and what comes out. This "
                  "shows whether you can trace the change you made. The rest of the change is not needed.")


def choice(name):
    return (f"your reason for this decision in {name}, not a description of every step. Say in a sentence what the code does with it, what "
            "that gives you here, and what the other way would cost.")


def without(name):
    return (f"the concrete effect in {name}. Say what this part does there today, and what would happen, and in which situation, if it "
            "were gone.")


TECHNIQUE = ("the reason behind this decision, as you would defend it in a design review. Say which problem in this project it solves, "
             "what else you could have used, and what the choice gives you and costs you. A textbook definition is not needed.")


def uses(name, technique):
    return (f"how your own code does it, not how {technique} works in general. Say what goes into {name}, the steps in their order, and "
            f"what comes out.{NO_REASONS}")


def adapt(name):
    return (f"how you would adapt your design, starting from {name} as it is today. Say whether it would cope and where it would fail "
            "first, then name one concrete change and why it would help. If it already copes, say what makes it cope.")


def adapt_next(name, situation):
    return (f"one concrete change for the situation of the last question, that {situation}. Name the part of {name}, say how you would "
            "change it, and what the code that calls it would see or have to do differently.")


JOB = " This shows whether your own code covers the skill, so general knowledge about it is not needed."


def job_function(name):
    return (f"all of {name}, not just one line. Say what goes in, the main steps in their order, what it decides, and what it "
            f"returns or changes.{JOB}")


def job_test(name):
    return (f"the whole test. Say which situation {name} sets up, what it runs, which result it expects, and one mistake in the program "
            f"that would make it fail.{JOB}")


DOCKERFILE = f"the whole file, from the first step to the last. Say what each step adds, and what would change if the order were different.{JOB}"
REBUILD = "what is built again and what is reused after a change to the source code only, and which line of the file decides that."
LAYOUT = f"the visible effect of these rules together, not one property. Say which part of the page they are for and how they place it.{JOB}"
NO_LAYOUT = "what a user would see. Say which part of the page would look different, and how."


SCRIPT = f"the whole file, not just one line. Say what it is for, what goes in, the main steps in their order, and what is there afterwards.{JOB}"
SCRIPT_RESULT = "the state before and after. Say what the file reads or needs, and which files, data or output exist once it has run."
PURPOSE = "the purpose in plain words. Say what it does for its users and who they are. Technical details are not needed."
ATTRIBUTION = ("your own share of the work. Name the files, functions or decisions that are yours, and what other people or tools "
               "contributed. An honest small part is a good answer.")
GAPS = {   # by the kind of the résumé check: the question and its follow-up
    "credit": ("a clear line between your work and theirs. Name the files or functions you wrote, the ones you took over, and what you "
               "changed in those.",
               "your own contribution. Name one concrete part, what it does, and the problem you had to solve to build it."),
    "team": ("your own share. Name the files or functions you wrote, and say what your teammates did in this part.",
             "who did what. Name the parts and people's roles, and at least one decision that was yours."),
    "build": ("the cause and the repair. Say what the error message means, which file or setting is behind it, and what you would "
              "change. It may also be a problem of the machine it was built on.",
              "the exact way from a fresh copy to a running program: tools and versions, commands in their order, and what you see when it works."),
    "time": ("the history of the work in your own words. Say when you worked on it, where the code was, and why the commits show it "
             "differently. A moved or squashed repository is a normal answer.",
             "the first and the last step. Say what the first version could do, and what the latest addition is."),
    "figure": ("how the number came about. Say what was measured, the command or script, the machine, the input and its size, and "
               "whether you still have the output.",
               "steps that another person can repeat. Name the script or command, the input, and where the number appears."),
    "language": ("whether both belong to the same project. Say which version is in this repository, where the other one is, and which files you wrote.",
                 "the one part that would not carry over easily. Name it, and say what the other language does differently there."),
    "missing": ("what the missing file does and why it is not here. Say what the rest of the code needs from it, and whether it was "
                "left out on purpose.",
                "one part that you know well. Say what goes in, the main steps in their order, and what comes out."),
}
GAPS["told"] = GAPS["figure"]
_CLAIMED = ("what exists today, and where. Name the file or function that shows it, or say plainly that it is planned, was removed, or "
            "is somewhere else.",
            "a first step that fits your code of today. Name the file, what you would change in it, and one thing that could break.")
FIGURE, CLAIM, DECISION, SKILL = (   # about the résumé alone, where no code was supplied
    (GAPS["figure"][0],
     "a real case that you saw. Name the input or situation, what happened, and how you noticed it."),
    ("how your own version works, not the idea in general. Say what goes in, the main steps in their order, and what comes out.",
     "one example of your own choice, followed to the end. Name the input, each step it goes through, and what comes out."),
    ("your judgement as a designer. Name one decision, the alternatives you had, and what the choice gave you and cost you in this project.",
     "the first real bottleneck. Name the part that would fail or slow down first, why that one, and a concrete change."),
    ("a concrete use, not a definition. Name the project, the part where you used it, and what you did yourself.",
     "one real problem. Say what you saw, how you found the cause, and what fixed it."))
HARDEST = ("your own experience of building it. Name one part, say what made it difficult and what finally worked. This is recorded "
           "and not scored.",
           "one attempt that failed. Say what you tried, what you saw, and what you changed because of it.")


def only_repeats(answer, question, wants):
    """Whether an answer of some length only gives the second part of the question back, with words of the question at most."""
    said, asked, wanted = (re.findall(r"\w+", text.casefold()) for text in (answer, question, wants))
    if len(set(said) & (set(wanted) - set(asked))) < 5:
        return False   # "The import now names the new path" uses the words of the question and is an answer
    known = {*asked, *wanted, "i", "my", "me", "it", "its", "is", "are", "the", "a", "and", "will", "then"}
    return len(said) >= 8 and sum(word not in known for word in said) <= 0.1 * len(said)


def gap(kind, follow):
    return GAPS.get(kind, _CLAIMED)[follow]
