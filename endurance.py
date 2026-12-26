"""Timed HTTP endurance test using an isolated, persistent SQLite database."""
import argparse, concurrent.futures, json, os, socket, subprocess, sys, tempfile, time, urllib.request, sqlite3
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=3600);p.add_argument('--interval',type=float,default=1.2);p.add_argument('--players',type=int,choices=range(2,9),default=8);p.add_argument('--mode',choices=['coop','traitor'],default='traitor');p.add_argument('--traitors',type=int,default=2);a=p.parse_args()
 if a.mode=='traitor' and not (a.players>=4 and 1<=a.traitors<=(a.players-1)//2):p.error('invalid traitor count')
 if a.seconds<=0 or a.interval<=0:p.error('positive durations required')
 with tempfile.TemporaryDirectory() as d:
  db=Path(d)/'rooms.db'
  with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  url=f'http://127.0.0.1:{port}'; env=dict(os.environ,PORT=str(port),KOKORO_DB=str(db));env.pop('KOKORO_PUBLIC_ORIGIN',None)
  proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name('server.py'))],env=env,stdout=subprocess.DEVNULL)
  def call(action,session=None,**kw):
   req=urllib.request.Request(url+'/api',data=json.dumps(dict(action=action,**(session or {}),**kw)).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
  try:
   for _ in range(100):
    try:
     with urllib.request.urlopen(url+'/health',timeout=1) as r:assert json.load(r)['status']=='ok'
     break
    except OSError:time.sleep(.1)
   else:raise RuntimeError('startup failed')
   x=call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);ps=[h]
   for i in range(a.players-1):
    x=call('join',code=h['code'],name=f'player{i}');ps.append(dict(code=h['code'],token=x['token']))
   start=time.monotonic();polls=rounds=0;max_latency=0
   with concurrent.futures.ThreadPoolExecutor(max_workers=a.players) as pool:
    while time.monotonic()-start<a.seconds:
     if polls%(10*a.players)==0:
      call('start',h,mode=a.mode,category='全部',traitor_count=a.traitors if a.mode=='traitor' else 0)
      states=list(pool.map(lambda q:call('state',q),ps));ids=[x['state']['me'] for x in states];st=states[0]['state']
      for i,k in enumerate(st['answer_order']):call('clue',ps[ids.index(k)],text='例',position=i,round=st['round'])
      call('reveal',h,version=0)
      if a.mode=='traitor':list(pool.map(lambda i:call('vote',ps[i],ids=[x for x in ids if x!=ids[i]][:a.traitors]),range(a.players)))
      rounds+=1
     t=time.monotonic();states=list(pool.map(lambda q:call('state',q),ps));max_latency=max(max_latency,time.monotonic()-t);polls+=a.players
     assert all(x['state']['phase']=='result' and x['state']['round']==rounds for x in states)
     with urllib.request.urlopen(url+'/health',timeout=5) as r:assert json.load(r)['status']=='ok'
     time.sleep(min(a.interval,max(0,a.seconds-(time.monotonic()-start))))
   elapsed=time.monotonic()-start
  finally:
   proc.terminate();proc.wait(timeout=15)
  with sqlite3.connect(db) as conn:
   assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
   snapshot=json.loads(conn.execute('SELECT data FROM snapshot WHERE id=1').fetchone()[0]);assert snapshot[h['code']]['round']==rounds
  print(json.dumps(dict(seconds=round(elapsed,2),players=a.players,mode=a.mode,rounds=rounds,polls=polls,max_poll_batch_seconds=round(max_latency,3),db_bytes=db.stat().st_size,sqlite_integrity='ok',result='PASS')))
if __name__=='__main__':main()
