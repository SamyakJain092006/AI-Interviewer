"""Extract requirements without inventing text or priority."""

import re

from ai_interviewer.assessment import LANGUAGES
from ai_interviewer.preparation import requirements as section_requirements

from . import vocabulary, signals
from .privacy import redact

_TERMS = {*LANGUAGES.values(), "Docker", "containers", "Flask", "Django", "FastAPI", "React", "Express",
          "Node.js", "pytest", "unittest", "unit tests?", "automated tests?",
          "REST APIs?", "web APIs?", "HTTP", "PostgreSQL", "SQLite", "relational databases?",
          "Redis", "JSON", "ETL", "CSV", "data quality", "data validation", "request validation",
          "data cleaning", "concurrency", "multithreading", "async", "machine learning", "deep learning",
          "data structures", "algorithms", "systems programming", "POSIX", "command line", "GitHub Actions",
          "Kubernetes", "Terraform", "CI/CD",
          # Techniques and widely used tools that the public lists do not have.
          "RESTful APIs?", "RESTful web services?", "REST", "web services?", "microservices?", "serverless", "object[- ]oriented (?:programming|design|analysis)?", "OOP",
          "design patterns?", "functional programming", "test[- ]driven development", "TDD", "BDD", "unit testing", "integration tests?", "end-to-end tests?",
          "continuous integration", "continuous (?:delivery|deployment)", "NoSQL(?: databases?)?", "SQL Server", "Unix", "shell scripting", "computer vision", "image processing",
          "natural language processing", "NLP", "Kafka", "RabbitMQ", "S3", "EC2", "Lambda", "RDS", "DynamoDB", "CloudFormation", "Selenium", "JUnit", "Hibernate", "J2EE", "JEE",
          "ASP.NET", "Entity Framework", "WebSockets?", "embedded systems?", "distributed systems?", "networking", "TCP/IP", "infrastructure as code", "data pipelines?",
          "data mode(?:l|ll)ing", "code reviews?", "version control", "event[- ]driven", "message queues?", "cryptography", "real[- ]time systems?", "GitHub", "GitLab", "Git", "Windows", "macOS",
          "ECS", "EKS", "Fargate", "Step Functions", "Cosmos ?DB", "Docker Swarm", "Prometheus", "Datadog", "Splunk", "Airflow", "Snowflake", "Databricks", "Kibana", "Logstash",
          "Helm", "Istio", "OpenShift", "Cassandra", "Hadoop", "Hive", "Tableau", "Power BI", "WordPress", "Visual Basic(?: \\.NET)?", "VB\\.NET", "WPF", "WinForms", "LINQ", "Salesforce",
          "SAP", "Oracle", "MSSQL", "T-SQL", "PL/SQL", "MLOps", "computer graphics", "GIS", "ArcGIS", "CAN bus", "RTOS", "VHDL", "Verilog", "FPGA", "SystemVerilog", "UVM",
          "TLS", "SSL", "OAuth2?", "SAML", "gRPC", "Protobuf", "SOAP", "WSDL", "XML", "YAML", "responsive (?:web )?(?:design|websites?)", "cross[- ]browser compatibility"}
_TECH = re.compile(r"(?<![\w+#])(?:" + "|".join(
    term if re.search(r"[?)]", term) else re.escape(term) for term in sorted(_TERMS, key=lambda t: (-len(t), t))
) + r")(?![A-Za-z_+#])", re.I)
_MUST = re.compile(r"\b(?:must(?:[- ]haves?)?|required|mandatory|essential|minimum qualifications?)\b", re.I)
_GOOD = re.compile(r"\b(?:preferred|desirable|nice[- ]to[- ]haves?|good[- ]to[- ]haves?|a plus|bonus)\b", re.I)
_SKIP = re.compile(r"(?:about(?: us| the role)?|benefits|compensation|what we offer|how to apply)", re.I)
# Headings of real ads. Many have no colon and no mark-up, so a short line that starts like one of these is a heading.
_ASKED = re.compile(r"(?:(?:key|minimum|basic|technical|required|core|your|the|job|main|essential|professional|specific) )*(?:requirements?|qualifications?|skills?|experience|competenc\w+|"
                    r"profile|must[- ]haves?|background|expertise)\b|what you(?:['’]ll| will)? (?:need|bring)|what (?:we['’]re|we are) looking for|we(?:['’]re| are) looking for|"
                    r"about you|who you are|you (?:have|are|bring)|to (?:thrive|succeed) in|what makes you|do you have", re.I)
