import os,unittest
os.environ['KOKORO_DB']=':memory:'
from server import app,rooms,TOPICS
from aiohttp.test_utils import AioHTTPTestCase
class Game(AioHTTPTestCase):
 async def get_application(self):
  from aiohttp import web
  from server import api,index
  rooms.clear(); a=web.Application();a.router.add_get("/",index);a.router.add_post("/api",api);return a
 async def call(self,a,session=None,status=200,**kw):
  r=await self.client.post('/api',json=dict(action=a,**(session or {}),**kw));self.assertEqual(r.status,status,await r.text());return await r.json() if status==200 else None
 async def answer_all(self,h):
  r=rooms[h['code']]
  for t in r['answer_order']:
   x=await self.call('clue',dict(code=h['code'],token=t),text='例',position=len(r['order']),round=r['round'])
  return x
 async def test_sequential(self):
  x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token'])
  for i in range(3):await self.call('join',code=h['code'],name=str(i))
  await self.call('start',h,mode='coop',category='全部');r=rooms[h['code']];a,b,c,d=r['answer_order'];rnd=r['round']
  def session(t):return dict(code=h['code'],token=t)
  await self.call('clue',session(b),text='例',position=0,round=rnd,status=400)
  for pos in (-1,1,True,None):await self.call('clue',session(a),text='例',position=pos,round=rnd,status=400)
  await self.call('clue',session(a),text='例',position=0,round=rnd-1,status=400)
  for t,pos in [(a,0),(b,0),(c,1),(d,3)]:
   x=await self.call('clue',session(t),text='例',position=pos,round=rnd)
   await self.call('clue',session(t),text='例',position=0,round=rnd,status=400)
  self.assertEqual(r['order'],[b,c,a,d]);self.assertEqual(x['state']['phase'],'order')
  self.assertIsNone(x['state']['current_answerer']);self.assertTrue(x['state']['can_reorder'])
 async def test_flow(self):
  x=await self.call('create',name='A');h=dict(code=x['state']['code'],token=x['token']);code=h['code'];ps=[h]
  await self.call('join',code=code,name='A',status=400)
  for i in range(7):
   x=await self.call('join',code=code,name=str(i));ps.append(dict(code=code,token=x['token']))
  await self.call('join',code=code,name='extra',status=400)
  await self.call('start',h,mode='traitor',category='全部')
  states=[(await self.call('state',p))['state'] for p in ps];self.assertEqual(len(set(s['number'] for s in states)),8);self.assertEqual(sum(s['traitor'] for s in states),1);self.assertTrue(all(v['number'] is None for s in states for v in s['players']))
  await self.answer_all(h)
  await self.call('reveal',ps[1],version=0,status=400)
  await self.call('lock',ps[1],locked=True,status=400)
  await self.call('lock',h,locked=True)
  await self.call('move',ps[1],id=states[0]['me'],delta=1,version=0,status=400)
  await self.call('lock',h,locked=False)
  x=await self.call('reveal',h,version=0);self.assertEqual(x['state']['phase'],'vote')
  await self.call('vote',h,ids=[states[0]['me']],status=400)
  for i,p in enumerate(ps):x=await self.call('vote',p,ids=[states[1 if i==0 else 0]['me']])
  self.assertEqual(x['state']['phase'],'result')
  await self.call('start',h,mode='coop',category='一般');await self.call('leave',h);x=await self.call('state',ps[1]);self.assertTrue(x['state']['host']);self.assertEqual(x['state']['phase'],'lobby');self.assertIsNone(x['state']['number'])
  for p in ps[1:]:await self.call('leave',p)
  self.assertNotIn(code,rooms);self.assertEqual(sum(map(len,TOPICS.values())),200)
 async def test_counts_and_disconnect(self):
  import time
  x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);ps=[h]
  for i in range(5):
   x=await self.call('join',code=h['code'],name=str(i));ps.append(dict(code=h['code'],token=x['token']))
  await self.call('start',h,mode='traitor',category='全部',traitor_count=3,status=400)
  await self.call('start',h,mode='traitor',category='全部',traitor_count=2)
  states=[(await self.call('state',p))['state'] for p in ps];self.assertEqual(sum(s['traitor'] for s in states),2)
  r=rooms[h['code']];r['players'][ps[-1]['token']]['seen']=time.time()-61
  await self.call('disconnect_decision',h,decision='wait');self.assertEqual(len(r['players']),6)
  await self.call('state',ps[-1]);self.assertEqual(len((await self.call('state',h))['state']['offline']),0)
  r['players'][ps[-1]['token']]['seen']=time.time()-61
  await self.call('disconnect_decision',h,decision='abort');self.assertEqual(len(r['players']),5);self.assertEqual(r['phase'],'lobby')
 async def test_privacy_transfer_and_win(self):
  import time
  from server import finish,view
  for n in range(2,9):
   x=await self.call('create',name='host',vote_visibility='counts');h=dict(code=x['state']['code'],token=x['token']);ps=[h]
   for i in range(n-1):
    x=await self.call('join',code=h['code'],name=str(i));ps.append(dict(code=h['code'],token=x['token']))
   for mode in (['coop','traitor'] if n>=4 else ['coop']):
    for count in (range(1,(n-1)//2+1) if mode=='traitor' else [0]):
     await self.call('start',h,mode=mode,category='全部',traitor_count=count)
     r=rooms[h['code']];ts=r['traitors'];ks=list(r['players'])
     for k in ks:self.assertEqual(len(view(r,k)['allies']),count-1 if k in ts else 0)
     r['order']=sorted(ks,key=lambda k:r['players'][k]['number'],reverse=False)
     if ts:
      r['votes']={k:ts[:] for k in ks if k not in ts}
      finish(r);self.assertTrue(r['identified']);self.assertTrue(r['success']);self.assertFalse(view(r,ks[0])['votes'])
     r['votes']={};finish(r);self.assertFalse(r['success'])
     r['order'].reverse();finish(r);self.assertTrue(r['success']);self.assertTrue(r['order_success'])
   r['players'][h['token']]['seen']=time.time()-61
   x=await self.call('state',ps[1]);self.assertTrue(x['state']['host'])
   x=await self.call('state',h);self.assertFalse(x['state']['host'])
 async def test_multiple_votes(self):
  for count in (1,2,3):
   x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);ps=[h]
   for i in range(7):
    x=await self.call('join',code=h['code'],name=str(i));ps.append(dict(code=h['code'],token=x['token']))
   await self.call('start',h,mode='traitor',category='全部',traitor_count=count)
   ids=[(await self.call('state',p))['state']['me'] for p in ps]
   await self.answer_all(h)
   await self.call('reveal',h,version=0)
   await self.call('vote',h,ids=ids[1:count],status=400)
   await self.call('vote',h,ids=ids[1:count+2],status=400)
   await self.call('vote',h,ids=ids[:count],status=400)
   if count>1:await self.call('vote',h,ids=[ids[1]]*count,status=400)
   for i,p in enumerate(ps):
    choices=[v for v in ids if v!=ids[i]][:count]
    x=await self.call('vote',p,ids=choices)
    self.assertEqual(x['state']['phase'],'result' if i==7 else 'vote')
    if i==0:await self.call('vote',p,ids=choices,status=400)
   self.assertEqual(sum(x['state']['tallies'].values()),8*count)
   self.assertTrue(all(len(v)==count for v in x['state']['votes'].values()))
 async def test_concurrent_moves(self):
  import asyncio
  x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token'])
  x=await self.call('join',code=h['code'],name='guest');g=dict(code=h['code'],token=x['token'])
  await self.call('start',h,mode='coop',category='全部')
  x=await self.answer_all(h)
  id=x['state']['order'][0]
  async def move(p):
   r=await self.client.post('/api',json=dict(action='move',**p,id=id,delta=1,version=0));return r.status
  self.assertEqual(sorted(await asyncio.gather(move(h),move(g))),[200,400])
  await self.call('reveal',h,version=0,status=400)
  await self.call('reveal',h,version=1)
  await self.call('chat',h,text='hello');await self.call('chat',h,text='again',status=400)
 async def test_reorder(self):
  x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token'])
  x=await self.call('join',code=h['code'],name='guest');g=dict(code=h['code'],token=x['token'])
  await self.call('start',h,mode='coop',category='全部')
  x=await self.answer_all(h)
  ids=x['state']['order'][::-1]
  await self.call('reorder',g,ids=[ids[0]]*2,version=0,status=400)
  await self.call('lock',h,locked=True)
  await self.call('reorder',g,ids=ids,version=0,status=400)
  await self.call('lock',h,locked=False)
  x=await self.call('reorder',g,ids=ids,version=0)
  self.assertEqual(x['state']['order'],ids)
  await self.call('reorder',h,ids=ids[::-1],version=0,status=400)
  await self.call('reveal',h,version=1)
 async def test_invalid_types(self):
  await self.call('create',name=None,status=400)
  x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token'])
  await self.call('join',code=h['code'],name='guest')
  await self.call('start',h,mode='coop',category='全部')
  await self.call('clue',h,text=None,status=400)
  await self.call('clue',h,text={'x':'y'},status=400)

 async def test_individual_lock(self):
  x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);hid=x['state']['me']
  x=await self.call('join',code=h['code'],name='guest');g=dict(code=h['code'],token=x['token']);gid=x['state']['me']
  await self.call('start',h,mode='coop',category='全部')
  x=await self.answer_all(h);ids=x['state']['order']
  await self.call('lock',g,id=hid,locked=True,status=400)
  await self.call('lock',h,id='missing',locked=True,status=400)
  await self.call('lock',h,id=gid,locked=True)
  self.assertFalse((await self.call('state',g))['state']['can_reorder'])
  await self.call('move',g,id=ids[0],delta=1,version=0,status=400)
  await self.call('reorder',g,ids=ids[::-1],version=0,status=400)
  await self.call('reorder',h,ids=ids[::-1],version=0)
  await self.call('lock',h,locked=True)
  await self.call('lock',h,id=gid,locked=False)
  self.assertFalse((await self.call('state',h))['state']['can_reorder'])
  await self.call('reorder',g,ids=ids,version=1)
  await self.call('reveal',h,version=2)
  await self.call('start',h,mode='coop',category='全部')
  self.assertEqual((await self.call('state',g))['state']['locked_players'],[])

 async def test_custom_topics(self):
  for enabled in (False,True):
   x=await self.call('create',name='host',custom_topics=enabled);h=dict(code=x['state']['code'],token=x['token'])
   x=await self.call('join',code=h['code'],name='guest');g=dict(code=h['code'],token=x['token']);self.assertEqual(x['state']['custom_topics'],enabled)
   args=dict(mode='coop',category='全部',topic_source='manual',custom_topic='動物の強さ',topic_low='弱い',topic_high='強い')
   await self.call('start',g,status=400,**args)
   await self.call('start',h,status=400,**dict(args,topic_low=''))
   if enabled:
    x=await self.call('start',h,**args);self.assertEqual(x['state']['topic'],'動物の強さ');self.assertEqual((x['state']['topic_low'],x['state']['topic_high']),('弱い','強い'))
    self.assertEqual((await self.call('state',g))['state']['topic'],'動物の強さ')
    rooms[h['code']]['phase']='result'
   else:await self.call('start',h,status=400,**args)
   x=await self.call('start',h,mode='coop',category='全部');self.assertIn(x['state']['topic'],sum(TOPICS.values(),[]));self.assertIsNone(x['state']['topic_low']);self.assertIsNone(x['state']['topic_high'])
  await self.call('create',name='host',custom_topics='true',status=400)
 async def test_stamps(self):
  x=await self.call('create',name='A');h=dict(code=x['state']['code'],token=x['token'])
  x=await self.call('join',code=h['code'],name='B');b=dict(code=h['code'],token=x['token'])
  await self.call('chat',h,stamp='invalid',status=400)
  await self.call('chat',h,stamp='😇');await self.call('chat',h,stamp='🔥',status=400)
  await self.call('start',h,mode='coop',category='全部')
  await self.call('clue',h,text='例',stamp='🐱',status=400)
  await self.call('reaction',h,stamp='invalid',status=400)
  await self.call('reaction',h,stamp='👏');await self.call('reaction',h,stamp='🔥',status=400)
  x=await self.call('state',b);self.assertEqual(x['state']['reactions'][0]['stamp'],'👏');self.assertEqual(x['state']['reactions'][0]['name'],'A')
  await self.call('reaction',b,stamp='🐱');x=await self.call('state',h);self.assertEqual(x['state']['reaction_seq'],2)
  await self.answer_all(h);await self.call('reveal',h,version=0)
  x=await self.call('start',h,mode='coop',category='全部');self.assertTrue(all('stamp' not in p for p in x['state']['players']));self.assertEqual(x['state']['chat'][-1]['stamp'],'😇')
if __name__=='__main__':unittest.main()
