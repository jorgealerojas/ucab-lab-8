#!/usr/bin/env python3
"""Elimina objetos y marcadores de un bucket exacto antes del cleanup."""

from __future__ import annotations

import argparse

import boto3


def empty_bucket(bucket: str, client=None) -> int:
    s3 = client or boto3.client("s3")
    paginator = s3.get_paginator("list_object_versions")
    deleted = 0
    for page in paginator.paginate(Bucket=bucket):
        objects = [
            {"Key": item["Key"], "VersionId": item["VersionId"]}
            for group in ("Versions", "DeleteMarkers")
            for item in page.get(group, [])
        ]
        for start in range(0, len(objects), 1000):
            batch = objects[start : start + 1000]
            if batch:
                s3.delete_objects(Bucket=bucket, Delete={"Objects": batch, "Quiet": True})
                deleted += len(batch)
    return deleted


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bucket")
    args = parser.parse_args()
    print(empty_bucket(args.bucket))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
