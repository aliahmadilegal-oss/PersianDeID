import unittest,os,io,tempfile,hashlib,install,worker
from unittest.mock import patch
from urllib.error import URLError
from pathlib import Path
DATA=b'hello1'*100000
SIZE=len(DATA)
HASH=hashlib.sha256(DATA).hexdigest()
class Reply(io.BytesIO):
 def __init__(self,start,data=None,status=206):
  super().__init__(DATA[start:] if data is None else data)
  self.status=status
  self.headers={'Content-Range':f'bytes {start}-{SIZE-1}/{SIZE}','Content-Length':str(SIZE-start)}
class Cases(unittest.TestCase):
 def setUp(self):
  d=tempfile.TemporaryDirectory()
  self.addCleanup(d.cleanup)
  self.dest=Path(d.name)/'target'
  os.environ['LOCALAPPDATA']=d.name
  self.f=install.cache('peyma')/'pytorch_model.bin.part'
  self.f.parent.mkdir(parents=True)
  for x in [patch.dict(install.spec['peyma']['sizes'],{'pytorch_model.bin':SIZE}),patch.object(install,'retry_pause'),patch.object(install,'event')]:
   x.start();self.addCleanup(x.stop)
 def get(self):
  install.get_file('peyma','pytorch_model.bin',HASH,self.dest,'test',0)
 def test_timeout(self):
  with patch.object(install,'urlopen',side_effect=[Reply(0,DATA[:1024],200),TimeoutError(),Reply(1024)]) as u:
   self.get()
   self.assertEqual([c.args[0].get_header('Range') for c in u.call_args_list],[None,'bytes=1024-','bytes=1024-'])
   self.assertEqual(self.dest.read_bytes(),DATA)
 def test_restart(self):
  self.f.write_bytes(DATA[:7777])
  with patch.object(install,'urlopen',side_effect=URLError('timeout')) as u:
   with self.assertRaises(URLError):self.get()
   self.assertEqual(u.call_count,5)
   self.assertEqual(self.f.read_bytes(),DATA[:7777])
  with patch.object(install,'urlopen',return_value=Reply(7777)):self.get()
  self.assertEqual(self.dest.read_bytes(),DATA)
 def test_bad_range(self):
  self.f.write_bytes(DATA[:1024])
  for status in (206,200):
   with patch.object(install,'urlopen',side_effect=lambda *a,**kw:Reply(0,status=status)):
    with self.assertRaises(URLError):self.get()
    self.assertEqual(self.f.read_bytes(),DATA[:1024])
    self.assertFalse(self.dest.exists())
 def test_corrupt(self):
  self.f.write_bytes(b'!'*SIZE)
  with self.assertRaises(ValueError):self.get()
  self.assertFalse(self.dest.exists())
  self.assertFalse(self.f.exists())
 def test_complete_cache(self):
  self.f.write_bytes(DATA)
  with patch.object(install,'urlopen',side_effect=AssertionError()):self.get()
  self.assertEqual(self.dest.read_bytes(),DATA)
 def test_cancel(self):
  self.f.write_bytes(DATA[:999])
  with patch.object(install,'active',side_effect=InterruptedError()):
   with self.assertRaises(InterruptedError):self.get()
  self.assertEqual(self.f.read_bytes(),DATA[:999])
if __name__=='__main__':unittest.main(verbosity=2)
