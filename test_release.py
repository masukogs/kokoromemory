import os,re,unittest
from pathlib import Path
os.environ.setdefault('KOKORO_DB', ':memory:')
from aiohttp.test_utils import AioHTTPTestCase
from server import make_app,rooms
class Release(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear();return make_app()
 async def test_cross_site(self):
  r=await self.client.post('/api',json={'action':'create','name':'A'},headers={'Sec-Fetch-Site':'cross-site'});self.assertEqual(r.status,403);self.assertFalse(rooms)
  r=await self.client.post('/api',json={'action':'create','name':'A'},headers={'Sec-Fetch-Site':'same-origin'});self.assertEqual(r.status,200)
 async def test_nested_json(self):
  r=await self.client.post('/api',data='['*2000+']'*2000,headers={'Content-Type':'application/json'});self.assertEqual(r.status,400)
class Packaging(unittest.TestCase):
 def test_copy_manifest(self):
  root=Path(__file__).parent
  allowed=set((root/'.dockerignore').read_text().splitlines())
  for line in (root/'Dockerfile').read_text().splitlines():
   if line.startswith('COPY '):
    for f in line.split()[1:-1]:
     self.assertTrue((root/f).is_file(),f);self.assertIn('!'+f,allowed)

class OriginAndText(AioHTTPTestCase):
 async def get_application(self):
  rooms.clear();return make_app()
 async def test_origin(self):
  payload={'action':'create','name':'A'}
  for origin in ('null','https://evil.example','http://['):
   r=await self.client.post('/api',json=payload,headers={'Origin':origin});self.assertEqual(r.status,403)
  self.assertFalse(rooms)
  r=await self.client.post('/api',json=payload,headers={'Origin':str(self.client.make_url('/')).rstrip('/')});self.assertEqual(r.status,200)
 async def test_text(self):
  async def call(action,status=200,**kw):
   r=await self.client.post('/api',json=dict(action=action,**kw));self.assertEqual(r.status,status,await r.text());return await r.json() if status==200 else None
  x=await call('create',name='A');h=dict(code=x['state']['code'],token=x['token'])
  g=await call('join',code=h['code'],name='B')
  await call('chat',400,**h,text='a\u202eb');await call('chat',**h,text='日本語')
  x=await call('start',**h,mode='coop',category='一般');h=dict(code=h['code'],token=x['token'] if x['state']['current_answerer']==x['state']['me'] else g['token'],position=0,round=x['state']['round'])
  await call('clue',400,**h,text='a\u202eb');await call('clue',**h,text='日本語')
