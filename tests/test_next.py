import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from host.assist import Meter,vision_probe
from host.finalize import validate_sections,compose,word
from host.protocol import parse_file
from host.observation_extractor import extract
from labscribe.models import Timeline
from labscribe.report.scientific import select_scientific_frames


class NextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.t = Timeline.from_dict(json.loads(next(Path("deliverables").glob("*76帧/timeline.json")).read_bytes()))
        self.rows = [dict(id="E001",text="刻度为 2 cm",status="ok",time=2,note="",scores={"A":2},
                          evidence=["A:F001"],question=""),dict(id="E002",text="未确认内容",status="drop")]

    def test_keep_anchor(self):
        for n in (1,26,0):
            self.assertIn(82.5,[f.timestamp_s for f in select_scientific_frames(self.t,n)])

    def test_auto(self):
        self.assertEqual(len(select_scientific_frames(self.t,0)),76)

    def test_duplicate(self):
        refs = {f"F{i}":{"type":"image","start_s":i,"path":"img.jpg"} for i in range(1,5)}
        refs["U1"]={"type":"speech","start_s":1,"end_s":3,"text":"test"}
        (self.root/"img.jpg").write_bytes(b"img")
        class Provider:
            def complete(self,messages):
                return json.dumps({"observations":[dict(kind="operation",text="举起",
                    subject="杯子",value="举起",evidence=["U1","F3"],
                    frames={"F3":{"reason":"可见","support":"direct"}})]})
        self.assertEqual(len(extract(self.root,refs,Provider(),{},3)),1)

    def test_retries_and_cache(self):
        run = Mock(side_effect=[ValueError(),[1]])
        m = Meter(None,self.root,["test"])
        with patch("host.assist.time.sleep"):
            self.assertEqual(m.validated("abc",run),[1])
            self.assertEqual(m.validated("abc",run),[1])
        self.assertEqual(run.call_count,2)

    def test_numbers(self):
        for s in ["2 mm","12 cm","-2 cm"]:
            with self.assertRaises(ValueError):
                validate_sections({"摘要":{"text":s,"refs":["E001"]}},self.rows)

    def test_excluded(self):
        p = Mock()
        p.complete.return_value = '{"摘要":{"text":"错误","refs":["E002"]}}'
        with self.assertRaises(ValueError):
            compose(p,self.rows,{},"")
        self.assertNotIn("未确认内容",str(p.complete.call_args))

    def test_csv(self):
        d = parse_file("a.csv",b"time,length\n1,2\n2,4","instrument")
        self.assertEqual(d["values"],[[1,2],[2,4]])
        with self.assertRaises(ValueError):
            parse_file("a.csv",b"x,y\n1,nan","instrument")

    def test_excel(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("install openpyxl")
        book = openpyxl.Workbook()
        book.active.append(["x","y"])
        book.active.append([1,5])
        buf=io.BytesIO()
        book.save(buf)
        self.assertEqual(parse_file("a.xlsx",buf.getvalue(),"instrument")["values"],[[1,5]])

    def test_word(self):
        try:
            import docx
        except ImportError:
            self.skipTest("install python-docx")
        data = word({"title":"测试报告"}, self.rows,{})
        self.assertIn("2 cm",parse_file("a.docx",data,"template")["text"])

    def test_probe(self):
        p=Mock()
        p.complete.return_value="12345"
        with patch("host.assist.secrets.randbelow",return_value=2345):
            vision_probe(p)
            p.complete.return_value="no"
            with self.assertRaises(ValueError):
                vision_probe(p)

    def test_dual_pipeline_and_resume(self):
        import shutil
        from labscribe.pipeline import PipelineOptions,VideoPipeline
        opts = PipelineOptions(source="a.mp4",source_b="b.mp4",capture_mode="local",
            output_root=str(self.root),session_id="run",report_mode="atomic_review",
            provider="ollama",model="test",recheck_limit=0,max_images=1)
        job = VideoPipeline(opts)
        job.timeline=self.t
        src=next(Path("deliverables").glob("*76帧"))
        for d in (opts.session_dir,opts.session_dir/"camera_b"):
            d.mkdir(parents=True,exist_ok=True)
            shutil.copy(src/"timeline.json",d)
            shutil.copytree(src/"frames",d/"frames")
        claim={"kind":"operation","subject":"动作","value":"移动","text":"移动器材",
               "evidence":["F001"],"frames":{"F001":{"support":"partial","reason":"仅局部"}}}
        with patch("labscribe.report.providers.OpenAICompatibleProvider.complete",
                   side_effect=[json.dumps({"observations":[claim]}),
                                json.dumps({"observations":[claim]}),
                                '{"matches":[{"a":0,"b":0,"relation":"same"}]}']) as mocked:
            job._report()
            job._review()
            job._report()
            self.assertEqual(mocked.call_count,3)
        obj=json.loads((opts.session_dir/"lab_note.json").read_bytes())
        self.assertEqual(len(obj["events"]),1)
        self.assertEqual(set(obj["events"][0]["views"]),{"A","B"})

    def test_evaluation(self):
        from evaluation.evaluate_review import evaluate
        events=[dict(id="E001",kind="operation",start_s=1,review="?",relation="single")]
        truth=[dict(id="T1",kind="operation",start_s=0,end_s=2)]
        self.assertEqual(evaluate(events,truth,{"E001":"T1"})["recall"],1)
        self.assertEqual(evaluate(events,truth,{"E001":None})["precision"],0)
