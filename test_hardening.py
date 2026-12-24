import os,secrets,unittest
os.environ.setdefault('KOKORO_DB', ':memory:')
from aiohttp.test_utils import AioHTTPTestCase
from server import make_app,rooms,rng
class Hardening(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear();return make_app()
 async def test_reserved_name(self):
  for name in ('システム','ｼｽﾃﾑ',' システム '):
   r=await self.client.post('/api',json={'action':'create','name':name});self.assertEqual(r.status,400)
  self.assertFalse(rooms)
  r=await self.client.post('/api',json={'action':'create','name':'日本語'});self.assertEqual(r.status,200);code=(await r.json())['state']['code']
  for name in ('システム','ｼｽﾃﾑ'):
   r=await self.client.post('/api',json={'action':'join','code':code,'name':name});self.assertEqual(r.status,400)
  self.assertEqual(len(rooms[code]['players']),1)
 def test_rng(self):
  self.assertIsInstance(rng,secrets.SystemRandom)
