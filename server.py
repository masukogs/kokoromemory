from aiohttp import web
import secrets,time,json,os,sqlite3,re,unicodedata,asyncio,math
from contextlib import suppress
from urllib.parse import urlsplit
from topics import EXTRA
from pathlib import Path
rooms={}
rng=secrets.SystemRandom()
MAX_ROOMS=int(os.environ.get("KOKORO_MAX_ROOMS","100"))
ROOM_TTL=86400
PRUNE_INTERVAL=60
TOPICS={'一般':['無人島に持っていきたいもの','休日にしたいこと','もらって嬉しい贈り物','住みたい場所','朝食に食べたいもの','便利な発明','旅行先の魅力','動物のかわいさ'],'ネタ':['魔王の弱そうな必殺技から強そうな必殺技','遅刻の言い訳の説得力','変な部活動の入りたさ','宇宙人へのお土産の喜ばれそう度','絶対に売れなさそうな商品から売れそうな商品','猫が社長になった会社の福利厚生の魅力'],'ブラックユーモア':['地獄の職場の待遇の良さ','世界滅亡直前の過ごし方の満足度','悪役の退職理由の納得感','幽霊に遭遇した時の反応の冷静さ','魔王の謝罪会見の誠実さ','墓石に刻む冗談の面白さ']}
for category, entries in EXTRA.items(): TOPICS[category].extend(entries)
db=sqlite3.connect(os.environ.get('KOKORO_DB',str(Path(__file__).with_name('rooms.sqlite3'))))
db.execute('CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY, data TEXT)')
row=db.execute('SELECT data FROM snapshot WHERE id=1').fetchone()
if row: rooms.update(json.loads(row[0]))
# Migrate unfinished legacy rounds, retaining submitted clues in their existing order.
for r in rooms.values():
 if r['phase']=='clue' and 'answer_order' not in r:
  r['order']=[k for k in r['order'] if r['players'][k].get('clue')]
  r['answer_order']=r['order']+[k for k in r['players'] if k not in r['order']]
def save():
 db.execute('INSERT OR REPLACE INTO snapshot VALUES (1,?)',(json.dumps(rooms,ensure_ascii=False),));db.commit()
def err(s): raise web.HTTPBadRequest(text=s)
def traitors(r):
 return r.get('traitors',[]) or ([r['traitor']] if r.get('traitor') else [])
def prune_expired():
 now=time.time()
 expired=[k for k,v in rooms.items() if all(now-p.get("seen",0)>ROOM_TTL for p in v["players"].values())]
 for k in expired:del rooms[k]
 if expired:save()

def offline(r):
 return [k for k,v in r['players'].items() if time.time()-v.get('seen',0)>60]
def transfer(r):
 if r['host'] in offline(r):
  active=[k for k in r['players'] if k not in offline(r)]
  if active:r['host']=active[0]
def reset(r):
 r.update(phase='lobby',order=[],answer_order=[],traitor=None,traitors=[],topic=None,topic_low=None,topic_high=None,success=None,locked=False,locked_players=[],votes={},identified=False,order_success=None)
 for v in r['players'].values():v.pop('number',None);v.pop('clue',None);v.pop('stamp',None)
def finish(r):
 nums=[r['players'][k]['number'] for k in r['order']]
 counts={k:0 for k in r['players']}
 for vs in r.get('votes',{}).values():
  for k in vs:counts[k]+=1
 ts=traitors(r); others=[k for k in counts if k not in ts]
 identified=bool(ts) and min(counts[k] for k in ts)>max(counts[k] for k in others)
 r.update(phase='result',order_success=nums==sorted(nums,reverse=True),identified=identified,success=nums==sorted(nums,reverse=True) or identified)