_SOFT = re.compile(r"\b(?:preferred|desired|desirable|nice|good to have|bonus|(?:a |big |it['’]s a )plus|pluses|optional|ideally|advantage|welcome|w[üu]nschenswert|beneficial|asset)\b", re.I)
_WORK = re.compile(r"(?:(?:key|your|the|main|job|role|position|about the) )*(?:responsibilit\w+|tasks|duties|role|job|opportunity|position|description|summary|purpose|tech stack|stack)\b|"
                   r"what you(?:['’]ll| will)? (?:do|be)|our (?:tech )?stack|you will", re.I)
_EMPLOYER = re.compile(r"(?:benefits|perks|our offer|we offer|what we offer|about us|who we are|company|what you(?:['’]ll| will)? get|compensation|salary|location|additional information|"
                       r"why |how we|interested|equal|our (?:culture|values|mission|recruitment)|the numbers|education|what we do|job type|diversity)", re.I)
_CUE = re.compile(r"\b(?:(?<!user )(?<!customer )experience\b(?! (?:level|design|platform|team|for (?:our|the|users)))|experienced|awareness of|exposure to|\d\+? ?(?:years?|yrs?|jahre?)|knowledge (?:of|in)|proficien\w+|familiar(?:ity)? with|expertise|"
                  r"understanding of|hands[- ]on|skilled in|competen\w+ (?:in|with)|you (?:have|know)|comfortable with|background in|mastery|fluent in|\w+ (?:years|yrs)|programming skills)\b", re.I)
_NEGATIVE = re.compile(r"\b(?:must not|may not|prohibited|forbidden|disallowed|not (?:allowed|permitted)|neither)\b|^no\s+", re.I)
_NO_PRIORITY = re.compile(r"\b(?:not required|not mandatory|optional but not required|no need for)\b", re.I)
_MANUAL = re.compile(r"\b(?:\d+\+?|one|two|three|four|five|six|seven|eight|nine|ten|several)\s+(?:years?|months?)\b"
                     r"|\b(?:degree|certification|licen[cs]e|work authorization|relocat\w*|weekend|communication|on[- ]site)\b", re.I)
_CONJUNCTION = re.compile(r"\s+(?:and|as well as|plus)\s+|,\s*(?!or\b|and\b)", re.I)
_SENTENCE = re.compile(r"[^\s].*?(?:[.!?](?=\s|$)|$)")


# A technology that an ad only mentions counts as part of the work when the sentence is about the work, not about the product.
_USED = re.compile(r"\b(?:you|your|we (?:use|are using|work with|rely on|write|build)|our (?:stack|tech\w*|code\w*|backend|frontend)|stack|using|develop\w*|implement\w*|maintain\w*|"
                   r"engineer\w*|program\w*|cod(?:e|ing)|deploy\w*|build(?:ing)?|integrat\w+|write|writing|design(?:ing)?)\b", re.I)


def _asked(item):
    return item["priority"] != "unspecified" or bool(_USED.search(item["source"]))


def _priority(text, fallback):
    if _GOOD.search(text):
        return "good"
    if _MUST.search(text):
        return "must"
    return fallback


def _headings(job):
    section = "unspecified"
    for raw in job.splitlines():
        text = raw.strip()
        if not text:
            continue
        title = text.strip("# *_:").strip()
        marker = re.match(r"^(?:[-*+•]|\d+[.)])\s+", text)
        if not marker and (text.startswith("#") or text.endswith(":") or
                           _SKIP.fullmatch(title) or _MUST.fullmatch(title) or _GOOD.fullmatch(title)):
            section = None if _SKIP.fullmatch(title) else _priority(title, "unspecified")
            continue
        plain = re.sub(r"^[^\w]+|[^\w)?]+$", "", title)
        if not marker and len(plain.split()) <= 8 and len(plain) < 70 and not re.search(r"[.;,]$", text) and not _TECH.search(plain):
            kind = next((kind for kind, pattern in ((None, _EMPLOYER), ("good", _SOFT), ("must", _ASKED), ("unspecified", _WORK))
                         if (pattern.search if kind == "good" else pattern.match)(plain)), "text")
            if kind != "text":
                section = kind
                continue
        if section is not None:
            body = text[marker.end():] if marker else text
            for sentence in _SENTENCE.finditer(body):
                yield sentence[0], section


def _item(text, priority, source, terms, kind, names=None):
    if kind == "code" and not any(map(signals.can_show, terms)):
        return _item(text, priority, source, [], "manual_review", terms)
    if kind == "code":
        names, terms = terms, [term for term in terms if signals.can_show(term)]
    return {"text": redact(text), "priority": priority, "source": redact(source),
            "technologies": terms, "kind": kind, "operator": "or" if len(terms) > 1 else "single", "names": names or terms}


