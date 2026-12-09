#!/usr/bin/env python3
"""Fetch date-stamped npm counts, once per name; preserve HTTP errors as unknown."""
import argparse
import concurrent.futures
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def get(names):
    query = ','.join(urllib.parse.quote(n, safe='') for n in names)
    url = 'https://api.npmjs.org/downloads/point/2026-12-02:2026-12-08/' + query
    try:
        with urllib.request.urlopen(url, timeout=25) as response:
            body = json.load(response)
        if len(names) == 1:
            body = {names[0]: body}
        return [{'package': n, 'status': 'ok' if isinstance(body.get(n), dict) and 'downloads' in body[n] else 'missing',
                 'downloads': (body.get(n) or {}).get('downloads'),
                 'start': (body.get(n) or {}).get('start'), 'end': (body.get(n) or {}).get('end'), 'source': url} for n in names]
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return [{'package': n, 'status': 'request_failed', 'error': str(exc), 'source': url} for n in names]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('audit_dir', type=Path)
    args = parser.parse_args()
    root = args.audit_dir
    rows = [json.loads(l) for l in (root/'dist_check.jsonl').read_text().split('\n') if l]
    names = sorted({r['npm_name'] for r in rows if r.get('npm_name') and r.get('npm_exists')} | {'ds-bot','dsh-moyu-workbench'})
    plain = [n for n in names if not n.startswith('@')]
    jobs = [plain[i:i+100] for i in range(0,len(plain),100)] + [[n] for n in names if n.startswith('@')]
    output = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for group in pool.map(get, jobs):
            output.extend(group)
    # Retry transient errors individually; no zero substitution.
    failed = [r['package'] for r in output if r['status'] != 'ok']
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        retried = {r['package']:r for group in pool.map(get, [[n] for n in failed]) for r in group}
    output = [retried.get(r['package'],r) for r in output]
    (root/'review/npm-weekly-dated.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'packages':len(output),'ok':sum(r['status']=='ok' for r in output),'unknown':sum(r['status']!='ok' for r in output),'downloads':sum(r.get('downloads') or 0 for r in output)},indent=2))


if __name__ == '__main__':
    main()
