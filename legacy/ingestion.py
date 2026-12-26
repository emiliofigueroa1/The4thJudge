"""Publish one consistent pair of fight datasets. Local unless explicitly enabled."""
import fcntl
import gzip
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from collector import ALL_DB, DB, DECISIONS, ROOT

OUT = ROOT / 'ingestion-data'
ROUND = 'round-evidence'
FULL = 'all-fights'
DEC = 'decisions'
LATEST = 'v1/latest.json'
ORDER = {'events':'event_id', 'profiles':'fighter_id', 'fights':'fight_id',
         'participants':'fight_id,side', 'rounds':'fight_id,side,round_no',
         'edits':'edited_utc,fight_id,side,round_no,metric,rowid'}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(history, decisions):
    """Read both databases in a single transaction. Release locks before publishing."""
    files = {}
    manifest = {'schema_version': 1, 'datasets': {FULL:{}, DEC:{}}}
    with closing(sqlite3.connect(history.as_uri()+'?mode=ro', uri=True, timeout=30)) as db:
        db.row_factory = sqlite3.Row
        db.execute('ATTACH DATABASE ? AS judged', (decisions.as_uri()+'?mode=ro',))
        db.execute('BEGIN')
        ids = {r[0] for r in db.execute('SELECT fight_id FROM judged.fights')}
        expected = {r[0] for r in db.execute('SELECT fight_id FROM main.fights WHERE method IN (?,?,?)', DECISIONS)}
        if ids != expected or db.execute('SELECT 1 FROM judged.fights WHERE method IS NULL OR method NOT IN (?,?,?) LIMIT 1', DECISIONS).fetchone():
            raise ValueError('Decision archive does not match full history. Run collector sync first.')
        for schema, dataset in [('main',FULL), ('judged',DEC)]:
            if db.execute(f'PRAGMA {schema}.foreign_key_check').fetchone():
                raise ValueError(f'Broken reference in {dataset}')
            if db.execute(f'''SELECT 1 FROM {schema}.fights f LEFT JOIN {schema}.participants p USING(fight_id)
                    GROUP BY f.fight_id HAVING count(p.side) != 2 LIMIT 1''').fetchone():
                raise ValueError(f'Incomplete fighter pair in {dataset}')
            for table, order in ORDER.items():
                where = ''
                if dataset == DEC and table == 'events':
                    where = 'WHERE event_id IN (SELECT event_id FROM judged.fights)'
                if dataset == DEC and table == 'profiles':
                    where = 'WHERE fighter_id IN (SELECT fighter_id FROM judged.participants)'
                if table == 'edits':
                    where = f'WHERE fight_id IN (SELECT fight_id FROM {schema}.fights)'
                rows = db.execute(f'SELECT * FROM {schema}.{table} {where} ORDER BY {order}')
                raw = b''.join(encode(dict(row)) for row in rows)
                data = gzip.compress(raw, compresslevel=6, mtime=0)
                sha = digest(data)
                key = f'v1/{table}/{sha}.jsonl.gz'
                files[dataset,key] = data
                manifest['datasets'][dataset][table] = dict(key=key, rows=raw.count(b'\n'), sha256=sha)
    if not manifest['datasets'][FULL]['fights']['rows']:
        raise ValueError('Refusing to publish empty history')
    return files, encode(manifest)


class Local:
    def __init__(self, root, primary=FULL):
        self.primary = primary
        self.root = root

    def latest(self):
        path = self.root / self.primary / LATEST
        return path.read_bytes() if path.exists() else None

    def put(self, dataset, key, data, pointer=False):
        path = self.root / dataset / key
        if not pointer and path.exists() and path.read_bytes() == data:
            return 0
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp.write(data)
        os.replace(temp.name, path)
        return 1


class S3:
    def __init__(self, client, full, decisions, *, evidence=None):
        if not full or not decisions or full == decisions:
            raise ValueError('Configure two distinct S3 bucket names')
        self.client = client
        self.names = {FULL:full, DEC:decisions}
        self.primary = FULL
        if evidence is not None:
            if not evidence or evidence in (full,decisions):
                raise ValueError("Round evidence needs a separate bucket")
            self.names = {ROUND:evidence}
            self.primary = ROUND
        self.etag = None

    def latest(self):
        try:
            obj = self.client.get_object(Bucket=self.names[self.primary], Key=LATEST)
        except self.client.exceptions.NoSuchKey:
            self.etag = None
            return None
        self.etag = obj['ETag']
        return obj['Body'].read()

    def put(self, dataset, key, data, pointer=False):
        condition = {'IfMatch':self.etag} if pointer and self.etag else {'IfNoneMatch':'*'}
        try:
            self.client.put_object(Bucket=self.names[dataset], Key=key, Body=data,
                                   ContentType='application/json' if key.endswith('.json') else 'application/gzip',
                                   **condition)
        except self.client.exceptions.ClientError as exc:
            if not pointer and exc.response['ResponseMetadata']['HTTPStatusCode'] == 412:
                return 0  # Immutable object already exists after a previous partial run.
            raise
        return 1


def publish(store, files, manifest):
    previous = store.latest()
    if previous == manifest and not isinstance(store, Local):
        return 0
    known = set()
    if previous and not isinstance(store, Local):
        known = {(dataset, obj['key']) for dataset, tables in json.loads(previous)['datasets'].items()
                 for obj in tables.values()}
    writes = sum(store.put(dataset, key, data) for (dataset,key),data in files.items()
                 if (dataset,key) not in known)
    # One pointer commits both datasets. Consumers never need to scan old versions.
    writes += store.put(store.primary, f'v1/releases/{digest(manifest)}.json', manifest)
    if previous != manifest:
        writes += store.put(store.primary, LATEST, manifest, pointer=True)
    return writes


def run():
    # Serialize local dashboard, watch and manual exports before reading the databases.
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/'.publish.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return export_current()


def export_current():
    files, manifest = snapshot(ALL_DB, DB)
    local = publish(Local(OUT), files, manifest)
    tables = json.loads(manifest)['datasets']
    counts = ', '.join(f"{name}={t['fights']['rows']}" for name,t in tables.items())
    status = f'Ingestion {counts}, local writes={local}'
    if os.environ.get('JUDGE_S3_ENABLED') == '1':
        import boto3
        s3 = S3(boto3.client('s3'), os.environ['JUDGE_ALL_BUCKET'], os.environ['JUDGE_DECISION_BUCKET'])
        status += f', S3 writes={publish(s3, files, manifest)}'
    return status


if __name__ == '__main__':
    print(run())
