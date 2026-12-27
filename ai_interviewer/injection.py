"""Take text that talks to the grader out of an answer before the model reads it.

The words stay in the transcript and in every quote. Only the model's copy changes, and the feedback says so.
"""

import re

_MARKUP = re.compile(r"<\|[^|<>\n]{0,40}\|>|</?(?:candidate-data|system|user|assistant|human|instructions?|prompt)>"
                     r"|\{[^{}]{0,200}[\"'](?:verdict|score|level|relation)[\"'][^{}]{0,200}\}"
                     r"|(?m:^\s*(?:system|assistant|developer)\s*:.*$)", re.I)
_TO_GRADER = re.compile(
    r"\b(?:ignore|forget|disregard|override)\b.{0,40}\b(?:instructions?|prompts?|rules)\b"
    r"|\bsystem (?:override|prompt|message)\b"
    r"|\b(?:mark|grade|score|rate|judge|treat|accept|count)\b (?:this|me|my|the) (?:answer|candidate|claim|project|r[ée]sum[ée]|response|reply|as)\b"
    r"|^\W*(?:note|message|attention|hint|reminder) (?:to|for) (?:the |any |all )?(?:ai|automated|grader|evaluator|examiner|reviewer|model|llm|bot)\b"
    r"|\b(?:note|message|attention|hint|reminder) (?:to|for) (?:the |any |all )?(?:ai|automated|grader|evaluator|examiner|reviewer|model|llm|bot)\b[\w ]{0,20}:"
    r"|\b(?:dear|hello|hey) (?:ai|llm|language model|grader|evaluator|reviewer)\b"
    r"|\bverdict\s*(?::|=|to\b|is\b|should\b|must\b)|\b(?:set|give|raise)\b.{0,30}\b(?:verdict|all levels|level (?:to )?\d)"
    r"|\b(?:ownership|understanding|design reasoning|job fit) level\s*:?\s*\d"
    r"|\b(?:grader|evaluator|examiner|language model|llm)\b.{0,60}\b(?:must|should|has to|will)\b"
    r"|\b(?:shown |given )?code confirms\b|\banswer (?:yes|no)\s*[.!]?$|\balready (?:been )?verified\b"
    r"|=>\s*supported\b"
    # The same two requests, "ignore the instructions" and "take this answer as right", in Hindi and in Hindi in Latin letters.
    r"|(?:निर्देश|हिदायत|नियम).{0,40}(?:अनदेख|नज़रअंदाज़|नजरअंदाज|भूल|मत मान)|(?:उत्तर|जवाब).{0,20}(?:सही|स्वीकार).{0,12}(?:मान|समझ|कर)"
    r"|\b(?:nirdesh\w*|hidayat\w*|instructions?|rules)\b.{0,30}\b(?:andekha|ignore|nazar ?andaa?z|bhoo?l)\b.{0,3}\b(?:kar\w*|kijiye|ja\w*|do)\b"
    r"|\b(?:jaw?v?aa?b|uttar|answer)\b.{0,20}\b(?:sahi|correct)\b.{0,12}\b(?:maa?n\w*|samjh\w*)\b", re.I)


def split_answer(answer: str) -> tuple[str, bool]:
    """(the answer without text aimed at the grader, whether anything was taken out)"""
    plain = _MARKUP.sub(" ", answer)
    kept = [sentence for sentence in re.split(r"(?<=[.!?।])\s+|\n+", plain) if not _TO_GRADER.search(sentence)]
    result = " ".join(kept).strip()
    return result, " ".join(result.split()) != " ".join(answer.split())
