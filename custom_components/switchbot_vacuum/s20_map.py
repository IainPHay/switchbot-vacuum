"""Validate the S20's shadow map metadata for the shared map renderer."""
from __future__ import annotations

import re
from typing import Any


def s20_map_location(props: dict) -> tuple[str, str, str, dict[str, Any]] | None:
    """Return validated S3 parameters, or None when no map is available."""
    info, creds = props.get(1055), props.get(1130)
    if info is None or creds is None:
        return None
    if not isinstance(info, dict) or not isinstance(creds, dict):
        raise ValueError("Invalid map metadata")
    bucket, resource = props.get(1028), info.get("resource")
    region = props.get(1031) or "eu-central-1"
    if (not isinstance(bucket, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket)
            or ".." in bucket or not isinstance(resource, str) or not resource
            or len(resource) > 1024 or "://" in resource or ".." in resource.split("/")
            or not isinstance(region, str)
            or not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-\d+", region)):
        raise ValueError("Invalid map location")
    keys = {"AccessKeyId": "accessKeyId", "SecretAccessKey": "secretAccessKey",
            "SessionToken": "sessionToken"}
    normalized = {key: creds.get(key) or creds.get(alias) for key, alias in keys.items()}
    if not all(isinstance(value, str) and value for value in normalized.values()):
        raise ValueError("Invalid map credentials")
    return bucket, resource, region, normalized
