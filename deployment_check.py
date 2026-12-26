"""Verify persistence across an externally managed restart (isolated test deployment only)."""
import argparse, json, pathlib, urllib.request

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['prepare','verify'])
    p.add_argument('--url', default='http://127.0.0.1:8080')
    p.add_argument('--snapshot', required=True, type=pathlib.Path)
    args = p.parse_args()
    def call(action, **kw):
        req = urllib.request.Request(args.url.rstrip('/')+'/api', data=json.dumps(dict(action=action, **kw)).encode(), headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.load(response)
    if args.stage == 'prepare':
        x = call('create', name='deployment-host')
        host = dict(code=x['state']['code'], token=x['token'])
        x = call('join', code=host['code'], name='deployment-guest')
        guest = dict(code=host['code'], token=x['token'])
        st=call('start', **host, mode='coop', category='全部')['state']
        call('clue', **(host if st['current_answerer']==st['me'] else guest), text='保存確認',position=0,round=st['round'])
        sessions = [host, guest]
        snapshot = dict(sessions=sessions, states=[call('state', **s)['state'] for s in sessions])
        with args.snapshot.open('x', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False)
        print('Prepared two-player active round')
    else:
        snapshot = json.loads(args.snapshot.read_text(encoding='utf-8'))
        actual = [call('state', **s)['state'] for s in snapshot['sessions']]
        for before, after in zip(snapshot['states'], actual):
            for field in ('code','me','number','phase','players','topic','round','answer_order','current_answerer','order'):
                if before[field] != after[field]:
                    raise RuntimeError('Restoration mismatch: '+field)
        print('PASS: both sessions, secret numbers, clue, topic and phase restored')
        args.snapshot.unlink()
if __name__ == '__main__':
    main()
