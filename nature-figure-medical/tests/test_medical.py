"""Synthetic fixtures only. No scientific claims or patient data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"medical.py"

class MedicalSmoke(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        for i in range(2):
            im=Image.new("RGB",(800,600),(230,220,220))
            ImageDraw.Draw(im).ellipse((60+i*70,70,600,500),fill=(160,70+i*40,90))
            im.save(self.root/f"im{i}.png")
        (self.root/"values.csv").write_text("group,value,sd\nControl,2,0.2\nTreatment,4,0.3\n")
        self.spec={"claim":"Synthetic smoke fixture","journal":"Test only","width_mm":183,
                   "height_mm":100,"rows":1,"cols":2,"dpi":600,"panels":[
           {"id":"a","type":"histology","role":"Image","row":0,"col":0,"image_cols":2,
            "images":[{"path":f"im{i}.png","label":name,"scale":{"um_per_px":0.5,"length_um":50}}
                      for i,name in enumerate(["Control","Treatment"])]},
           {"id":"b","type":"bar","role":"Summary","row":0,"col":1,
            "path":"values.csv","x":"group","y":"value","error":"sd","ylabel":"Value",
            "statistics":{"n":"3 synthetic","replicates":"Synthetic","center":"mean","spread":"SD",
                          "test":"none","correction":"none","comparison":"none"}}
        ]}
    def tearDown(self):
        self.temp.cleanup()
    def invoke(self,command):
        path=self.root/"spec.json"
        path.write_text(json.dumps(self.spec),encoding="utf-8")
        result=subprocess.run([sys.executable,str(SCRIPT),command,str(path),"--out",str(self.root/"out")],
                              capture_output=True,text=True,timeout=240)
        status=json.loads((self.root/"out"/"status.json").read_text())
        return result,status,Path(status["run"])
    def test_inventory_and_cache(self):
        result,status,run=self.invoke("inventory")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(status["state"],"INVENTORY_ONLY")
        self.assertEqual(len(json.loads((run/"inventory.json").read_text())["images"]),2)
        self.assertTrue((run/"contact-1.png").exists())
        first=list((self.root/"out"/".thumb-cache").glob("*.png"))
        self.invoke("inventory")
        self.assertEqual(len(first),len(list((self.root/"out"/".thumb-cache").glob("*.png"))))
    def test_missing_calibration_blocks(self):
        del self.spec["panels"][0]["images"][0]["scale"]
        result,status,run=self.invoke("render")
        self.assertEqual(result.returncode,1)
        self.assertEqual(status["state"],"BLOCKED")
        self.assertIn("scale",status["error"])
    def test_overlap_blocks(self):
        self.spec["panels"][1]["col"]=0
        result,status,run=self.invoke("render")
        self.assertEqual(result.returncode,1)
        self.assertIn("overlapping",status["error"])
    def test_render_and_audit(self):
        result,status,run=self.invoke("render")
        self.assertEqual(result.returncode,0,json.dumps(status)+" "+result.stderr)
        self.assertEqual(status["state"],"REVIEW_REQUIRED")
        self.assertTrue(status["human_review_required"])
        self.assertEqual({c["check"] for c in status["checks"]},{"source","alignment","font","collision"})
        for name in ("figure.pdf","figure.svg","figure.png","figure.tiff","preview.png",
                     "provenance.json","alignment.json","collision.json"):
            self.assertTrue((run/name).is_file(),name)
        with Image.open(run/"figure.png") as im:
            self.assertGreater(im.width,4000)
        self.assertTrue(Path(json.loads((run/"spec.json").read_text())["panels"][0]["images"][0]["path"]).is_file())

if __name__=="__main__":
    unittest.main()
