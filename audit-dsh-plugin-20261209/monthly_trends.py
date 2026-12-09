"""Reproduce the Oct/Nov repository and owner counts in the trends article."""
import json
import re
from collections import Counter
from pathlib import Path

snapshot = Path(__file__).resolve().parent
patterns = {
    '模型路由': r'provider|路由|模型接入|模型渠道',
    '上下文压缩': r'上下文压缩|压缩上下文|context comp(?:ress|act)|live.compact',
    '协作派工': r'多智能体|multi.agent|多\s*agent|agent 协作|multi.bot',
    '任务看板': r'任务看板|任务卡|任务面板|kanban|任务追踪|任务跟踪',
    '内容生产': r'公众号|自媒体|分镜|视频剪辑|内容生产',
    '审查测试': r'代码审查|代码审阅|code review|回归测试|regression test|单元测试|unit test',
}
native = {r['repo'] for r in map(json.loads, (snapshot/'native_plugins.jsonl').read_text().split('\n')[:-1])}
with (snapshot/'repos.jsonl').open() as source:
    repos = [r for r in map(json.loads, source) if r['repo'] in native and not r['fork'] and not r['archived']]
families = {r['repo']: r['content_family'] for r in json.loads((snapshot/'plugin_landscape.json').read_text())['records']}
output = {}
for month in ('2026-10', '2026-11'):
    cohort = [r for r in repos if r['created'].startswith(month)]
    signals = {}
    for name, pattern in patterns.items():
        matched = [r for r in cohort if re.search(pattern, r['repo']+' '+(r['desc'] or ''), re.I)]
        signals[name] = {'repos': len(matched), 'owners': len({r['repo'].split('/')[0] for r in matched})}
    output[month] = {'repos': len(cohort), 'families': Counter(families[r['repo']] for r in cohort), 'signals': signals}
print(json.dumps(output, ensure_ascii=False, indent=2))
