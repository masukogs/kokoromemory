import os
os.environ.setdefault('KOKORO_DB', ':memory:')
from aiohttp.test_utils import AioHTTPTestCase
from server import make_app, rooms
class StrictJSON(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear(); return make_app()
 async def test_ambiguous_json(self):
  for raw in ('{"action":"create","action":"create","name":"A"}', '{"action":"create","name":"A","extra":{"x":1,"x":2}}', '{"action":"create","name":"A","extra":NaN}', '{"action":"create","name":"A","extra":Infinity}', '{"action":"create","name":"A","extra":-Infinity}'):
   async with self.client.post('/api',data=raw,headers={'Content-Type':'application/json'}) as r:
    self.assertEqual(r.status,400);self.assertEqual(r.headers['Cache-Control'],'no-store')
   self.assertFalse(rooms)
 async def test_valid_json(self):
  async with self.client.post('/api',json={'action':'create','name':'日本語','extra':{'x':1}}) as r:
   self.assertEqual(r.status,200);self.assertEqual(len(rooms),1)
 async def test_overflow_and_encoding(self):
  for raw,ctype in [(b'{"action":"create","name":"A","extra":1e999}','application/json'),(b'{"action":"create","name":"A","extra":-1e999}','application/json'),(b'{"action":"create","name":"A"}','application/json; charset=unknown-codec'),(b'\xff','application/json')]:
   async with self.client.post('/api',data=raw,headers={'Content-Type':ctype}) as r:
    self.assertEqual(r.status,400);self.assertEqual(r.headers['Cache-Control'],'no-store')
   self.assertFalse(rooms)
  async with self.client.post('/api',json={'action':'create','name':'正常','extra':1.25}) as r:
   self.assertEqual(r.status,200)
