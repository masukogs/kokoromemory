import os
os.environ.setdefault('KOKORO_DB', ':memory:')
from aiohttp.test_utils import AioHTTPTestCase
from server import make_app, rooms
class Security(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear(); return make_app()
 async def test_headers_and_health(self):
  for path,status in [('/health',200),('/',200),('/missing',404)]:
   r=await self.client.get(path); self.assertEqual(r.status,status)
   self.assertEqual(r.headers['Cache-Control'],'no-store'); self.assertEqual(r.headers['X-Frame-Options'],'DENY')
   if path=='/health': self.assertEqual(await r.json(),{'status':'ok'})
 async def test_invalid(self):
  for payload in [[], {'action':'state','code':[]}, {'action':'state','code':'ABCDEF','token':'x'*1000}, {'action':'state','code':'ABCDEF','token':[]}, {'action':[]}]:
   r=await self.client.post('/api',json=payload); self.assertEqual(r.status,400); self.assertEqual(r.headers['Cache-Control'],'no-store')
  r=await self.client.post('/api',data='x'*17000); self.assertEqual(r.status,413); self.assertEqual(r.headers['Cache-Control'],'no-store')
 async def test_external_assets(self):
  r=await self.client.get('/'); h=await r.text(); self.assertNotIn('unsafe-inline',r.headers['Content-Security-Policy']); self.assertNotIn('onclick=',h); self.assertNotIn('onsubmit=',h); self.assertIn('src="/game.js"',h)
  for path in ['/game.js','/style.css']:
   r=await self.client.get(path); self.assertEqual(r.status,200); self.assertTrue(await r.read())
  r=await self.client.get('/server.py'); self.assertEqual(r.status,404)
 async def test_unicode_and_content_type(self):
  for name in ['bad\u0000name','bad\u202ename','\ud800']:
   r=await self.client.post('/api',json={'action':'create','name':name}); self.assertEqual(r.status,400)
  r=await self.client.post('/api',data='{"action":"create","name":"test"}'); self.assertEqual(r.status,400)
  r=await self.client.post('/api',json={'action':'create','name':'汝'}); self.assertEqual(r.status,200)
 async def test_ambiguous_origin_headers(self):
  origin=str(self.client.make_url('/')).rstrip('/')
  for headers in [[('Origin',origin),('Origin','https://example.invalid')],[('Origin','')],[('Sec-Fetch-Site','same-origin'),('Sec-Fetch-Site','cross-site')]]:
   r=await self.client.post('/api',json={'action':'create','name':'A'},headers=headers)
   self.assertEqual(r.status,403);self.assertFalse(rooms)
  r=await self.client.post('/api',json={'action':'create','name':'A'},headers={'Origin':origin,'Sec-Fetch-Site':'same-origin'})
  self.assertEqual(r.status,200)
