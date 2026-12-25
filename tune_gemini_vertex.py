#!/usr/bin/env python3
"""Validate, upload, and run a Gemini 2.5 Flash SFT job on Vertex AI.

The local JSONL files are validated (including API token counts) before either
file is uploaded. Google Application Default Credentials are used for both
Vertex AI and Cloud Storage.

Required environment:
    GOOGLE_CLOUD_PROJECT=your-project-id
    MY_BUCKET=your-bucket-name

Optional environment:
    GOOGLE_CLOUD_LOCATION=us-central1

Example:
    python tune_gemini_vertex.py --train-file train.jsonl --val-file val.jsonl
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any


BASE_MODEL = "gemini-2.5-flash"
TUNED_MODEL_DISPLAY_NAME = "Orvyn Guide Gemini 2.5 Flash"
LOCATION_DEFAULT = "us-central1"
MAX_EXAMPLE_TOKENS = 131_072
MAX_JSONL_BYTES = 1_000_000_000
MAX_VALIDATION_EXAMPLES = 5_000
POLL_INTERVAL_SECONDS = 60
TERMINAL_STATES = {
    "JOB_STATE_SUCCEEDED",
    "JOB_STATE_FAILED",
    "JOB_STATE_CANCELLED",
}

LOGGER = logging.getLogger("gemini_vertex_tuning")


class DatasetValidationError(ValueError):
    """Raised when a JSONL file does not meet the Gemini tuning contract."""


def _validate_example_shape(example: Any, path: Path, line_number: int) -> list[dict[str, Any]]:
    """Validate one row and return normalized contents for token counting."""
    where = f"{path}:{line_number}"
    if not isinstance(example, dict) or set(example) != {"contents"}:
        raise DatasetValidationError(f"{where}: expected exactly one top-level 'contents' field")

    contents = example["contents"]
    if not isinstance(contents, list) or not contents:
        raise DatasetValidationError(f"{where}: 'contents' must be a non-empty list")

    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(contents):
        item_where = f"{where}: contents[{index}]"
        if not isinstance(item, dict) or set(item) != {"role", "parts"}:
            raise DatasetValidationError(f"{item_where}: expected exactly 'role' and 'parts'")

        role = item["role"]
        if not isinstance(role, str) or role.lower() not in {"user", "model"}:
            raise DatasetValidationError(f"{item_where}: role must be 'user' or 'model'")

        parts = item["parts"]
        if not isinstance(parts, list) or not parts:
            raise DatasetValidationError(f"{item_where}: 'parts' must be a non-empty list")

        normalized_parts: list[dict[str, str]] = []
        for part_index, part in enumerate(parts):
            part_where = f"{item_where}: parts[{part_index}]"
            if not isinstance(part, dict) or set(part) != {"text"}:
                raise DatasetValidationError(f"{part_where}: expected a text-only part")
            text = part["text"]
            if not isinstance(text, str) or not text.strip():
                raise DatasetValidationError(f"{part_where}: text must be a non-empty string")
            normalized_parts.append({"text": text})

        normalized.append({"role": role.lower(), "parts": normalized_parts})

    if normalized[-1]["role"] != "model":
        raise DatasetValidationError(f"{where}: supervised examples must end with a model response")
    if not any(item["role"] == "user" for item in normalized):
        raise DatasetValidationError(f"{where}: example must contain at least one user turn")
    return normalized


def _count_tokens_with_retry(client: Any, contents: list[dict[str, Any]], where: str) -> int:
    """Count a sample's tokens, retrying transient Vertex/API errors."""
    from google.genai import errors

    max_attempts = 5
    for attempt in range(max_attempts):
        try:
            result = client.models.count_tokens(model=BASE_MODEL, contents=contents)
            token_count = getattr(result, "total_tokens", None)
            if type(token_count) is not int or token_count < 0:
                raise RuntimeError(f"{where}: token-count response did not include total_tokens")
            return token_count
        except errors.APIError as exc:
            code = getattr(exc, "code", None)
            transient = code == 429 or (isinstance(code, int) and code >= 500)
            if not transient or attempt == max_attempts - 1:
                raise RuntimeError(f"{where}: Vertex token counting failed: {exc}") from exc
            delay = min(30, 2 ** attempt)
            LOGGER.warning("Transient token-count error for %s (attempt %s/%s); retrying in %ss: %s",
                           where, attempt + 1, max_attempts, delay, exc)
            time.sleep(delay)
        except (TimeoutError, ConnectionError, OSError) as exc:
            if attempt == max_attempts - 1:
                raise RuntimeError(f"{where}: token counting failed after retries: {exc}") from exc
            delay = min(30, 2 ** attempt)
            LOGGER.warning("Transient network error for %s (attempt %s/%s); retrying in %ss: %s",
                           where, attempt + 1, max_attempts, delay, exc)
            time.sleep(delay)
    raise AssertionError("unreachable")


