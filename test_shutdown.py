import os,json,unittest
os.environ.setdefault('KOKORO_DB', ':memory:')
from server import make_app,rooms,db
from aiohttp.test_utils import TestServer,TestClient
class Shutdown(unittest.IsolatedAsyncioTestCase):
 async def test_final_checkpoint(self):
  rooms.clear()
  async with TestClient(TestServer(make_app())) as client:
   response=await client.post('/api',json={'action':'create','name':'host'})
   self.assertEqual(response.status,200)
   data=await response.json();code=data['state']['code'];token=data['token']
   room=rooms[code];room['players'][token]['seen']-=2
   response=await client.post('/api',json={'action':'state','code':code,'token':token})
   self.assertEqual(response.status,200)
   before=json.loads(db.execute('SELECT data FROM snapshot WHERE id=1').fetchone()[0])
   self.assertNotEqual(before[code]['players'][token]['seen'],room['players'][token]['seen'])
  after=json.loads(db.execute('SELECT data FROM snapshot WHERE id=1').fetchone()[0])
  self.assertEqual(after,rooms)