def view(r,t):
 p=r['players'][t]; counts={v['id']:sum(k in vs for vs in r.get('votes',{}).values()) for k,v in r['players'].items()}; end=r['phase']=='result'; return dict(answer_order=[r['players'][k]['id'] for k in r.get('answer_order',[]) if k in r['players']],current_answerer=(r['players'][r['answer_order'][len(r['order'])]]['id'] if r['phase']=='clue' and r.get('answer_order') and len(r['order'])<len(r['answer_order']) else None),order_version=r.get('order_version',0),order_success=r.get('order_success') if end else None,identified=r.get('identified') if end else None,vote_visibility=r.get('vote_visibility','full'),tallies=counts if end else {},allies=[r['players'][k]['id'] for k in traitors(r) if k!=t] if t in traitors(r) else [],code=r['code'],host=r['host']==t,me=p['id'],phase=r['phase'],mode=r['mode'],category=r['category'],topic=r.get('topic'),custom_topics=r.get('custom_topics',False),topic_low=r.get('topic_low'),topic_high=r.get('topic_high'),number=p.get('number'),traitor=t in traitors(r),players=[dict(id=v['id'],name=v['name'],clue=v.get('clue',''),number=v.get('number') if end else None,traitor=end and k in traitors(r)) for k,v in r['players'].items()],order=[r['players'][k]['id'] for k in r.get('order',[])],chat=r['chat'][-100:],reactions=[e for e in r.get('reactions',[]) if time.time()-e['at']<5],reaction_seq=r.get('reaction_seq',0),success=r.get('success'),round=r['round'],locked=r.get('locked',False),locked_players=[v['id'] for k,v in r['players'].items() if r.get('locked') or k in r.get('locked_players',[])],can_reorder=r['phase']=='order' and not r.get('locked') and t not in r.get('locked_players',[]),traitor_count=len(traitors(r)),offline=[r['players'][k]['id'] for k in offline(r)],voted=t in r.get('votes',{}),vote_count=len(r.get('votes',{})),votes={r['players'][k]['id']:[r['players'][x]['id'] for x in vs] for k,vs in r.get('votes',{}).items()} if end and r.get('vote_visibility','full')=='full' else {})
def strict_json(raw):
 def pairs(items):
  result={}
  for key,value in items:
   if key in result:raise ValueError('duplicate JSON key')
   result[key]=value
  return result
 def invalid_constant(value):raise ValueError('invalid JSON constant')
 def finite_float(value):
  result=float(value)
  if not math.isfinite(result):raise ValueError('non-finite JSON number')
  return result
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid_constant,parse_float=finite_float)
STAMPS=('💕','🤣','😇','😈','🔥','❄️','✨','💀','🐱')
def validate_stamp(d):
 stamp=d.get('stamp','')
 if not isinstance(stamp,str) or stamp not in ('',*STAMPS):err('不正なスタンプです')
 return stamp
