"""Tour of pyutils-kit: build a deployment report and log it as JSON.

Settings arrive as strings, a timestamp has no timezone, an API response is
nested, and the report must not leak the token. Each step uses one or two
helpers. Run it from the repository root:

    uv run python packages/pyutils-kit/examples/basic_usage.py
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

import pyutils_kit
from pyutils_kit import (
    DEFAULT_SENSITIVE_KEYS,
    ConversionError,
    deep_merge,
    format_bytes,
    format_duration,
    get_in,
    mask_secret,
    parse_bytes,
    parse_datetime,
    redact,
    slugify,
    to_bool,
    to_int,
    to_jsonable,
    truncate,
)

IST = timezone(timedelta(hours=5, minutes=30))


class Status(Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass
class Deployment:
    service: str
    status: Status
    started: datetime
    duration: str
    artifact_size: str
    regions: set[str]


def main() -> None:
    print(f"pyutils-kit {pyutils_kit.__version__}\n")

    # 1. Settings arrive as strings, for example from environment variables.
    #    Convert them strictly: a typo raises instead of becoming a guess.
    env = {
        "DEPLOY_TIMEOUT": "900",
        "DEPLOY_DRY_RUN": "off",
        "MAX_ARTIFACT": "1.5 GiB",
        "DEPLOY_RETRIES": "three",
        "API_TOKEN": "sk-example-not-a-real-key-0123456789",
    }
    timeout = to_int(env["DEPLOY_TIMEOUT"])
    dry_run = to_bool(env["DEPLOY_DRY_RUN"])
    max_artifact = parse_bytes(env["MAX_ARTIFACT"])
    retries = to_int(env["DEPLOY_RETRIES"], default=3)  # bad value: use the default
    print("Settings")
    print(f"  timeout:      {format_duration(timeout)}")
    print(f"  dry run:      {dry_run}")
    print(f"  max artifact: {format_bytes(max_artifact, binary=True)}")
    print(f"  retries:      {retries}")
    print(f"  token:        {mask_secret(env['API_TOKEN'])}")

    try:
        to_bool("maybe")
    except ConversionError as exc:
        print(f"  rejected:     {exc}\n")

    # 2. A nested API response: read values by path, with a default for gaps.
    response = {
        "service": {
            "name": "Billing API (EU)",
            "regions": [{"id": "eu-west"}, {"id": "eu-central"}],
            "started_at": "2026-12-04 10:15:00",  # no timezone
        }
    }
    name = get_in(response, "service.name")
    second_region = get_in(response, "service.regions.1.id")
    third_region = get_in(response, "service.regions.2.id", default="none")
    print("Response")
    print(f"  service:      {name}")
    print(f"  regions:      {second_region}, then {third_region}")

    # 3. A timestamp without a timezone must say which zone it is in.
    started = parse_datetime(get_in(response, "service.started_at"), assume_tz=IST)
    print(f"  started:      {started.isoformat()}\n")

    # 4. Build the report: rich Python objects, formatted for people.
    deployment = Deployment(
        service=slugify(name),
        status=Status.SUCCEEDED,
        started=started,
        duration=format_duration(3725.4),
        artifact_size=format_bytes(1_234_567_890),
        regions={region["id"] for region in response["service"]["regions"]},
    )
    notes = (
        "Rolled out the new invoice renderer to every EU region after the "
        "canary in eu-west stayed healthy for an hour."
    )

    # 5. Log it as strict JSON: convert, add context, then hide secrets.
    #    Matching is exact, so "API_TOKEN" is added to the default key names.
    record = deep_merge(
        {"level": "info", "env": env},
        {"deployment": to_jsonable(deployment), "notes": truncate(notes, 60)},
    )
    safe = redact(record, keys=DEFAULT_SENSITIVE_KEYS | {"api_token"})
    print("Log record")
    print(json.dumps(safe, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
