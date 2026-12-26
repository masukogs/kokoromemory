import os, tempfile, subprocess, sys, time, socket, unittest, urllib.request
from playwright.sync_api import sync_playwright, expect
class Browser(unittest.TestCase):
 def test_browser_flow(self):
  with tempfile.TemporaryDirectory() as d:
   with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
   url=f'http://127.0.0.1:{port}'
   proc=subprocess.Popen([sys.executable,'server.py'],env=dict(os.environ,PORT=str(port),KOKORO_DB=d+'/db'),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   try:
    for _ in range(100):
     try:urllib.request.urlopen(url,timeout=1).close();break
     except OSError:time.sleep(.05)
    with sync_playwright() as p:
     b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox']); pages=[];errors=[]
     for i in range(4):
      ctx=b.new_context(viewport={'width':390 if i else 1280,'height':844},is_mobile=bool(i),has_touch=bool(i));q=ctx.new_page();q.on('pageerror',lambda e:errors.append(str(e)));
      q.goto(url); q.locator('#name').fill('Player'+str(i))
      if i==0:q.locator('#customTopics').check();q.get_by_text('部屋を作る',exact=True).click();expect(q.locator('#room')).to_contain_text('部屋 ');code=q.locator('#room').inner_text().split()[1]
      else:q.locator('#code').fill(code);q.get_by_role('button',name='参加',exact=True).click();expect(q.locator('#game')).to_be_visible()
      pages.append(q)
     h=pages[0];expect(h.locator('#roomDetails')).not_to_have_attribute('open','');h.locator('#roomDetails summary').click();expect(h.locator('#people')).to_contain_text('4/8');h.locator('#roomDetails summary').click();h.locator('#mode').select_option('traitor');h.locator('#manualOpen').click();h.locator('#customTopic').fill('動物の強さ');h.locator('#topicLow').fill('弱い');h.locator('#topicHigh').fill('強い');h.locator('#manualStart').click();expect(h.locator('#topic')).to_contain_text('動物の強さ')
     for i in range(4):
      q=next((q for q in pages if q.locator('#clue').is_visible()),None)
      for _ in range(100):
       if q is not None:break
       time.sleep(.1);q=next((q for q in pages if q.locator('#clue').is_visible()),None)
      self.assertIsNotNone(q);q.locator('#clue').fill('例')
      if i: q.locator('.insert-slot').last.click()
      q.get_by_role('button',name='回答と配置を確定',exact=True).click();expect(q.locator('#clue')).to_be_hidden()
     expect(h.locator('#highEnd')).to_contain_text('100');expect(h.locator('#lowEnd')).to_contain_text('1');self.assertTrue(h.locator('#highEnd').evaluate('(e)=>e.getBoundingClientRect().top') < h.locator('#lowEnd').evaluate('(e)=>e.getBoundingClientRect().top'));expect(h.locator('#lowEnd')).to_be_visible();expect(h.locator('#highEnd')).to_be_visible();h.locator('#lockPanel summary').click();expect(h.locator('#lock')).to_be_visible();h.locator('#lock').click();expect(h.locator('#order button')).to_have_count(0);h.locator('#lock').click();expect(h.locator('#order button')).to_have_count(8)
     h.locator('#lockPlayers label').nth(1).locator('input').click();expect(pages[1].locator('#order button')).to_have_count(0);expect(h.locator('#order button')).to_have_count(8);h.locator('#lockPlayers label').nth(1).locator('input').click();expect(pages[1].locator('#order button')).to_have_count(8);h.locator('#lockPanel summary').click()
     first=h.locator('#order .item').first; original=first.get_attribute('data-player');first.get_by_role('button',name='下へ').click();expect(h.locator('#order .item').nth(1)).to_have_attribute('data-player',original)
     h.locator('#order .item').nth(1).drag_to(h.locator('#order .item').first);expect(h.locator('#order .item').first).to_have_attribute('data-player',original)
     # Exercise real touch pointer events through Chromium's CDP input interface.
     mobile=pages[1];items=mobile.locator('#order .item');expect(items.first).to_have_attribute('data-player',original)
     grip=items.first.locator('.touch-grip');items.nth(1).scroll_into_view_if_needed();grip.scroll_into_view_if_needed();start=grip.bounding_box();end=items.nth(1).bounding_box();self.assertIsNotNone(start);self.assertIsNotNone(end)
     cdp=mobile.context.new_cdp_session(mobile);x=start['x']+start['width']/2;y=start['y']+start['height']/2;tx=end['x']+end['width']/2;ty=end['y']+end['height']/2
     self.assertTrue(mobile.evaluate('([x,y])=>!!document.elementFromPoint(x,y)?.closest(".touch-grip")',[x,y]));self.assertTrue(mobile.evaluate('([x,y])=>!!document.elementFromPoint(x,y)?.closest("#order .item")',[tx,ty]))
     cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
     try:
      for step in range(1,6):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+(tx-x)*step/5,'y':y+(ty-y)*step/5}]})
     finally:cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
     expect(items.nth(1)).to_have_attribute('data-player',original);expect(h.locator('#order .item').nth(1)).to_have_attribute('data-player',original)
     h.locator('#sound').click();expect(h.locator('#sound')).to_contain_text('ON');h.locator('#reveal').click() 
     for q in pages:
      expect(q.locator('#vote')).to_be_visible();q.locator('#voteChoices input').first.check();q.locator('#voteSubmit').click()
     for q in pages:
      expect(q.locator('#phase')).to_have_text('結果発表');self.assertTrue(q.evaluate('document.documentElement.scrollWidth <= innerWidth'))
     expect(h.locator('#play')).to_have_class('reveal-pop');h.emulate_media(reduced_motion='reduce');self.assertEqual(h.locator('#play').evaluate('(e)=>getComputedStyle(e).animationName'),'none')
     h.locator('#clue').evaluate("e=>e.value='前回の回答'");h.locator('#manualOpen').click();h.locator('#customTopic').fill('前回の下書き');h.locator('#topicLow').fill('低い');h.locator('#topicHigh').fill('高い');h.locator('#manualCancel').click()
     h.locator('.chat-panel summary').click();h.locator('#msg').fill('残すチャット');h.locator('.chat-panel form button').click();expect(h.locator('#messages')).to_contain_text('残すチャット');h.locator('#msg').fill('未送信チャット');h.locator('#autoStart').click();expect(h.locator('#phase')).to_have_text('回答しよう');expect(h.locator('#clue')).to_have_value('');expect(h.locator('#customTopic')).to_have_value('');expect(h.locator('#topicLow')).to_have_value('');expect(h.locator('#topicHigh')).to_have_value('');expect(h.locator('#messages')).to_contain_text('残すチャット');expect(h.locator('#msg')).to_have_value('未送信チャット')
     h.once('dialog',lambda d:d.dismiss());h.locator('#home').click();expect(h.locator('#game')).to_be_visible();h.once('dialog',lambda d:d.accept());h.locator('#home').click();expect(h.locator('#entry')).to_be_visible();expect(h.locator('#game')).to_be_hidden()
     self.assertEqual(errors,[]);b.close()
   finally:proc.terminate();proc.wait()
