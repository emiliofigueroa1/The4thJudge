"""Local regression tests. No AWS account, network or scraped archive required."""
import gzip
import io
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import collector as c
import ingestion as i


class IngestionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.history = self.root / 'all.sqlite'
        self.decisions = self.root / 'dec.sqlite'
        self.local = i.Local(self.root/'export')
        with closing(c.connect(self.history)) as db, db:
            c.schema(db, decisions_only=False)
            for k, method in [('1',c.DECISIONS[0]),('2','KO/TKO')]:
                db.execute('INSERT INTO events(event_id,name) VALUES (?,?)',(k,k))
                db.execute('INSERT INTO fights(fight_id,event_id,method) VALUES (?,?,?)',(k,k,method))
                for side in (1,2):
                    fid = k + str(side)
                    db.execute('INSERT INTO profiles(fighter_id,name) VALUES (?,?)',(fid,fid))
                    db.execute('INSERT INTO participants VALUES (?,?,?,?,?)',(k,side,fid,'W' if side==1 else 'L',fid))
                    db.execute('INSERT INTO rounds(fight_id,side,round_no,control_seconds) VALUES (?,?,1,5)',(k,side))
        with closing(c.connect(self.decisions)) as db:
            c.schema(db)
            c.project_decisions(db,self.history)

    def snapshot(self):
        return i.snapshot(self.history,self.decisions)

    def test_scoped_snapshots_and_retries(self):
        files, manifest = self.snapshot()
        self.assertEqual(i.publish(self.local,files,manifest),14)
        self.assertEqual(i.publish(self.local,*self.snapshot()),0)
        tables = json.loads(self.local.latest())['datasets']
        for dataset,n in [(i.FULL,2),(i.DEC,1)]:
            for name,multiple in [('events',1),('profiles',2),('participants',2),('rounds',2),('fights',1)]:
                entry = tables[dataset][name]
                payload = files[dataset,entry['key']]
                self.assertEqual(entry['sha256'],i.digest(payload))
                self.assertEqual(len(gzip.decompress(payload).splitlines()),multiple*n)
        with closing(c.connect(self.decisions)) as db, db:
            db.execute('UPDATE rounds SET control_seconds=6 WHERE side=1')
        updated, version = self.snapshot()
        self.assertEqual(len(set(updated)-set(files)),1)
        with patch.object(self.local,'put',side_effect=OSError('disk full')), self.assertRaises(OSError):
            i.publish(self.local,updated,version)
        self.assertEqual(self.local.latest(), manifest)
        self.assertEqual(i.publish(self.local,updated,version),3)
        self.assertEqual(self.local.latest(), version)
        self.assertTrue((self.local.root/i.FULL/'v1/releases'/(i.digest(manifest)+'.json')).exists())

    def test_incomplete_pair(self):
        with closing(c.connect(self.history)) as db, db:
            db.execute("DELETE FROM rounds WHERE fight_id='2' AND side=2")
            db.execute("DELETE FROM participants WHERE fight_id='2' AND side=2")
        with self.assertRaisesRegex(ValueError,'Incomplete fighter pair'):
            self.snapshot()

    def test_collector_hook_and_new_decision(self):
        with closing(c.connect(self.history)) as db, db:
            db.execute("UPDATE fights SET method=? WHERE fight_id='2'",(c.DECISIONS[1],))
        with self.assertRaisesRegex(ValueError,'does not match'):
            self.snapshot()
        with patch.multiple(c,DB=self.decisions,ALL_DB=self.history,archive=lambda db:0,direct=lambda db:0), \
             patch.multiple(i,DB=self.decisions,ALL_DB=self.history,OUT=self.local.root), \
             patch.dict('os.environ',JUDGE_S3_ENABLED='0'):
            c.sync()
        self.assertEqual(json.loads(self.local.latest())['datasets'][i.DEC]['fights']['rows'],2)

    def test_s3_requests(self):
        try:
            import boto3
            from botocore.stub import Stubber
        except ImportError:
            self.skipTest('Install requirements-aws.txt to test S3')
        client = boto3.client('s3',region_name='us-east-1',aws_access_key_id='testing',aws_secret_access_key='testing')
        store = i.S3(client,'example-full','example-dec')
        files, manifest = self.snapshot()
        read = dict(Bucket='example-full',Key=i.LATEST)
        with Stubber(client) as stub:
            stub.add_client_error('get_object','NoSuchKey',http_status_code=404,expected_params=read)
            for (dataset,key),body in files.items():
                stub.add_response('put_object',{},dict(Bucket=store.names[dataset],Key=key,Body=body,
                                                       IfNoneMatch='*',ContentType='application/gzip'))
            release = dict(Bucket='example-full', Key='v1/releases/'+i.digest(manifest)+'.json',
                           IfNoneMatch='*',Body=manifest,ContentType='application/json')
            stub.add_response('put_object',{},release)
            stub.add_response('put_object',{},dict(release,Key=i.LATEST))
            self.assertEqual(i.publish(store,files,manifest),14)
            stub.add_response('get_object',dict(Body=io.BytesIO(manifest),ETag='"a"'),read)
            self.assertEqual(i.publish(store,files,manifest),0)
            stub.add_client_error('put_object','PreconditionFailed',http_status_code=412,
                                  expected_params=release)
            self.assertEqual(store.put(i.FULL,release['Key'],manifest),0)
            stub.add_client_error('put_object','PreconditionFailed',http_status_code=412,
                                  expected_params=dict(read,Body=manifest,ContentType='application/json',IfMatch='"a"'))
            with self.assertRaises(client.exceptions.ClientError):
                store.put(i.FULL,i.LATEST,manifest,pointer=True)
            stub.assert_no_pending_responses()