# Too general to find anybody with, and present in nearly every ad. They stay in the list, but do not make a job description usable.
_GENERAL = re.compile(r"(?:testing|automated tests?|apis?|web apis?|web services?|networking|algorithms?|data structures|microservices?|version control|code reviews?|"
                      r"distributed systems?|embedded systems?|real[- ]time systems?|data quality|data pipelines?|design patterns?|data mode(?:l|ll)ing|http|serverless|containers|"
                      r"object[- ]oriented.*|oop|github|gitlab|windows|macos|linux|unix|sap|yaml|xml|tls|ssl|responsive.*|cross[- ]browser.*|cloud|functional programming|end-to-end tests?|integration tests?|async|git|command line|continuous .*|event[- ]driven)", re.I)


def _written_as_a_name(match, text):
    """"Go" and "REST" are names, "go" and "rest" are words."""
    word = match[0]
    if word.casefold() == "rest":
        return word.isupper()
    if word.casefold() == "go":
        starts = not re.search(r"\w", re.split(r"[.!?:]\s+", text[:match.start()])[-1])
        return word == "Go" and (not starts or bool(re.match(r"\s*(?:[,;/).]|and\b|n?or\b|$)", text[match.end():])))
    if word.casefold() in {"c", "s3"}:
        return word.isupper() and not re.match(r"\d", text[match.end():]) and not re.search(r"\d-$|vitamin $", text[:match.start()], re.I)
    return word.casefold() not in {"express", "react", "flask", "rust", "swift", "ruby", "shell", "lambda"} or word[0].isupper()


def words(text):
    return [match for match in _TECH.finditer(text) if _written_as_a_name(match, text)]


def wide(text):
    """The short list and the public vocabulary together. Where two names overlap, the longer one counts."""
    found, end = [], 0
    for match in sorted([*words(text), *vocabulary.finditer(text)], key=lambda m: (m.start(), -m.end())):
        if match.start() >= end:
            found.append(match)
            end = match.end()
    return found


def parse_job(job, find=words):
    """Return a source-backed job and one follow-up on refusal. `find` gives the technology names in a sentence."""
    sections = section_requirements(job)
    items = []
    forbidden = set()
    for source, section in _headings(job):
        inherited = {"nice": "good", "must": "must"}.get(sections.get(source), section)
        for clause in re.split(r";\s*|,?\s+(?:but|however|although|while)\s+", source):
            clause = clause.strip()
            if _NO_PRIORITY.search(clause):
                continue
            if _NEGATIVE.search(clause):
                if _priority(clause, inherited) != "good":
                    forbidden.update(match[0].casefold() for match in find(clause))
                continue
            priority = _priority(clause, inherited)
            if _SOFT.search(clause):
                priority = "good"
            elif priority == "unspecified" and _CUE.search(clause):
                priority = "must"
            # In a comma list, a final "or" applies to the preceding alternatives.
            parts = [clause] if re.search(r",.*\bor\b", clause, re.I) else _CONJUNCTION.split(clause)
            for part in parts:
                part = part.strip(" ,")
                terms = list(dict.fromkeys(match[0] for match in find(part)))
                manual = _MANUAL.search(part)
                if manual or (not terms and (priority != "unspecified" or part == clause and inherited != "unspecified")):
                    items.append(_item(part, priority, source, [], "manual_review"))
                if not terms:
                    continue
                if re.search(r"\bor\b", part, re.I):
                    items.append(_item(part, priority, source, terms, "code"))
                else:
                    items.extend(_item(term, priority, source, [term], "code") for term in terms)
    for item in items:
        if item["kind"] == "code":
            item["excluded"] = [term for term in item["technologies"] if term.casefold() in forbidden]
    code = [item for item in items if item["kind"] == "code"]
    conflict = any(item["priority"] == "must" and item["excluded"] == item["technologies"] for item in code)
    if conflict:
        return {"jd_status": "refused", "reason": "Mandatory requirements contradict each other.",
                "follow_up": "Which technology should the mandatory requirement allow?", "requirements": items}
    if code and all(_GENERAL.fullmatch(term) for item in code if _asked(item) for term in item["technologies"]):
        return {"jd_status": "refused", "reason": "Only general terms are asked for, which nearly every project shows, or a technology is named without being part of the work.",
                "follow_up": "Which language, framework, database or tool should a public project demonstrate?", "requirements": items}
    if not any(item["excluded"] != item["technologies"] for item in code):
        return {"jd_status": "refused", "reason": "No concrete requirement can be checked in public code.",
                "follow_up": "What specific technology or coding practice should a public project demonstrate?",
                "requirements": items}
    return {"jd_status": "usable", "reason": None, "follow_up": None, "requirements": items}