def validate_jsonl_file(path: str | Path, client: Any, *, label: str) -> int:
    """Validate every JSONL row and enforce Gemini's per-example token limit.

    The file must contain one JSON object per line in the text-only Gemini
    content format: {"contents": [{"role": "user"|"model", "parts":
    [{"text": "..."}]}]}. Token counts are obtained from Gemini's CountTokens
    API for the selected base model rather than estimated locally.

    Returns the number of validated examples. This is deliberately separate
    from upload/job submission so callers can validate before writing to GCS.
    """
    dataset_path = Path(path)
    if not dataset_path.is_file():
        raise DatasetValidationError(f"{label} dataset does not exist: {dataset_path}")
    size = dataset_path.stat().st_size
    if size == 0:
        raise DatasetValidationError(f"{label} dataset is empty: {dataset_path}")
    if size > MAX_JSONL_BYTES:
        raise DatasetValidationError(
            f"{label} dataset is {size:,} bytes; Vertex JSONL files may not exceed 1 GB"
        )

    example_count = 0
    with dataset_path.open("r", encoding="utf-8-sig", newline="") as stream:
        for line_number, raw_line in enumerate(stream, start=1):
            if not raw_line.strip():
                raise DatasetValidationError(f"{dataset_path}:{line_number}: blank lines are not allowed")
            try:
                example = json.loads(raw_line)
            except json.JSONDecodeError as exc:
                raise DatasetValidationError(
                    f"{dataset_path}:{line_number}: invalid JSON: {exc.msg}"
                ) from exc

            contents = _validate_example_shape(example, dataset_path, line_number)
            tokens = _count_tokens_with_retry(client, contents, f"{dataset_path}:{line_number}")
            if tokens > MAX_EXAMPLE_TOKENS:
                raise DatasetValidationError(
                    f"{dataset_path}:{line_number}: {tokens:,} tokens exceeds the "
                    f"{MAX_EXAMPLE_TOKENS:,}-token per-example tuning limit"
                )

            example_count += 1
            if example_count % 100 == 0:
                LOGGER.info("Validated %s examples from %s", example_count, label)

    if example_count == 0:
        raise DatasetValidationError(f"{label} dataset contains no examples: {dataset_path}")
    LOGGER.info("Validated %s examples from %s (%s bytes)", example_count, label, size)
    return example_count


def _require_dependencies() -> None:
    try:
        import google.genai  # noqa: F401
        import google.cloud.storage  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependencies. Install them with: "
            "python -m pip install --upgrade google-genai google-cloud-storage"
        ) from exc


def _configure_environment() -> tuple[str, str]:
    os.environ["GOOGLE_GENAI_USE_ENTERPRISE"] = "true"
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", LOCATION_DEFAULT)
    project = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    location = os.environ.get("GOOGLE_CLOUD_LOCATION", "").strip()
    if not project:
        raise RuntimeError("Set GOOGLE_CLOUD_PROJECT to your Google Cloud project ID.")
    if not location:
        raise RuntimeError("GOOGLE_CLOUD_LOCATION cannot be empty.")
    if location != LOCATION_DEFAULT:
        raise RuntimeError(
            f"Gemini 2.5 tuning requires a regional endpoint; this script is configured "
            f"for {LOCATION_DEFAULT!r}, but GOOGLE_CLOUD_LOCATION is {location!r}."
        )
    return project, location


def _upload_dataset(storage_client: Any, bucket_name: str, source: Path, object_name: str,
                    *, overwrite: bool) -> str:
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(object_name)
    if not overwrite and blob.exists():
        raise RuntimeError(
            f"gs://{bucket_name}/{object_name} already exists; choose another bucket/object or pass --overwrite"
        )
    blob.upload_from_filename(str(source), content_type="application/jsonl", timeout=600)
    return f"gs://{bucket_name}/{object_name}"


def _check_upload_targets(storage_client: Any, bucket_name: str, *, overwrite: bool) -> None:
    """Check both destination objects before uploading either dataset."""
    if overwrite:
        return
    bucket = storage_client.bucket(bucket_name)
    existing = [name for name in ("train.jsonl", "val.jsonl") if bucket.blob(name).exists()]
    if existing:
        joined = ", ".join(f"gs://{bucket_name}/{name}" for name in existing)
        raise RuntimeError(f"Refusing to overwrite existing dataset object(s): {joined}; pass --overwrite")


def _job_state(job: Any) -> str:
    state = getattr(job, "state", None)
    return str(getattr(state, "value", state) or "UNKNOWN")


def wait_for_tuning_job(client: Any, job: Any, *, interval: int = POLL_INTERVAL_SECONDS) -> Any:
    """Poll every interval seconds until success or a terminal failure state."""
    name = getattr(job, "name", None)
    if not name:
        raise RuntimeError("Tuning API returned a job without a resource name.")

    consecutive_errors = 0
    while True:
        state = _job_state(job)
        LOGGER.info("Tuning job state: %s", state)
        if state in TERMINAL_STATES:
            if state != "JOB_STATE_SUCCEEDED":
                detail = getattr(job, "error", None) or getattr(job, "state_message", None)
                raise RuntimeError(f"Tuning job ended in {state}: {detail or 'no error details returned'}")
            return job

        time.sleep(interval)
        try:
            job = client.tunings.get(name=name)
            consecutive_errors = 0
        except Exception as exc:  # SDK may expose transport and API failures through different classes.
            consecutive_errors += 1
            LOGGER.exception("Could not refresh tuning job status (%s/5)", consecutive_errors)
            if consecutive_errors >= 5:
                raise RuntimeError(f"Unable to poll tuning job {name} after 5 consecutive failures") from exc
            # Keep the required 60-second cadence; the next get is attempted after another interval.


