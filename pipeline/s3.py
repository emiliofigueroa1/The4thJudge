"""Packaged release validation. The default action is local verification without a network client."""

import argparse, hashlib, json, os, re
from .contract import RUN, BUCKETS, ensure
from .prepare import encoded


def verify(folder):
    m = json.loads((folder / "report.json").read_text())
    rid = m["release_id"]
    ensure(re.fullmatch("[0-9a-f]{64}", rid), "Bad release ID")
    prefix = "v1/releases/" + rid + "/"
    manifest = folder / "objects" / "all-fights" / prefix / "manifest.json"
    doc = json.loads(manifest.read_bytes())
    ensure(doc["release_id"] == rid and set(doc["tables"]) == set(BUCKETS), "Unexpected manifest")
    objects = []
    base = {}
    for name, bucket in BUCKETS.items():
        info = doc["tables"][name]
        key = prefix + name + ".jsonl.gz"
        ensure((info["bucket"], info["key"]) == (bucket, key), "Unexpected object path")
        data = (folder / "objects" / bucket / key).read_bytes()
        ensure(hashlib.sha256(data).hexdigest() == info["sha256"], "Corrupted " + name)
        objects.append((bucket, key, data))
        base[name] = {k: v for k, v in info.items() if k != "key"}
    ensure(hashlib.sha256(encoded(base)).hexdigest() == rid, "Release ID mismatch")
    objects.append(("all-fights", prefix + "manifest.json", manifest.read_bytes()))
    return objects


def put(client, buckets, objects):
    for logical, key, data in objects:
        name = buckets[logical]
        try:
            client.put_object(
                Bucket=name,
                Key=key,
                Body=data,
                IfNoneMatch="*",
                ContentType="application/json" if key.endswith(".json") else "application/gzip",
                ServerSideEncryption="AES256",
                ChecksumAlgorithm="SHA256",
            )
        except client.exceptions.ClientError as e:
            if e.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                raise
            if client.get_object(Bucket=name, Key=key)["Body"].read() != data:
                raise RuntimeError("Remote release collision for " + key) from e


def current():
    build = json.loads((RUN / "report.json").read_bytes())["build_id"]
    ensure(re.fullmatch("[0-9a-f]{64}", build), "Invalid build")
    return RUN / "builds" / build


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-approved", action="store_true")
    args = parser.parse_args()
    objects = verify(current())
    if not args.upload_approved:
        print("Local verification passed. No upload.", len(objects), "objects including manifest.")
        return
    buckets = {
        name: os.environ[key]
        for name, key in [
            ("all-fights", "JUDGE_ALL_BUCKET"),
            ("decisions", "JUDGE_DECISION_BUCKET"),
            ("round-evidence", "JUDGE_ROUND_BUCKET"),
        ]
    }
    ensure(
        len(set(buckets.values())) == 3 and all(buckets.values()),
        "Three distinct S3 buckets required",
    )
    import boto3

    put(boto3.client("s3"), buckets, objects)
    print("S3 release published with manifest last.")


if __name__ == "__main__":
    main()
