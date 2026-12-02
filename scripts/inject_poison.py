#!/usr/bin/env python3
"""Inyecta un unico mensaje invalido de forma controlada."""

from __future__ import annotations

import argparse
import uuid

import boto3


def inject(queue_url: str, client=None) -> str:
    sqs = client or boto3.client("sqs")
    nonce = uuid.uuid4().hex
    response = sqs.send_message(
        QueueUrl=queue_url,
        MessageBody='{"schema_version":999,"reason":"controlled-poison"}',
        MessageGroupId="controlled-poison",
        MessageDeduplicationId=nonce,
    )
    return response["MessageId"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("queue_url")
    args = parser.parse_args()
    print(inject(args.queue_url))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
