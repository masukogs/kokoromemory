import unittest,tempfile,subprocess,sys,os,json
class Restore(unittest.TestCase):
 def test_all_phases(self):
  with tempfile.TemporaryDirectory() as d:
   env=dict(os.environ,KOKORO_DB=d+'/test.sqlite3')
   for phase in ['lobby','clue','order','vote','result']:
    data={'code':{'phase':phase,'players':{'a':{'name':'A','number':12}},'votes':{'a':['b']},'order':['a'],'host':'a','locked':True}}
    if phase=='clue':data['code'].update(answer_order=['a'],order=[])
    subprocess.run([sys.executable,'-c','import server,json,sys;server.rooms.clear();server.rooms.update(json.loads(sys.argv[1]));server.save()',json.dumps(data)],env=env,check=True)
    out=subprocess.check_output([sys.executable,'-c','import server,json;print(json.dumps(server.rooms))'],env=env)
    self.assertEqual(json.loads(out),data)
