"""Keep contact data out of reports."""

import re

_LOCAL = r"[\w.!#$%&'*+/=?^`{|}~-]"
EMAIL = re.compile(
    rf'(?:(?<!{_LOCAL}){_LOCAL}+|"(?:[^"\\\r\n]|\\[^\r\n])*")'
    r"@(?:[\w.-]+|\[[^\]\s]+\])"
)


# Tokens and keys that somebody could have pasted into a job description by mistake.
_SECRET = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_\w{16,}|glpat-[\w-]{16,}|sk-[\w-]{16,}|AKIA[A-Z0-9]{12,}|xox[abp]-[\w-]{10,}|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+|(?=\w*\d)(?=\w*[A-Za-z])\w{36,})")


def redact(text):
    return _SECRET.sub("[redacted]", EMAIL.sub("[redacted]", text))
