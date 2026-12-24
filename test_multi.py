import unittest, asyncio, time
from test_game import Game as Base
from server import rooms
class Multi(Base):
 async def test_multi_room(self):
  sessions=[]
  for i in range(10):
   x=await self.call('create',name='host');h=dict(code=x['state']['code'],token=x['token']);sessions.append(h)
   for j in range(7):
    x=await self.call('join',code=h['code'],name=str(j));sessions.append(dict(code=h['code'],token=x['token']))
  start=time.monotonic()
  for _ in range(10):
   results=await asyncio.gather(*(self.call('state',s) for s in sessions))
   self.assertTrue(all(x['state']['code']==s['code'] and len(x['state']['players'])==8 for x,s in zip(results,sessions)))
  print(f'10 rooms / 80 sessions / 800 polls: {time.monotonic()-start:.2f}s')
 async def test_room_limit(self):
  import server
  old=server.MAX_ROOMS;server.MAX_ROOMS=1
  try:
   x=await self.call('create',name='host');await self.call('create',name='other',status=400)
   for p in rooms[x['state']['code']]['players'].values():p['seen']=time.time()-86401
   y=await self.call('create',name='other');self.assertNotIn(x['state']['code'],rooms)
  finally:server.MAX_ROOMS=old
