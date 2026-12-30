## Your practice interview

This notebook interviews you about your own projects: {repos}.

**Start**
1. Right panel → Session options → Accelerator: **GPU T4 x2**. Keep Internet off.
2. Click **Run All** and wait about three minutes. Check that it prints `Judge model: loaded`.
3. Type your answers in the box under the last cell. One answer is one line.

**Kinds of questions** (one interview has at most 10, so you will not see every kind)
- The whole project: the way through it step by step, its main parts, its limits, what can go wrong.
- One piece of code: what it does, what happens in one case, an input of your choice, how two functions divide the work, what the tests check.
- Your history: what went wrong before a fix, and why you changed the code. The changed lines are shown with the question.
- Your choices: why it is built this way, and what you would change for a new situation.
- Your résumé and the job description: how you measured a figure, and how your code shows a skill the role asks for.
- The next question depends on your answer: harder after a confirmed answer, easier when you do not know.

**During the interview**
- Every question ends with "What I am looking for": how much to cover, and what you can leave out. Answer that part too, in your own words.
- A question about a commit shows the change, so you do not have to remember it.
- An answer of two to four sentences is enough. Say what happens and what comes out of it.
- An answer about a whole project is compared with its README, its main files and the place where the program starts.
- There are at most 10 questions. The system can stop earlier when it has enough evidence.
- After each question the answer box takes about 5 to 10 seconds to appear. The system is reading that code. After your answer, the feedback usually comes within 5 seconds.
- Answer in your own words. Short answers and imperfect English are fine: it compares what you say with your code.
{trial}- Every judged answer gets two scores from 0 to 100. **Correctness**: how well it fits your code; {mark} or more confirms it (40 for what you would change). **Completeness**: whether it answers the question; 50 or more is enough.
- You can say what you want to build later. Plans are not scored, because no code shows them. The system says whether a plan is possible, already there or cannot work.
- An answer that says nothing about the question, such as "yes" or "it works", gets no credit.
- "Partly right" earns level 1 and a follow-up question. "Not confirmed" is not a mark against you. {rates}
- "The model's reading of the code" is written by the model and can be wrong. Compare it with the lines it names, and note it down when it is wrong.
- `/notes` shows the live notes and `/end` finishes with the report.

**Reading the results**
- Each box is a formatted view. The plain text below it is the same content, printed by the official test harness.
- "Inconclusive" means that there is not enough evidence yet. It does not mean that you did not build the project.

**Good to know**
- The job description is a practice text, not a real vacancy.
- Your projects were not built or run, so the brief shows "not built" and has no test results.

To start again, run the next cell and the last cell once more. Click the power icon when you are done, because an open session uses GPU hours.

**When you finish, save the session.** Right panel → Output → `runs` → the newest folder → download `transcript.json`. It is the only record of what was asked, answered and scored, and it is lost when the session ends.

Please write down any question that felt wrong or unfair, and what you answered.
