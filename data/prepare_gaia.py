# -*- coding: utf-8 -*-
"""Prepare a GAIA subset for AFlow-style agent evaluation.

The GAIA dataset is gated on Hugging Face. Before running this script, make sure
your Hugging Face account has accepted the dataset terms and that a token is
available through `huggingface-cli login`, `HF_TOKEN`, or
`HUGGINGFACE_HUB_TOKEN`.
"""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


DEFAULT_ENDPOINT = "https://hf-mirror.com"
DATASET_NAME = "gaia-benchmark/GAIA"
DATASET_CONFIG = "2023_all"

WEB_DEPENDENCY_PATTERNS = [
    r"\bwebsite\b",
    r"\bwebpage\b",
    r"\bweb page\b",
    r"\burl\b",
    r"\blink\b",
    r"\binternet\b",
    r"\bonline\b",
    r"\bgoogle\b",
    r"\byoutube\b",
    r"\bwikipedia\b",
    r"\bsearch\b",
    r"\bbrowse\b",
    r"\bcurrent\b",
    r"\btoday\b",
    r"\barxiv\b",
    r"\busgs\b",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare GAIA jsonl files for AFlow.")
    parser.add_argument("--hf-endpoint", default=DEFAULT_ENDPOINT, help="Hugging Face endpoint or mirror.")
    parser.add_argument("--output-dir", default="data/datasets", help="Where gaia_validate/test jsonl files go.")
    parser.add_argument("--files-dir", default="data/raw/GAIA/files", help="Where GAIA attachments are downloaded.")
    parser.add_argument("--cache-dir", default="data/raw/GAIA/cache", help="HF datasets cache directory.")
    parser.add_argument("--splits", nargs="+", default=["validation", "test"], choices=["validation", "test"])
    parser.add_argument("--levels", nargs="+", type=int, default=[1, 2], choices=[1, 2, 3])
    parser.add_argument("--max-per-split", type=int, default=50, help="Maximum examples per split after filtering.")
    parser.add_argument("--include-web", action="store_true", help="Do not apply the no-web heuristic filter.")
    parser.add_argument("--file-only", action="store_true", help="Keep only examples with an attached file.")
    parser.add_argument("--skip-files", action="store_true", help="Do not download attached files.")
    parser.add_argument(
        "--direct-download",
        action="store_true",
        help="Download GAIA parquet files directly through huggingface_hub instead of datasets.load_dataset.",
    )
    return parser.parse_args()


def get_field(row: Dict[str, Any], candidates: Iterable[str], default: Any = None) -> Any:
    lower_to_key = {str(key).lower(): key for key in row.keys()}
    for candidate in candidates:
        key = lower_to_key.get(candidate.lower())
        if key is not None:
            value = row.get(key)
            if value is not None:
                return value
    return default


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def row_level(row: Dict[str, Any]) -> Optional[int]:
    value = get_field(row, ["Level", "level"])
    if value is None:
        return None
    match = re.search(r"\d+", str(value))
    return int(match.group(0)) if match else None


def row_file_name(row: Dict[str, Any]) -> str:
    value = get_field(row, ["file_name", "File Name", "file", "files"], "")
    if isinstance(value, list):
        value = value[0] if value else ""
    return normalize_text(value)


def looks_web_dependent(question: str) -> bool:
    text = question.lower()
    return any(re.search(pattern, text) for pattern in WEB_DEPENDENCY_PATTERNS)


def annotated_tools(row: Dict[str, Any]) -> str:
    metadata = get_field(row, ["Annotator Metadata", "annotator_metadata"], {})
    if isinstance(metadata, dict):
        return normalize_text(metadata.get("Tools", ""))
    return normalize_text(metadata)


def annotation_uses_web(row: Dict[str, Any]) -> bool:
    tools = annotated_tools(row).lower()
    return any(term in tools for term in ["web browser", "search engine", "browser", "web search"])


def should_keep(row: Dict[str, Any], levels: List[int], include_web: bool, file_only: bool) -> bool:
    level = row_level(row)
    if level is not None and level not in levels:
        return False
    file_name = row_file_name(row)
    if file_only and not file_name:
        return False
    question = normalize_text(get_field(row, ["Question", "question"]))
    if not include_web and (looks_web_dependent(question) or annotation_uses_web(row)):
        return False
    return True


def download_attachment(file_name: str, split: str, files_dir: Path) -> Optional[str]:
    if not file_name:
        return None

    remote_path = file_name.replace("\\", "/")
    if not remote_path.startswith("2023/"):
        remote_path = f"2023/{split}/{remote_path}"

    target_dir = files_dir / split
    target_dir.mkdir(parents=True, exist_ok=True)
    local_path = target_dir / Path(remote_path).name
    return str(download_repo_file(remote_path, local_path).resolve())


def download_metadata(split: str, cache_dir: Path) -> Path:
    return download_repo_file(f"2023/{split}/metadata.parquet", cache_dir / split / "metadata.parquet")


def download_repo_file(remote_path: str, output_path: Path) -> Path:
    import requests

    if output_path.exists() and output_path.stat().st_size > 0:
        return output_path

    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    url = f"https://huggingface.co/datasets/{DATASET_NAME}/resolve/main/{remote_path}"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers=headers, stream=True, timeout=120, allow_redirects=True) as response:
        response.raise_for_status()
        with output_path.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    return output_path


