import os,time,asyncio,json,unittest
from unittest.mock import patch
os.environ.setdefault('KOKORO_DB', ':memory:')
import server
from aiohttp.test_utils import TestClient,TestServer
class Periodic(unittest.IsolatedAsyncioTestCase):
 async def test_startup_and_periodic_expiry(self):
  server.rooms.clear()
  server.rooms['OLD']={'players':{'x':{'seen':time.time()-server.ROOM_TTL-1}}}
  server.save()
  with patch.object(server,'PRUNE_INTERVAL',0.01):
   async with TestClient(TestServer(server.make_app())) as client:
    self.assertNotIn('OLD',server.rooms)
    for name in ('expired','active'):
     response=await client.post('/api',json={'action':'create','name':name})
     self.assertEqual(response.status,200)
     data=await response.json()
     if name=='expired':
      expired=data['state']['code'];server.rooms[expired]['players'][data['token']]['seen']=time.time()-server.ROOM_TTL-1
     else: active=data['state']['code']
    for _ in range(100):
     if expired not in server.rooms:break
     await asyncio.sleep(.01)
    self.assertNotIn(expired,server.rooms)
    self.assertIn(active,server.rooms)
    snapshot=json.loads(server.db.execute('SELECT data FROM snapshot WHERE id=1').fetchone()[0])
    self.assertNotIn(expired,snapshot);self.assertIn(active,snapshot)
