import json, os, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock
import cairo
import render_workbench as rows
import workbench_progress_history as history

CLI=Path(__file__).resolve().parent.parent/"chop-workbench-progress"
def msg(phase="running",ident="two-workers",a=25,b=100):
    return {"id":ident,"title":"DEMO FILE","phase":phase,
            "workers":[{"label":"VIDEO","percent":a},{"label":"AUDIO","percent":b}]}
class Progress(unittest.TestCase):
    def setUp(self):
        ram=tempfile.TemporaryDirectory(dir="/dev/shm")
        self.addCleanup(ram.cleanup)
        self.root=Path(ram.name)
        for patch in (mock.patch.dict(os.environ,{"CHOP_WORKBENCH_DIR":str(self.root)}),
                      mock.patch.object(rows,"STATUS",self.root/"render-live.json"),
                      mock.patch.object(history,"RUNTIME",self.root)):
            patch.start()
            self.addCleanup(patch.stop)
    def send(self,data,valid=True):
        p=subprocess.run([CLI],input=json.dumps(data),text=True,capture_output=True)
        self.assertEqual(p.returncode==0,valid,p.stderr)
        if valid: self.assertIn("WORKBENCH_PROGRESS_OK",p.stdout)
    def test_ordered_completion(self):
        log=self.root/"status.log"
        log.write_text("first note\n")
        self.send(msg())
        self.assertEqual(rows.read_jobs(4)[0][2],(("VIDEO",25),("AUDIO",100)))
        self.send(msg("done",a=100))
        self.send(msg("done",a=100))
        self.send(msg(),valid=False)
        self.assertEqual(rows.read_jobs(4),())
        with log.open("a") as f: f.write("next note\n")
        data=log.read_text().splitlines()
        self.assertEqual(len(data),3)
        self.assertEqual((data[0],data[-1]),("first note","next note"))
        self.assertEqual(history.from_line(data[1]).job[2],(("VIDEO",100),("AUDIO",100)))
    def test_validation_and_stale(self):
        self.send(msg(ident="../escape"),valid=False)
        self.send(msg(a=101),valid=False)
        self.send(msg("done",a=99),valid=False)
        self.send(msg(a=None))
        file=self.root/"progress-two-workers.json"
        ob=json.loads(file.read_text()); ob["expires"]=0
        file.write_text(json.dumps(ob))
        self.assertEqual(rows.read_jobs(4),())
    def test_fixed_fill_and_bounds(self):
        surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,800,48)
        cr=cairo.Context(surf)
        for index,n in enumerate((25,75)):
            rows.paint_job(cr,97,index+1,8,16,rows.validate_job(msg(a=n)))
        surf.flush()
        pixels=bytes(surf.get_data())
        at=lambda x,y:pixels[y*3200+x*4:y*3200+x*4+4]
        self.assertEqual(at(245,18),at(245,34))
        self.assertNotEqual(at(340,18),at(340,34))
        self.assertFalse(any(pixels[:16*3200]))
        self.assertTrue(all(not any(pixels[y*3200+776*4:(y+1)*3200]) for y in range(48)))
if __name__=="__main__":
    unittest.main()