async def api(req):
 if req.content_length is not None and req.content_length>16384:raise web.HTTPRequestEntityTooLarge(max_size=16384,actual_size=req.content_length)
 if req.content_type!='application/json':err('JSON形式で送信してください')
 try: d=await req.json(loads=strict_json)
 except (ValueError,TypeError,RecursionError,LookupError): err('不正なJSONです')
 if not isinstance(d,dict):err('不正な操作です')
 if any(isinstance(v,str) and any(unicodedata.category(c)=='Cs' for c in v) for v in d.values()):err('不正な文字です')
 a=d.get('action'); t=d.get('token');
 if 'cross-site' in req.headers.getall('Sec-Fetch-Site', []):raise web.HTTPForbidden(text='外部サイトからの操作は禁止です')
 origins=req.headers.getall('Origin', [])
 if len(origins)>1:raise web.HTTPForbidden(text='外部サイトからの操作は禁止です')
 origin=origins[0] if origins else None
 if origin is not None:
  try:
   parsed=urlsplit(origin)
   allowed=os.environ.get('KOKORO_PUBLIC_ORIGIN')
   valid=(origin==allowed) if allowed else (parsed.scheme in ('http','https') and parsed.netloc==req.host and not parsed.path and not parsed.query and not parsed.fragment)
  except ValueError:valid=False
  if not valid:raise web.HTTPForbidden(text='外部サイトからの操作は禁止です')
 if not isinstance(a,str):err('不正な操作です')
 if t is not None and (not isinstance(t,str) or not re.fullmatch(r'[A-Za-z0-9_-]{32}',t)):err('不正なトークン')
 raw_code=d.get('code','');
 if not isinstance(raw_code,str) or (a!='create' and not re.fullmatch(r'[0-9A-Fa-f]{6}',raw_code)):err('部屋コードが不正です')
 code=raw_code.upper(); name=d.get('name',''); name=name.strip()[:24] if isinstance(name,str) else ''
 if a=='create':
  prune_expired()
  if len(rooms)>=MAX_ROOMS:err('部屋数の上限に達しました')
  visibility=d.get('vote_visibility','full')
  custom_topics=d.get('custom_topics',False)
  if type(custom_topics) is not bool:err('お題設定が不正です')
  if visibility not in ('full','counts'):err('公開方式が不正です')
  if not name or unicodedata.normalize('NFKC',name)=='システム' or any(unicodedata.category(c) in ('Cc','Cs','Cf') for c in name):err('名前が不正です')
  code=secrets.token_hex(3).upper()
  while code in rooms:code=secrets.token_hex(3).upper()
  t=secrets.token_urlsafe(24); r=dict(code=code,host=t,players={t:dict(name=name,id=secrets.token_hex(8),seen=time.time())},phase='lobby',mode='coop',category='全部',vote_visibility=visibility,custom_topics=custom_topics,chat=[],round=0);rooms[code]=r
 elif a=='join':
  prune_expired()
  r=rooms.get(code)
  if not r or r['phase']!='lobby' or len(r['players'])>=8:err('参加できない部屋です')
  if not name or unicodedata.normalize('NFKC',name)=='システム' or any(unicodedata.category(c) in ('Cc','Cs','Cf') for c in name):err('名前が不正です')
  if any(v['name'].casefold()==name.casefold() for v in r['players'].values()):err('同じ名前が使われています')
  t=secrets.token_urlsafe(24);r['players'][t]=dict(name=name,id=secrets.token_hex(8),seen=time.time())
 else:
  r=rooms.get(code)
  if r and all(time.time()-p.get('seen',0)>ROOM_TTL for p in r['players'].values()):
   del rooms[code];save();r=None
  if not r or t not in r['players']:err('部屋が見つかりません')
  transfer(r); p=r['players'][t]; p['seen']=time.time(); transfer(r); host=t==r['host']; phase=r['phase']
  if a=='leave':
   del r['players'][t]
   if not r['players']:del rooms[code]
   else:
    if host:r['host']=next(iter(r['players']));transfer(r)
    if phase!='lobby':
     reset(r)
     for v in r['players'].values():v.pop('number',None);v.pop('clue',None);v.pop('stamp',None)
     r['chat'].append(dict(name='システム',text='退出によりラウンドを終了しました。進行中の勝敗は無効です。'));r['chat']=r['chat'][-100:]
   save();return web.json_response({'left':True})
  elif a=='start':
   if not host or phase not in ('lobby','result'):err('開始できません')
   mode=d.get('mode');cat=d.get('category'); visibility=r.get('vote_visibility','full');
   if visibility not in ('full','counts'):err('公開方式が不正です')
   n=len(r['players'])
   if mode not in ('coop','traitor') or cat not in ['全部',*TOPICS]:err('設定が不正です')
   if n<(4 if mode=='traitor' else 2):err('人数が不足しています')
   count=d.get('traitor_count',1) if mode=='traitor' else 0
   if type(count) is not int or (mode=='traitor' and not 1<=count<=(n-1)//2):err('裏切り者の人数が不正です')
   if offline(r):err('切断中の参加者がいます')
   source=d.get('topic_source','auto')
   if source not in ('auto','manual'):err('お題設定が不正です')
   low=high=None
   if source=='manual':
    if not r.get('custom_topics',False):err('手動お題は無効です')
    def field(key,limit):
     value=d.get(key)
     if not isinstance(value,str) or not value.strip() or len(value.strip())>limit or any(unicodedata.category(c) in ('Cc','Cf','Cs') for c in value):err('お題と両端の説明を正しく入力してください')
     return value.strip()
    topic=field('custom_topic',100);low=field('topic_low',60);high=field('topic_high',60)
   else:topic=rng.choice(sum(TOPICS.values(),[]) if cat=='全部' else TOPICS[cat])
   r.update(vote_visibility=visibility,mode=mode,category=cat,phase='clue',round=r['round']+1,topic=topic,topic_low=low,topic_high=high,traitor=rng.choice(list(r['players'])) if mode=='traitor' else None,order=list(r['players']),success=None)
   r.update(traitor=None,traitors=rng.sample(list(r['players']),count),locked=False,locked_players=[],votes={},identified=False,order_success=None)
   rng.shuffle(r['order']);r['answer_order']=r['order'];r['order']=[];r['order_version']=0
   for v,num in zip(r['players'].values(),rng.sample(range(1,101),n)):v.update(number=num,clue='');v.pop('stamp',None)
  elif a=='clue':
   if phase!='clue':err('回答時間外です')
   s=d.get('text',''); s=s.strip()[:100] if isinstance(s,str) else ''
   if not s or any(c.isdecimal() or unicodedata.category(c) in ('Cc','Cf','Cs') for c in s):err('数字を使わず回答してください')
   if d.get('stamp'):err('回答スタンプは廃止されました')
   if len(r['order'])>=len(r['answer_order']) or r['answer_order'][len(r['order'])]!=t:err('あなたの回答順ではありません')
   if type(d.get('round')) is not int or d['round']!=r['round']:err('お題が更新されました')
   position=d.get('position')
   if type(position) is not int or not 0<=position<=len(r['order']):err('配置位置が不正です')
   p['clue']=s;r['order'].insert(position,t)
   if len(r['order'])==len(r['answer_order']):r['phase']='order'
  elif a in ('move','reorder'):
   if type(d.get('version')) is not int or d.get('version') != r.get('order_version',0):err('並び順が更新されました。再操作してください')
   if phase!='order' or r.get('locked') or t in r.get('locked_players',[]):err('並べ替えできません')
   if a=='reorder':
    ids=d.get('ids'); lookup={v['id']:k for k,v in r['players'].items()}
    if not isinstance(ids,list) or len(ids)!=len(lookup) or any(not isinstance(x,str) or x not in lookup for x in ids) or len(set(ids))!=len(ids):err('並び順が不正です')
    r['order']=[lookup[x] for x in ids];r['order_version']=r.get('order_version',0)+1
   else:
    k=next((k for k,v in r['players'].items() if v['id']==d.get('id')),None); delta=d.get('delta'); order=r['order']
    if k not in order or type(delta) is not int or delta not in (-1,1):err('操作が不正です')
    i=order.index(k);j=i+delta
    if 0<=j<len(order):
     order[i],order[j]=order[j],order[i];r['order_version']=r.get('order_version',0)+1
  elif a=='reveal':
   if type(d.get('version')) is not int or d.get('version') != r.get('order_version',0):err('並び順が更新されました。再確認してください')
   if not host or phase!='order':err('公開できません')
   if r['mode']=='traitor':r.update(phase='vote',locked=True,votes={})
   else:finish(r)
  elif a=='lock':
   if not host or phase!='order' or type(d.get('locked')) is not bool:err('ロック操作不可')
   if 'id' in d:
    target=next((k for k,v in r['players'].items() if v['id']==d['id']),None)
    if target is None:err('参加者が不正です')
    locks=set(r['players']) if r.get('locked') else set(r.get('locked_players',[]))
    if d['locked']:locks.add(target)
    else:locks.discard(target)
    r['locked']=False;r['locked_players']=list(locks)
   else:
    r['locked']=d['locked'];r['locked_players']=[]
  elif a=='vote':
   if phase!='vote' or t in r['votes']:err('投票できません')
   ids=d.get('ids'); lookup={v['id']:k for k,v in r['players'].items()}
   if not isinstance(ids,list) or any(not isinstance(x,str) or x not in lookup for x in ids) or len(ids)!=len(traitors(r)) or len(set(ids))!=len(ids):err('投票人数が不正です')
   if r['players'][t]['id'] in ids:err('自分には投票できません')
   r['votes'][t]=[lookup[x] for x in ids]
   if len(r['votes'])==len(r['players']):finish(r)
  elif a=='disconnect_decision':
   if not host or not offline(r) or d.get('decision') not in ('wait','abort'):err('操作できません')
   if d['decision']=='abort':
    for k in offline(r):del r['players'][k]
    reset(r)
  elif a=='reaction':
   stamp=d.get('stamp');now=time.time()
   if not isinstance(stamp,str) or stamp not in ('👏',*STAMPS[1:]):err('不正なリアクションです')
   if now-p.get('last_reaction',0)<1.5:err('少し待ってからリアクションしてください')
   p['last_reaction']=now;r['reaction_seq']=r.get('reaction_seq',0)+1
   r['reactions']=[e for e in r.get('reactions',[]) if now-e['at']<5][-39:]
   r['reactions'].append(dict(id=r['reaction_seq'],name=p['name'],stamp=stamp,at=now))
  elif a=='chat':
   s=d.get('text',''); s=s.strip()[:300] if isinstance(s,str) else ''
   if any(unicodedata.category(c) in ('Cc','Cf','Cs') for c in s):err('不正な文字です')
   stamp=validate_stamp(d)
   if (s or stamp) and time.time()-p.get('last_chat',0)<0.5:err('少し待ってから送信してください')
   if s or stamp:p['last_chat']=time.time();r['chat'].append(dict(name=p['name'],text=s,**({'stamp':stamp} if stamp else {})));r['chat']=r['chat'][-100:]
  elif a!='state':err('不明な操作')
 if a!='state' or r.get('persisted_host')!=r['host'] or time.time()-r.get('last_checkpoint',0)>=10:
  r['persisted_host']=r['host'];r['last_checkpoint']=time.time();save()
 return web.json_response(dict(token=t,state=view(r,t)))
async def health(req):
 db.execute("SELECT 1").fetchone()
 return web.json_response({"status":"ok"})
async def asset(req):return web.FileResponse(Path(__file__).with_name(req.match_info['asset']))
async def index(req):return web.FileResponse(Path(__file__).with_name('index.html'))
@web.middleware
async def no_cache(req,handler):
 try: response=await handler(req)
 except web.HTTPException as exc: response=web.Response(status=exc.status,body=exc.body,headers=exc.headers)
 response.headers['Cache-Control']='no-store'
 response.headers['X-Content-Type-Options']='nosniff'
 response.headers['X-Frame-Options']='DENY'
 response.headers['Referrer-Policy']='no-referrer'
 response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
 response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
 return response
async def periodic_prune():
 while True:
  await asyncio.sleep(PRUNE_INTERVAL)
  prune_expired()

async def expiry_lifecycle(app):
 prune_expired()
 task=asyncio.create_task(periodic_prune())
 try:
  yield
 finally:
  task.cancel()
  with suppress(asyncio.CancelledError):
   await task

async def checkpoint_on_shutdown(app):
 save()
def make_app():
 app=web.Application(client_max_size=16384,middlewares=[no_cache]);app.cleanup_ctx.append(expiry_lifecycle);app.on_shutdown.append(checkpoint_on_shutdown);app.router.add_get('/',index);app.router.add_get('/{asset:game\\.js|style\\.css}',asset);app.router.add_get('/health',health);app.router.add_post('/api',api);return app
app=make_app()
if __name__=='__main__':web.run_app(app,host='0.0.0.0',port=int(os.environ.get('PORT','8080')))
