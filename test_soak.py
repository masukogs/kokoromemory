import asyncio,time,unittest
from aiohttp.test_utils import AioHTTPTestCase
from server import make_app,rooms
class Soak(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear();return make_app()
 async def test_repeated_rounds(self):
  async def call(action,session=None,**kw):
   r=await self.client.post('/api',json=dict(action=action,**(session or {}),**kw));self.assertEqual(r.status,200,await r.text());return await r.json()
  x=await call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);ps=[h]
  for i in range(7):
   x=await call('join',code=h['code'],name=str(i));ps.append(dict(code=h['code'],token=x['token']))
  start=time.monotonic()
  for n in range(100):
   await call('start',h,mode='traitor',category='全部',traitor_count=2)
   states=await asyncio.gather(*(call('clue',q,text='例') for q in ps));ids=[x['state']['me'] for x in states]
   await call('reveal',h,version=0)
   await asyncio.gather(*(call('vote',q,ids=[x for x in ids if x!=ids[i]][:2]) for i,q in enumerate(ps)))
   x=await call('state',h);self.assertEqual(x['state']['phase'],'result');self.assertEqual(x['state']['round'],n+1)
  print(f'100 rounds / 1900 requests: {time.monotonic()-start:.2f}s')
