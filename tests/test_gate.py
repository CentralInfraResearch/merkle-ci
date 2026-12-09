import json, shutil, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from validate import validate, review_digest
import hashlib
class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        origin=Path(__file__).resolve().parents[1]
        for d in ("claims","evidence","reviews","schemas","artifacts"):
            shutil.copytree(origin/d,self.root/d)
        shutil.copy(origin/"research.json",self.root)
        self.claim=next((self.root/"claims").glob("*.json"))
    def tearDown(self): self.tmp.cleanup()
    def mutate(self, **kw):
        c=json.loads(self.claim.read_text()); c.update(kw); self.claim.write_text(json.dumps(c))
    def test_baseline(self): validate(self.root)
    def test_missing_evidence(self):
        self.mutate(evidence_refs=[self.claim.stem.split("-C")[0]+"-E999"])
        with self.assertRaises(ValueError): validate(self.root)
    def test_unreviewed_support(self):
        self.mutate(status="supported")
        with self.assertRaises(ValueError): validate(self.root)
    def test_unknown_status(self):
        self.mutate(status="verified_by_ai")
        with self.assertRaises(ValueError): validate(self.root)
    def test_review_bound_to_evidence(self):
        tid=self.claim.stem.split("-C")[0]; eid=tid+"-E999"; rid=tid+"-R999"
        artifact=self.root/"artifacts"/"test.txt"; artifact.write_text("actual")
        ep=self.root/"evidence"/(eid+".json")
        e=dict(id=eid,description="fixture",path="artifacts/test.txt",sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),source_repository="example/repo",source_commit="0"*40,kind="test")
        ep.write_text(json.dumps(e))
        self.mutate(status="supported",evidence_refs=[eid],review_refs=[rid])
        c=json.loads(self.claim.read_text())
        (self.root/"reviews"/(rid+".json")).write_text(json.dumps(dict(id=rid,claim_id=c["id"],claim_sha256=review_digest(c,{eid:e}),reviewer="fixture human declaration",decision="supported",rationale="fixture only")))
        validate(self.root)
        artifact.write_text("changed"); e["sha256"]=hashlib.sha256(artifact.read_bytes()).hexdigest(); ep.write_text(json.dumps(e))
        with self.assertRaises(ValueError): validate(self.root)
    def test_bad_digest(self):
        tid=self.claim.stem.split("-C")[0]; eid=tid+"-E999"
        (self.root/"artifacts"/"test.txt").write_text("actual")
        (self.root/"evidence"/(eid+".json")).write_text(json.dumps(dict(id=eid,description="negative control",path="artifacts/test.txt",sha256="0"*64,source_repository="example/repo",source_commit="0"*40,kind="test")))
        with self.assertRaises(ValueError): validate(self.root)
