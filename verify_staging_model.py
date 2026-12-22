#!/usr/bin/env python3
"""
Verify that a model deployed on staging matches an exact MLflow Registry version.

Run this on the staging machine, which can reach the MLflow tracking server.
The MLflow artifact is downloaded to a temporary directory through the MLflow
HTTP endpoint, then compared with the model directory used by staging.

Example:
python verify_staging_model.py \
  --tracking-uri http://<storage-machine>:5000 \
  --model-name translation-en-il-high-resource \
  --version 1 \
  --staging-model-dir /opt/translation-models/en-il-high-resource

"""

from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path
from typing import Dict, Tuple

import mlflow


CHUNK_SIZE = 1024 * 1024
HASH_ALGORITHM = "sha256-dir-v1"


def hash_file(path: Path) -> Tuple[str, int]:
    digest = hashlib.sha256()
    size = 0

    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK_SIZE):
            digest.update(chunk)
            size += len(chunk)

    return digest.hexdigest(), size


def hash_directory(directory: Path) -> Tuple[str, Dict[str, str]]:
    """Hash file names, sizes and contents in deterministic relative-path order."""
    directory = directory.resolve()

    if not directory.exists():
        raise FileNotFoundError(f"Directory does not exist: {directory}")
    if not directory.is_dir():
        raise NotADirectoryError(f"Not a directory: {directory}")

    paths = sorted(
        directory.rglob("*"),
        key=lambda p: p.relative_to(directory).as_posix(),
    )

    aggregate = hashlib.sha256()
    aggregate.update((HASH_ALGORITHM + "\0").encode("utf-8"))
    file_hashes: Dict[str, str] = {}

    for path in paths:
        if path.is_symlink():
            raise ValueError(f"Symlinks are not supported: {path}")
        if not path.is_file():
            continue

        relative = path.relative_to(directory).as_posix()
        relative_bytes = relative.encode("utf-8")
        file_sha, file_size = hash_file(path)
        file_hashes[relative] = file_sha

        aggregate.update(len(relative_bytes).to_bytes(8, "big"))
        aggregate.update(relative_bytes)
        aggregate.update(file_size.to_bytes(8, "big"))
        aggregate.update(bytes.fromhex(file_sha))

    if not file_hashes:
        raise ValueError(f"No regular files found in model directory: {directory}")

    return aggregate.hexdigest(), file_hashes


def report_differences(source_files: Dict[str, str],
                       staging_files: Dict[str, str]) -> None:
    source_names = set(source_files)
    staging_names = set(staging_files)

    for name in sorted(source_names - staging_names):
        print(f"  Missing on staging: {name}")
    for name in sorted(staging_names - source_names):
        print(f"  Extra on staging:   {name}")
    for name in sorted(source_names & staging_names):
        if source_files[name] != staging_files[name]:
            print(f"  Content differs:    {name}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare a staging model with an exact MLflow model version."
    )
    parser.add_argument("--tracking-uri", required=True,
                        help="MLflow server URL, e.g. http://storage-host:5000")
    parser.add_argument("--model-name", required=True,
                        help="Registered MLflow model name")
    parser.add_argument("--version", required=True,
                        help="Exact MLflow model version, e.g. 1")
    parser.add_argument("--staging-model-dir", required=True, type=Path,
                        help="Downloaded model directory on the staging host")
    args = parser.parse_args()

    mlflow.set_tracking_uri(args.tracking_uri)
    model_uri = f"models:/{args.model_name}/{args.version}"

    try:
        print(f"MLflow server: {args.tracking_uri}")
        print(f"Registry model: {args.model_name}")
        print(f"Model version: {args.version}")
        print(f"Model URI: {model_uri}")
        print("\nDownloading the registered artifact through MLflow...")

        with tempfile.TemporaryDirectory(prefix="mlflow-sha-check-") as temp:
            source_dir = Path(
                mlflow.artifacts.download_artifacts(
                    artifact_uri=model_uri,
                    dst_path=temp,
                )
            )

            print(f"Downloaded MLflow artifact to temporary location: {source_dir}")
            print("Calculating MLflow artifact checksum...")
            source_sha, source_files = hash_directory(source_dir)

            print("Calculating staging model checksum...")
            staging_sha, staging_files = hash_directory(args.staging_model_dir)

            print("\n" + "=" * 72)
            print(f"MLflow version SHA-256 : {source_sha}")
            print(f"Staging model SHA-256  : {staging_sha}")
            print("=" * 72)

            if source_sha == staging_sha:
                print("\nRESULT: MATCH")
                print("Staging contains the same files as the selected MLflow version.")
                return 0

            print("\nRESULT: MISMATCH")
            print("Staging does not exactly match the selected MLflow version.")
            print("\nFile-level differences:")
            report_differences(source_files, staging_files)
            return 1

    except Exception as exc:
        print(f"\nERROR: verification failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
