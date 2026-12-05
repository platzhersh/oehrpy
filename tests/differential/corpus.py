"""The real-world OPT corpus for differential testing against EHRBase.

The OPTs are not committed. ``manifest.json`` pins a commit of
``ehrbase/openEHR_SDK`` (Apache-2.0) and lists each file with its SHA-256;
:func:`fetch_corpus` downloads them once into a gitignored cache and checks
every hash, so a run always tests the same bytes.

Rebuild the manifest for a newer SDK commit with::

    python -m tests.differential.corpus --rebuild <commit-sha>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import httpx

HERE = Path(__file__).parent
MANIFEST = HERE / "manifest.json"
REPO_ROOT = HERE.parent.parent
CACHE_DIR = REPO_ROOT / ".cache" / "opt-corpus"

SOURCE_REPO = "ehrbase/openEHR_SDK"
SOURCE_DIR = "test-data/src/main/resources/operationaltemplate"


@dataclass(frozen=True)
class CorpusFile:
    """One pinned OPT of the corpus."""

    path: str  # path inside the source repository
    sha256: str
    size: int

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]


def _raw_url(commit: str, path: str) -> str:
    quoted = urllib.parse.quote(path)
    return f"https://raw.githubusercontent.com/{SOURCE_REPO}/{commit}/{quoted}"


def load_manifest(manifest: Path = MANIFEST) -> tuple[str, list[CorpusFile]]:
    """Return the pinned commit and the corpus files of the manifest."""
    data = json.loads(manifest.read_text(encoding="utf-8"))
    files = [CorpusFile(f["path"], f["sha256"], f["size"]) for f in data["files"]]
    return data["commit"], files


def fetch_corpus(
    manifest: Path = MANIFEST,
    cache_dir: Path = CACHE_DIR,
    client: httpx.Client | None = None,
) -> list[Path]:
    """Download missing corpus files into the cache and return their local paths.

    Raises:
        ValueError: If a downloaded or cached file does not match its SHA-256.
    """
    commit, files = load_manifest(manifest)
    target = cache_dir / commit[:12]
    target.mkdir(parents=True, exist_ok=True)
    own_client = client is None
    http = client or httpx.Client(timeout=60, follow_redirects=True)
    paths: list[Path] = []
    try:
        for entry in files:
            local = target / entry.name
            if not local.is_file() or _sha256(local.read_bytes()) != entry.sha256:
                response = http.get(_raw_url(commit, entry.path))
                response.raise_for_status()
                data = response.content
                if _sha256(data) != entry.sha256:
                    raise ValueError(f"SHA-256 mismatch for {entry.path} at {commit}")
                local.write_bytes(data)
            paths.append(local)
    finally:
        if own_client:
            http.close()
    return paths


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rebuild_manifest(commit: str, manifest: Path = MANIFEST) -> int:
    """Write a manifest listing every OPT in the SDK's test-data at ``commit``."""
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        tree = http.get(
            f"https://api.github.com/repos/{SOURCE_REPO}/git/trees/{commit}",
            params={"recursive": "1"},
        )
        tree.raise_for_status()
        paths = sorted(
            item["path"]
            for item in tree.json()["tree"]
            if item["path"].startswith(SOURCE_DIR + "/") and item["path"].endswith(".opt")
        )
        files = []
        for path in paths:
            response = http.get(_raw_url(commit, path))
            response.raise_for_status()
            files.append(
                {"path": path, "sha256": _sha256(response.content), "size": len(response.content)}
            )
    data = {
        "source": f"https://github.com/{SOURCE_REPO}",
        "license": "Apache-2.0",
        "commit": commit,
        "files": files,
    }
    manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--rebuild", metavar="COMMIT", help="rewrite manifest.json for COMMIT")
    args = parser.parse_args(argv)
    if args.rebuild:
        count = rebuild_manifest(args.rebuild)
        print(f"Wrote {MANIFEST} with {count} files at {args.rebuild}")
    else:
        paths = fetch_corpus()
        print(f"{len(paths)} corpus files ready in {paths[0].parent if paths else CACHE_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
