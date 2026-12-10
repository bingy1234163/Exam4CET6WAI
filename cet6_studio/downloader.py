"""Download real past CET-6 exam datasets from public repositories for local study/benchmarking.

IMPORTANT: Downloaded past CET-6 exams are copyrighted by their original publishers/NEEA
and are intended strictly for local benchmarking, research, and personal study.
Raw downloaded files live under data/raw/ which is gitignored.
"""

import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

CETPATH_RELEASE_BASE = "https://github.com/luohui1/CETPath/releases/download/data-v1"

SOURCES: Dict[str, Dict[str, str]] = {
    "cetpath": {
        "type": "tarball",
        "description": "luohui1/CETPath data-v1 (68 CET-6 papers in PDF + structured JSON + word positions)",
        "papers_url": f"{CETPATH_RELEASE_BASE}/cetpath-papers.tar.gz",
        "dict_url": f"{CETPATH_RELEASE_BASE}/cetpath-dict.tar.gz",
        "audio_url": f"{CETPATH_RELEASE_BASE}/cetpath-audio.tar.gz",
    },
    "english-past-papers": {
        "type": "git",
        "description": "Aron0525/English-past-papers (76 CET-6 sets 2012-2026, ~2.3GB full repo)",
        "repo_url": "https://github.com/Aron0525/English-past-papers.git",
    },
    "cet6-2025-2026": {
        "type": "git",
        "description": "Gatsby666-jay/CET6-2025-2026 (2025-2026 CET-6 papers, explanations & audio)",
        "repo_url": "https://github.com/Gatsby666-jay/CET6-2025-2026.git",
    },
}


def _download_file(url: str, dest: Path, force: bool = False) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force and dest.stat().st_size > 0:
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": "Exam4CET6WAI/0.1"})
    with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out)
    return dest


def _extract_tar_gz(archive: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tf:
        # Safe extraction preventing path traversal
        base = target_dir.resolve()
        for member in tf.getmembers():
            member_path = (target_dir / member.name).resolve()
            if not str(member_path).startswith(str(base)):
                raise ValueError(f"Unsafe path in tarball: {member.name}")
        tf.extractall(target_dir)


def download_source(
    source: str,
    raw_dir: Path,
    include_audio: bool = False,
    include_dict: bool = False,
    force: bool = False,
) -> Dict[str, object]:
    """Download a configured past-exam source into raw_dir/<source>."""
    if source not in SOURCES:
        raise ValueError(f"Unknown source {source!r}. Available: {sorted(SOURCES)}")

    meta = SOURCES[source]
    target = raw_dir / source
    target.mkdir(parents=True, exist_ok=True)

    if meta["type"] == "tarball":
        downloaded: List[str] = []
        papers_tar = _download_file(meta["papers_url"], target / "cetpath-papers.tar.gz", force=force)
        downloaded.append(str(papers_tar))
        extracted = target / "extracted"
        if force or not (extracted / "papers").exists():
            _extract_tar_gz(papers_tar, extracted)

        if include_dict:
            dict_tar = _download_file(meta["dict_url"], target / "cetpath-dict.tar.gz", force=force)
            downloaded.append(str(dict_tar))
            _extract_tar_gz(dict_tar, extracted)

        if include_audio:
            audio_tar = _download_file(meta["audio_url"], target / "cetpath-audio.tar.gz", force=force)
            downloaded.append(str(audio_tar))
            _extract_tar_gz(audio_tar, extracted)

        cet6_files = sorted((extracted / "papers").glob("cet6-*.json"))
        return {
            "source": source,
            "status": "ok",
            "downloaded": downloaded,
            "extracted_dir": str(extracted),
            "cet6_json_count": len(cet6_files),
        }

    # Git-based source
    repo_dir = target / "repo"
    if repo_dir.exists() and force:
        shutil.rmtree(repo_dir)
    if not repo_dir.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", meta["repo_url"], str(repo_dir)],
            check=True,
        )
    else:
        subprocess.run(["git", "-C", str(repo_dir), "pull", "--ff-only"], check=False)

    return {
        "source": source,
        "status": "ok",
        "repo_dir": str(repo_dir),
    }


def list_sources() -> List[Dict[str, str]]:
    return [{"name": k, "type": v["type"], "description": v["description"]} for k, v in SOURCES.items()]
