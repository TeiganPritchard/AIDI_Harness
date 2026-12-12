"""Check the AIDI harness routes, skills and local Markdown links."""

import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
ROUTES = {f"workflows/A{number}.md" for number in (3, 4, 5)}
SKILLS = {
    ".agents/skills/assignment-decision/SKILL.md",
    ".agents/skills/assignment-review/SKILL.md",
}
CORE = {"AGENTS.md", "CONTEXT.md", "PROJECT.md", "GLOSSARY.md", "README.md", *ROUTES, *SKILLS}
LINK = re.compile(r"\[[^\[\]\n]+\]\(([^()\n]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)(?:\s+#+)?$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def markdown_lines(text: str):
    fence = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
        elif fence is None:
            yield number, line


def markdown_anchors(text: str) -> set[str]:
    counts: Counter[str] = Counter()
    anchors = set()
    for _, line in markdown_lines(text):
        match = HEADING.match(line)
        if match:
            heading = re.sub(r"[^\w\s-]", "", match.group(1).strip().lower())
            slug = heading.replace(" ", "-")
            suffix = counts[slug]
            anchors.add(f"{slug}-{suffix}" if suffix else slug)
            counts[slug] += 1
    return anchors


def check(root: Path) -> tuple[list[str], int]:
    root = root.resolve()
    failures = [f"Missing harness file {name}" for name in sorted(CORE) if not (root / name).is_file()]
    if failures:
        return failures, 0

    documents = {root / name for name in CORE}
    documents.update(root.glob("A[345].md"))
    documents.update((root / "references").glob("*.md"))
    documents.update((root / ".agents" / "skills").glob("*/SKILL.md"))
    text = {path: path.read_text(encoding="utf-8-sig") for path in sorted(documents)}

    if "CONTEXT.md" not in LINK.findall(text[root / "AGENTS.md"]):
        failures.append("AGENTS.md should link to the CONTEXT.md route map.")
    linked_routes = set(LINK.findall(text[root / "CONTEXT.md"]))
    for name in sorted((ROUTES | SKILLS) - linked_routes):
        failures.append(f"CONTEXT.md is missing the route to {name}.")

    active_line = next((line for line in text[root / "PROJECT.md"].splitlines() if line.startswith("**Active assignment**")), "")
    if len(ROUTES.intersection(LINK.findall(active_line))) != 1:
        failures.append("PROJECT.md should link its active assignment to exactly one assignment workflow.")

    anchors = {}
    for path, content in text.items():
        if path.name == "SKILL.md":
            frontmatter = content.split("---", maxsplit=2)
            expected = f"name: {path.parent.name}"
            if len(frontmatter) != 3 or frontmatter[0] or expected not in frontmatter[1].splitlines():
                failures.append(f"{path.relative_to(root)} should declare {expected} in YAML frontmatter.")

        for number, line in markdown_lines(content):
            for link in LINK.findall(line):
                url = urlsplit(link.strip().strip("<>"))
                if url.scheme or url.netloc:
                    continue
                target = (path.parent / unquote(url.path)).resolve() if url.path else path
                location = f"{path.relative_to(root)}:{number}"
                if not target.is_relative_to(root) or not target.exists():
                    failures.append(f"{location} has an unresolved repository link to {link}.")
                elif url.fragment and target.suffix.lower() == ".md":
                    if target not in anchors:
                        anchors[target] = markdown_anchors(target.read_text(encoding="utf-8-sig"))
                    if unquote(url.fragment) not in anchors[target]:
                        failures.append(f"{location} has an unresolved heading link to {link}.")

    return failures, len(text)


def main() -> int:
    failures, checked = check(ROOT)
    if failures:
        print("Harness check failed.")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(f"Harness check passed for {len(ROUTES)} assignment routes and {checked} Markdown files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
