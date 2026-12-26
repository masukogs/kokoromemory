import unittest, tempfile, subprocess, sys, os, socket, time, json, urllib.request, concurrent.futures
class Live(unittest.TestCase):
 def test_restart_and_load(self):
  with tempfile.TemporaryDirectory() as d:
   with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
   env=dict(os.environ,KOKORO_DB=d+'/live.db',PORT=str(port));url=f'http://127.0.0.1:{port}'
   def start():
    p=subprocess.Popen([sys.executable,'server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(100):
     try: urllib.request.urlopen(url,timeout=1).close();return p
     except OSError:time.sleep(.05)
    p.kill();p.wait();raise RuntimeError('startup failed')
   def call(action,session=None,**kw):
    req=urllib.request.Request(url+'/api',data=json.dumps(dict(action=action,**(session or {}),**kw)).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
   p=start()
   try:
    x=call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);ps=[h]
    for i in range(7):
     x=call('join',code=h['code'],name=str(i));ps.append(dict(code=h['code'],token=x['token']))
    def restart(phase):
     nonlocal p
     before=[call('state',q)['state'] for q in ps];p.terminate();p.wait();p=start()
     after=[call('state',q)['state'] for q in ps];self.assertEqual(before,after);self.assertEqual(after[0]['phase'],phase);return after
    restart('lobby');call('start',h,mode='traitor',category='全部',traitor_count=2);restart('clue')
    lookup={call('state',q)['state']['me']:q for q in ps};st=call('state',h)['state']
    for i,k in enumerate(st['answer_order']):
     call('clue',lookup[k],text='例',position=i,round=st['round'])
     if i==0:restart('clue')
    states=restart('order');call('reveal',h,version=0);restart('vote')
    ids=[x['me'] for x in states]
    for i,q in enumerate(ps):call('vote',q,ids=[x for x in ids if x!=ids[i]][:2])
    restart('result')
    t=time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
     results=list(pool.map(lambda i:call('state',ps[i%8]),range(800)))
    self.assertEqual(len(results),800);self.assertTrue(all(x['state']['phase']=='result' for x in results));print(f'800 HTTP polls: {time.monotonic()-t:.2f}s')
   finally:p.terminate();p.wait()
