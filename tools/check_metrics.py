# -*- coding: utf-8 -*-
"""API 저장 항목 ↔ 사용처 연결 검사 (data/metric_registry.json)
  python tools/check_metrics.py          → 결과 출력 (planned 는 할 일 목록)
  python tools/check_metrics.py --strict → 등록 안 된 항목·사용처 누락·planned 가 하나라도 있으면 실패
"""
import json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
R = json.load(open(os.path.join(ROOT, 'data/metric_registry.json'), encoding='utf-8'))
D = json.load(open(os.path.join(ROOT, 'data/api_details.json'), encoding='utf-8'))
# 사이트에 주입된 데이터 덩어리(아주 긴 줄)는 빼고 코드만 검사
_strip = lambda t: '\n'.join(l for l in t.split('\n') if len(l) < 20000)
SRC = {'site': _strip(open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()),
       'cp': open(os.path.join(ROOT, 'scripts/hush_stats.py'), encoding='utf-8').read()}
stored = set()
for g in D.values():
    for p in g['p']: stored.update(p.keys())
F = R['fields']; errs, todo = [], []
for k in sorted(stored):
    if k not in F: errs.append(f'등록 안 됨: {k} — data/metric_registry.json 에 사용처나 unused 이유를 적으세요')
for k, e in F.items():
    st = e.get('status')
    if st == 'unused':
        if not e.get('note'): errs.append(f'{k}: unused 인데 이유(note) 없음')
        continue
    for u in e.get('uses', []):
        pat = r"(\.|\[\s*['\"]|get\(\s*['\"]|['\"])" + re.escape(k) + r"\b"
        if not re.search(pat, SRC[u]):
            (todo if st == 'planned' else errs).append(f'{k} ({e["label"]}) → {u} 에서 아직 안 씀' + (f' · 예정: {", ".join(e.get("to", []))}' if e.get('to') else ''))
for k, e in R.get('derived', {}).items():
    if k.startswith('_'): continue
    if k not in SRC['site']: (todo if e.get('status') == 'planned' else errs).append(f'[계산 지표] {k} ({e["label"]}) · 예정: {", ".join(e.get("to", []))}')
if R.get('frames', {}).get('status') == 'planned' and 'frames.json' not in SRC['site']:
    todo.append('[frames] 선수별 분당 데이터 → ' + ', '.join(R['frames']['to']))
print(f'■ 저장 항목 {len(stored)}개 · 등록 {len(F)}개')
for e in errs: print('  ✗', e)
if todo:
    print(f'■ 반영 예정 (할 일) {len(todo)}건')
    for t in todo: print('  ·', t)
if not errs and not todo: print('  ✓ 모든 항목이 사용처와 연결됨')
if errs or ('--strict' in sys.argv and todo): sys.exit(1)
