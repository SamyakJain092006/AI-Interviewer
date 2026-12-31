"""Which outside package a line of code imports.

An import names a library exactly, so any library can be checked without a list of patterns. Imports of the project's own modules
do not count: a file called redis.py is not Redis.
"""

from functools import lru_cache
from pathlib import PurePosixPath
import re

from .vocabulary import entry_for

_JS = re.compile(r"""^\s*(?:import|export)\b[^'"]*\bfrom\s*['"]([^'"]+)['"]|^\s*import\s*['"]([^'"]+)['"]|\b(?:require|import)\(\s*['"]([^'"]+)['"]\s*\)"""
                 r"""|^\s*\}\s*from\s*['"]([^'"]+)['"]""")
_FORMS = {
    **dict.fromkeys((".py", ".pyi"), re.compile(r"^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import\b|import\s+([A-Za-z_][\w.]*))")),
    **dict.fromkeys((".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte"), _JS),
    **dict.fromkeys((".java", ".kt", ".kts", ".scala"), re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)")),
    ".go": re.compile(r'^\s*(?:import\s+)?(?:[\w.]+\s+)?"([\w-]+(?:\.[\w-]+)+/[^"\s]+)"\s*$'),
    ".rs": re.compile(r"^\s*(?:pub(?:\([\w ]+\))?\s+)?(?:use|extern\s+crate)\s+(?:::)?([A-Za-z_][\w:]*)"),
    **dict.fromkeys((".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx"), re.compile(r"^\s*#\s*include\s*<([^>]+)>")),
    ".cs": re.compile(r"^\s*(?:global\s+)?using\s+(?:static\s+)?(?:\w+\s*=\s*)?([A-Z][\w.]*)\s*;"),
    ".rb": re.compile(r"""^\s*(?:require|gem)\s*\(?\s*['"]([^'"]+)['"]"""),
    ".php": re.compile(r"^\s*use\s+([A-Z][\w\\]*)"),
}
_OWN = re.compile(r"^\s*(?:package|namespace)\s+([\w.\\]+)", re.M)
# Packages whose name differs from the technology they are for.
_CLIENTS = {
    "postgresql": ("psycopg", "psycopg2", "asyncpg", "pg", "pq", "pgx", "npgsql", "postgres", "postgresql"),
    "mysql": ("mysql", "mysql2", "mysqldb", "pymysql", "mysqlconnector"), "sqlite": ("sqlite3", "sqlite", "rusqlite", "bettersqlite3"),
    "mongodb": ("pymongo", "motor", "mongoose", "mongodb", "mongo"), "redis": ("redis", "ioredis", "jedis", "lettuce", "stackexchangeredis", "goredis"),
    "kafka": ("kafka", "kafkajs", "confluentkafka", "sarama", "rdkafka", "kafkago"), "rabbitmq": ("pika", "amqplib", "amqp", "rabbitmq", "lapin"),
    "amazonwebservices": ("boto3", "botocore", "awssdk", "awssdkgo", "amazonaws", "awscdk", "awscdklib"),
    "googlecloudplatformgcp": ("googlecloud",), "kubernetes": ("kubernetes", "k8s", "k8sio", "kube", "clientgo"),
    "pytorch": ("torch",), "scikitlearn": ("sklearn",), "opencv": ("cv2", "opencv", "opencv2"), "graphql": ("graphql", "graphene", "strawberry", "apolloserver", "apolloclient", "asyncgraphql", "gqlgen", "juniper"),
    "grpc": ("grpc", "grpcio", "tonic", "grpcjs"), "spring": ("springframework",), "springboot": ("springframeworkboot",), "elasticsearch": ("elasticsearch", "elastic"),
    "vue": ("vue", "vuejs"), "react": ("react", "reactdom"), "angular": ("angular",), "nodejs": ("node", "fs", "childprocess", "fspromises"),
    "pytest": ("pytest",), "junit": ("junit",), "jwt": ("jwt", "jsonwebtoken", "pyjwt", "jose"), "openai": ("openai",),
}


def _squeeze(text):
    return re.sub(r"[^a-z0-9]", "", text.casefold())


@lru_cache(maxsize=4096)
def packages_for(term):
    """The squeezed package names that stand for a technology."""
    entry = entry_for(term)
    names = {_squeeze(term), *(_squeeze(name) for name in (entry["names"] if entry else ()))}
    for name in tuple(names):
        names.update(_CLIENTS.get(name, ()))
    return frozenset(name for name in names if len(name) >= 2)


@lru_cache(maxsize=4096)
def spellings(term):
    """Words to look for in files, as somebody would write them."""
    entry = entry_for(term)
    names = {term, *(entry["names"] if entry else ())}
    for name in tuple(names):
        names.update(_CLIENTS.get(_squeeze(name), ()))
    return frozenset(name for name in names if len(name) >= 3 and re.fullmatch(r"[\w .@/+#-]+", name))


def own_roots(path, text, tops=()):
    """What an import of this file has to start with to mean the project itself."""
    suffix = PurePosixPath(path).suffix.casefold()
    if suffix in {".java", ".kt", ".kts", ".scala", ".cs", ".php"}:
        found = _OWN.search(text)
        if found:
            parts = re.split(r"[.\\]", found[1])
            return {".".join(parts[:1 if suffix in {".cs", ".php"} else 2]).casefold()}
        return set()
    return {top.casefold() for top in tops}


def imported(path, line):
    """The module that a line imports from outside, or None."""
    form = _FORMS.get(PurePosixPath(path).suffix.casefold())
    found = form.search(line) if form else None
    return next((group for group in found.groups() if group), None) if found else None


def shows(term, path, line, roots=frozenset()):
    """Does this line import the technology? `roots` are the project's own top names."""
    module = imported(path, line)
    if module is None or module.startswith((".", "/", "@/", "~/", "#")):
        return False
    suffix = PurePosixPath(path).suffix.casefold()
    parts = [part for part in re.split(r"::|[./\\:]", module) if part]
    if suffix in {".java", ".kt", ".kts", ".scala", ".cs", ".php"}:
        joined = ".".join(parts).casefold()
        if any(joined == root or joined.startswith(root + ".") for root in roots):
            return False
        pieces = parts[:3]   # com.mongodb.client, org.apache.kafka: the publisher stands in front, what follows are the library's own words
    elif suffix == ".go":
        if any(module.casefold().startswith(root) for root in roots if "/" in root):
            return False
        pieces = parts
    elif suffix in {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte"}:
        names = module.removeprefix("node:").split("/")
        pieces = names[:2] if module.startswith("@") else names[:1]
        if module.startswith("node:"):
            pieces = ["node"]
    elif suffix in {".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx"}:
        pieces = parts
    else:
        if parts and (parts[0].casefold() in roots or parts[0] in {"crate", "self", "super", "std", "core", "alloc"}):
            return False
        pieces = parts[:1] if suffix != ".py" else parts[:2]
    wanted = packages_for(term) - (frozenset() if suffix == ".py" else {"motor", "pika", "jose"})   # Python packages with everyday names
    squeezed = [_squeeze(piece) for piece in pieces]
    pairs = [a + b for a, b in zip(squeezed, squeezed[1:])]
    return any(piece in wanted or any(len(name) >= 5 and piece.startswith(name) for name in wanted) for piece in squeezed + pairs)
