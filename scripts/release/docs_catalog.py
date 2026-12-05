"""Generate documentation versions from stable ScyllaDB release tags."""

import re
import subprocess


def release_catalog(root, tags=None):
    if tags is None:
        tags = subprocess.check_output(
            ["git", "tag", "--list", "*-scylla"],
            cwd=root,
            text=True,
        ).splitlines()
    # Include historical four-part releases such as 3.24.7.1-scylla.
    tags = [
        tag
        for tag in tags
        if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:\.[0-9]+)?-scylla", tag)
    ]
    tags.sort(key=lambda tag: tuple(map(int, tag[:-7].split("."))))
    if not tags:
        raise ValueError(
            "No stable ScyllaDB release tags found; fetch all tags first."
        )
    return {"TAGS": tags, "LATEST_VERSION": tags[-1]}


def prepare(root, tags=None, overrides=None):
    """Update catalog assignments without changing other Sphinx settings."""
    conf = root / "docs/conf.py"
    text = conf.read_text()
    catalog = release_catalog(root, tags)
    for name, value in {**catalog, **(overrides or {})}.items():
        text, count = re.subn(
            r"^" + re.escape(name) + r" = (?:\[\n[\s\S]*?^\]|[^\n]+)$",
            lambda match: name + " = " + repr(value),
            text,
            flags=re.M,
        )
        if count != 1:
            raise ValueError(
                "Unexpected documentation catalog layout: " + name
            )
    conf.write_text(text)
    return catalog
