"""Check tracked and proposed files from the repository root before publication."""

import ast
import json
import re
import subprocess
from pathlib import Path


def require(condition, message):
    if not condition:
        raise SystemExit(message)


names = (
    subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z"])
    .decode()
    .strip("\0")
    .split("\0")
)
ignored = subprocess.run(
    ["git", "check-ignore", "--no-index", "-z", "--stdin"],
    input=("\0".join(names) + "\0").encode(),
    capture_output=True,
    check=False,
)
require(
    ignored.returncode == 1, "Git includes an ignored file or exclusion check failed"
)
books = []
record = re.compile(
    r"\b\d+\s*[,|\t]\s*\d+\s*[,|\t]\s*(?:Not +)?Graduate\s*[,|\t]\s*(?:Yes|No)"
    r"(?:\s*[,|\t]\s*-?\d+(?:\.\d+)?){8}\s*[,|\t]\s*(?:Approved|Rejected)\b",
    re.IGNORECASE,
)
for name in names:
    path = Path(name)
    require(path.is_file() and not path.is_symlink(), "Missing file or symbolic link")
    if name.startswith(
        (
            "data/",
            "models/",
            "powerbi/",
            "assets/screenshots/",
            "assets/charts/",
            "notebooks/",
        )
    ):
        require(
            path.name == ".gitkeep" and not path.stat().st_size,
            "Private directory contains a publication candidate",
        )
    if path.suffix.lower() != ".png":
        text = path.read_text(encoding="utf-8-sig")
        require(
            not any(
                record.search(line.replace('"', "").replace("'", ""))
                for line in text.splitlines()
            ),
            f"Possible application record in {name}",
        )
    if path.suffix.lower() != ".ipynb":
        continue
    require(path.parent == Path("docs/notebooks"), "Unexpected notebook location")
    books.append(path.name[:2])
    book = json.loads(path.read_text(encoding="utf-8"))
    require(
        set(book) == {"cells", "metadata", "nbformat", "nbformat_minor"}
        and not book["metadata"],
        "Unexpected notebook metadata",
    )
    for cell in book["cells"]:
        source = "".join(cell["source"])
        require(
            "data:image" not in source.lower() and "attachment:" not in source.lower(),
            "Embedded notebook content",
        )
        keys = {"source", "cell_type", "metadata", "id"}
        if cell["cell_type"] == "code":
            keys.update({"outputs", "execution_count"})
            require(
                cell["outputs"] == [] and cell["execution_count"] is None,
                "Executed notebook in publication set",
            )
            ast.parse(source)
        else:
            require(cell["cell_type"] == "markdown", "Unexpected cell type")
        require(
            set(cell) == keys and not cell["metadata"],
            "Attachment or cell metadata present",
        )
require(
    sorted(books) == [f"{i:02}" for i in range(1, 8)], "Expected seven source notebooks"
)
print(f"Checked {len(names)} candidates and {len(books)} output-free notebooks")
