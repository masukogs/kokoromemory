import os,time
os.environ.setdefault('KOKORO_DB', ':memory:')
from aiohttp.test_utils import AioHTTPTestCase
from server import make_app,rooms,ROOM_TTL,db
import json
class Expiry(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear();return make_app()
 async def create(self):
  r=await self.client.post('/api',json={'action':'create','name':'host'});self.assertEqual(r.status,200);x=await r.json();return x['state']['code'],x['token']
 async def test_expired_join_and_resume(self):
  for action in ('join','state'):
   code,token=await self.create();rooms[code]['players'][token]['seen']=time.time()-ROOM_TTL-1
   r=await self.client.post('/api',json=dict(action=action,code=code,token=token,name='guest'));self.assertEqual(r.status,400);self.assertNotIn(code,rooms)
   self.assertNotIn(code,json.loads(db.execute('SELECT data FROM snapshot WHERE id=1').fetchone()[0]))
 async def test_active_room_retained(self):
  code,token=await self.create();r=await self.client.post('/api',json=dict(action='join',code=code,name='guest'));self.assertEqual(r.status,200)
  rooms[code]['players'][token]['seen']=time.time()-ROOM_TTL-1
  r=await self.client.post('/api',json=dict(action='state',code=code,token=token));self.assertEqual(r.status,200);self.assertIn(code,rooms)
