"""Offline checks for installable skills. No API key or real speech needed."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import wave
import yaml

root = Path(__file__).resolve().parents[1] / 'skills'
for name in ('motion-explainer', 'technical-writing', 'coding-standards'):
    skill = root / name
    header = (skill / 'SKILL.md').read_text().split('---', 2)[1]
    meta = yaml.safe_load(header)
    assert meta['name'] == name and 0 < len(meta['description']) <= 1024
    tracked = subprocess.check_output(['git', 'ls-files', '--', '*.md'], cwd=skill, text=True)
    for relative in tracked.splitlines():
        md = skill / relative
        for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', md.read_text()):
            if '://' not in link:
                assert (md.parent / link.split('#')[0]).exists(), (md, link)
print('Skill metadata and links OK', flush=True)

tw_lint = ['python3', str(root / 'technical-writing/scripts/lint_doc.py'), '--run-python']
with tempfile.TemporaryDirectory() as tw_tmp:
    good_md = Path(tw_tmp) / 'good.md'
    good_md.write_text(
        "## 1. 系统总览与问题阶梯\n\n"
        "输入请求先经分词器转为整数序列，再经多层网络计算输出分布。\n\n"
        "<i>图 1-1　单条请求的正向流转示意。</i>\n\n"
        "<toggle>\n<b>点击展开验证脚本</b>\n\n```python\nassert 1 + 1 == 2\n```\n</toggle>\n",
        encoding='utf-8',
    )
    subprocess.run(tw_lint + [str(good_md)], check=True)
    for bad_case in [
        "## 1. 为什么需要缓存\n\n正文段落。\n",
        "## 1. 缓存机制\n\n这真是终极杀手锏！\n",
        "## 1. 缓存机制\n\n<b>`Prefill` 阶段</b>在首轮完成。\n",
        "## 1. 缓存机制\n\n<i>图 1-1　首图。</i>\n\n<i>图 1-3　跳号图。</i>\n",
        "## 1. 缓存机制\n\n第1列 [0.0, 0.8, 0.5] 与第2列 [0.9, 0.0, 0.0] 乘以 [0.5, 0.5, 0.1] 得 [0.45, 0.45]。\n",
        "## 1. 缓存机制\n\n接住第 2.3 节拼好的输入张量，先看它离预测下一个词还差在哪：四行数字彼此孤立、静态死板。\n",
        "## 1. 缓存机制\n\n段落一。\n\n段落二。\n\n段落三。\n\n段落四。\n\n段落五。\n\n段落六。\n",
        "## 1. 缓存机制\n\n```python\nassert 1 == 2\n```\n",
    ]:
        bad_md = Path(tw_tmp) / 'bad.md'
        bad_md.write_text(bad_case, encoding='utf-8')
        assert subprocess.run(tw_lint + [str(bad_md)], capture_output=True).returncode != 0
print('technical-writing lint_doc checks OK', flush=True)

base = root / 'motion-explainer'
project = base / 'assets/starter'
script = project / 'narration.json'
lines = json.loads(script.read_text())
text = ''.join(r['text'] for r in lines)
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    with wave.open(str(folder / 'narration.wav'), 'wb') as audio:
        audio.setparams((1, 2, 16000, 0, 'NONE', ''))
        audio.writeframes(bytes(16000 * 2 * 7))
    data = [{'char': c, 'start': i/10, 'end': (i+1)/10} for i,c in enumerate(text)]
    stamps = folder / 'source.jsonl'

    def write(rows):
        stamps.write_text(''.join(json.dumps(r) + '\n' for r in rows))

    align = ['python3', str(base / 'scripts/narration.py'), 'align', str(script), tmp, '--speed', '1.25']
    for invalid in [data[1:], data+[dict(char='错',start=6.7,end=6.8)], list(reversed(data))]:
        write(invalid)
        assert subprocess.run(align, capture_output=True).returncode != 0
        assert not (folder / 'timeline.json').exists()
    write(data)
    subprocess.run(align, check=True)
    timeline = json.loads((folder / 'timeline.json').read_text())
    assert abs(timeline['cues']['travel'] - text.index('移到') / 12.5) < .001
    assert (folder / 'captions.srt').read_text().count('-->') == len(lines)
    print('Aligned cues, SRT, speed and bad inputs OK', flush=True)

    for mode, duration in [('silent',12), ('narrated',7.1)]:
        target = folder / (mode + '.mp4')
        opts = ['env','SAVE='+str(target)]
        if mode == 'narrated':
            opts += ['NARRATION_DIR='+tmp]
        subprocess.run(opts + ['node','film.cjs'], cwd=project, check=True)
        streams = json.loads(subprocess.check_output([
            'ffprobe','-v','error','-show_streams','-of','json',str(target)]))['streams']
        assert [s['codec_type'] for s in streams] == (['video','audio'] if mode=='narrated' else ['video'])
        assert all(abs(float(s['duration'])-duration)<.12 for s in streams)
        print(mode, [(s['codec_name'],s['duration']) for s in streams], flush=True)