def convert_row(row: Dict[str, Any], split: str, files_dir: Path, skip_files: bool) -> Dict[str, Any]:
    task_id = normalize_text(get_field(row, ["task_id", "Task ID", "id", "Id"]))
    question = normalize_text(get_field(row, ["Question", "question"]))
    answer = normalize_text(get_field(row, ["Final answer", "Final Answer", "answer"]))
    level = row_level(row)
    file_name = row_file_name(row)

    files = []
    if file_name:
        local_path = None if skip_files else download_attachment(file_name, split, files_dir)
        files.append(
            {
                "name": Path(file_name).name,
                "source": file_name,
                "path": local_path,
            }
        )

    return {
        "task_id": task_id,
        "question": question,
        "answer": answer,
        "level": level,
        "files": files,
        "metadata": {
            "source": DATASET_NAME,
            "config": DATASET_CONFIG,
            "split": split,
            "original_file_name": file_name,
        },
    }


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    args = parse_args()
    os.environ.setdefault("HF_ENDPOINT", args.hf_endpoint)

    from huggingface_hub import HfFolder

    if not (os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or HfFolder.get_token()):
        raise SystemExit(
            "GAIA is a gated Hugging Face dataset. Please accept access on the dataset page "
            "and run `huggingface-cli login`, or set HF_TOKEN/HUGGINGFACE_HUB_TOKEN before retrying."
        )

    output_dir = Path(args.output_dir)
    files_dir = Path(args.files_dir)
    cache_dir = Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    for split in args.splits:
        if args.direct_download:
            import pandas as pd

            metadata_path = download_metadata(split, cache_dir)
            split_rows = pd.read_parquet(metadata_path).to_dict(orient="records")
        else:
            from datasets import load_dataset

            dataset = load_dataset(DATASET_NAME, DATASET_CONFIG, cache_dir=str(cache_dir))
            if split not in dataset:
                print(f"Skip missing split: {split}")
                continue
            split_rows = dataset[split]

        converted: List[Dict[str, Any]] = []
        for row in split_rows:
            if not should_keep(row, args.levels, args.include_web, args.file_only):
                continue
            converted.append(convert_row(row, split, files_dir, args.skip_files))
            if len(converted) >= args.max_per_split:
                break

        suffix = "validate" if split == "validation" else "test"
        out_path = output_dir / f"gaia_{suffix}.jsonl"
        write_jsonl(out_path, converted)
        print(f"Wrote {len(converted)} examples to {out_path}")


if __name__ == "__main__":
    main()