def test_tuned_endpoint(client: Any, endpoint: str, prompt: str) -> str:
    """Run a smoke inference against the tuned endpoint with thinking disabled."""
    from google.genai import types

    response = client.models.generate_content(
        model=endpoint,
        contents=prompt,
        config=types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("The tuned endpoint returned no text in the smoke inference.")
    return text.strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, default=Path("train.jsonl"),
                        help="Local training JSONL to validate and upload (default: train.jsonl)")
    parser.add_argument("--val-file", type=Path, default=Path("val.jsonl"),
                        help="Local validation JSONL to validate and upload (default: val.jsonl)")
    parser.add_argument("--bucket", default=os.environ.get("MY_BUCKET"),
                        help="Existing GCS bucket name (or set MY_BUCKET); uploads as train.jsonl and val.jsonl")
    parser.add_argument("--overwrite", action="store_true",
                        help="Allow replacing existing gs://BUCKET/train.jsonl and val.jsonl")
    parser.add_argument("--smoke-prompt", default="Reply with a short greeting.",
                        help="Prompt for post-tuning endpoint verification")
    parser.add_argument("--no-smoke-test", action="store_true",
                        help="Skip the post-tuning inference smoke test")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = parse_args()
    try:
        _require_dependencies()
        project, location = _configure_environment()
        bucket_name = (args.bucket or "").strip()
        if not bucket_name:
            raise RuntimeError("Set MY_BUCKET or pass --bucket with an existing Cloud Storage bucket name.")
        if bucket_name.startswith("gs://") or "/" in bucket_name:
            raise RuntimeError("--bucket must be a bucket name only, without gs:// or an object path.")

        from google import genai
        from google.cloud import storage
        from google.genai import types

        # The SDK reads project, location, and enterprise mode from these env vars.
        client = genai.Client()
        try:
            storage_client = storage.Client(project=project)
            train_count = validate_jsonl_file(args.train_file, client, label="training")
            val_count = validate_jsonl_file(args.val_file, client, label="validation")
            if val_count > MAX_VALIDATION_EXAMPLES:
                raise DatasetValidationError(
                    f"Validation has {val_count:,} examples; the documented maximum is "
                    f"{MAX_VALIDATION_EXAMPLES:,}."
                )

            LOGGER.info("Both datasets validated. Uploading to gs://%s/", bucket_name)
            _check_upload_targets(storage_client, bucket_name, overwrite=args.overwrite)
            train_uri = _upload_dataset(storage_client, bucket_name, args.train_file,
                                        "train.jsonl", overwrite=args.overwrite)
            val_uri = _upload_dataset(storage_client, bucket_name, args.val_file,
                                      "val.jsonl", overwrite=args.overwrite)
            LOGGER.info("Uploaded %s training and %s validation examples", train_count, val_count)
            LOGGER.info("Training data: %s", train_uri)
            LOGGER.info("Validation data: %s", val_uri)

            job = client.tunings.tune(
                base_model=BASE_MODEL,
                training_dataset=types.TuningDataset(gcs_uri=train_uri),
                config=types.CreateTuningJobConfig(
                    validation_dataset=types.TuningValidationDataset(gcs_uri=val_uri),
                    tuned_model_display_name=TUNED_MODEL_DISPLAY_NAME,
                    epoch_count=4,
                    learning_rate_multiplier=1.0,
                    adapter_size=types.AdapterSize.ADAPTER_SIZE_FOUR,
                ),
            )
            LOGGER.info("Submitted tuning job: %s", getattr(job, "name", "<unknown>"))
            job = wait_for_tuning_job(client, job, interval=POLL_INTERVAL_SECONDS)

            tuned_model = getattr(job, "tuned_model", None)
            endpoint = getattr(tuned_model, "endpoint", None)
            if not isinstance(endpoint, str) or not endpoint:
                raise RuntimeError("Tuning succeeded, but the response did not contain tuned_model.endpoint.")

            print(f"TUNED_MODEL_ENDPOINT={endpoint}")
            if not args.no_smoke_test:
                output = test_tuned_endpoint(client, endpoint, args.smoke_prompt)
                print("SMOKE_TEST_RESPONSE:")
                print(output)
            return 0
        finally:
            client.close()
    except KeyboardInterrupt:
        LOGGER.error("Interrupted. The remote tuning job may continue; inspect it in Vertex AI before resubmitting.")
        return 130
    except Exception as exc:
        LOGGER.error("Tuning workflow failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
