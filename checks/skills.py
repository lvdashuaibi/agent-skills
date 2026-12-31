"""Offline checks for installable skills, anti-loophole visual/prose gates, and cross-agent hooks."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave
import yaml

from PIL import Image

root = Path(__file__).resolve().parents[1] / 'skills'
for name in ('quality-gate', 'motion-explainer', 'technical-writing', 'coding-standards'):
    skill = root / name
    header = (skill / 'SKILL.md').read_text().split('---', 2)[1]
    meta = yaml.safe_load(header)
    assert meta['name'] == name and 0 < len(meta['description']) <= 1024
    for md in skill.rglob('*.md'):
        for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', md.read_text()):
            if '://' not in link:
                assert (md.parent / link.split('#')[0]).exists(), (md, link)
print('Skill metadata and links OK (4 skills)', flush=True)

# 1. technical-writing snippet & anti-loophole checks
tw_lint = [sys.executable, str(root / 'technical-writing/scripts/lint_doc.py'), '--run-python']
with tempfile.TemporaryDirectory() as tw_tmp:
    tmp_p = Path(tw_tmp)
    good_md = tmp_p / 'good.md'
    good_md.write_text(
        "## 1. 系统总览与问题阶梯\n\n"
        "输入请求先经分词器转为整数序列，再经多层网络计算输出分布。\n\n"
        "<i>图 1-1　单条请求的正向流转示意。</i>\n\n"
        "<toggle>\n<b>点击展开验证脚本</b>\n\n```python\nassert 1 + 1 == 2\n```\n</toggle>\n",
        encoding='utf-8',
    )
    subprocess.run(tw_lint + [str(good_md)], check=True)

    # Under --profile chapter, thin 200-char summary markdown MUST be rejected by Ch10 benchmark depth gate
    assert subprocess.run(tw_lint + ['--profile', 'chapter', str(good_md)], capture_output=True).returncode != 0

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
        bad_md = tmp_p / 'bad.md'
        bad_md.write_text(bad_case, encoding='utf-8')
        assert subprocess.run(tw_lint + [str(bad_md)], capture_output=True).returncode != 0

    # Test anti-pill slotTape gate in viz_geo.cjs + lint_visual_scripts
    bad_script_dir = tmp_p / 'bad_scripts'
    bad_script_dir.mkdir()
    (bad_script_dir / 'pill_loophole.cjs').write_text(
        "const V = require('viz_geo.cjs');\n"
        "V.slotTape(ctx, 40, 80, [{ w: 260, text: '扁胶囊伪装文本框' }], 24);\n",
        encoding='utf-8',
    )
    res_pill = subprocess.run(
        tw_lint + [str(good_md), '--script-dir', str(bad_script_dir)],
        capture_output=True, text=True,
    )
    assert res_pill.returncode != 0 and 'ZERO-PILL-SCRIPT' in res_pill.stderr, res_pill.stderr

    # Test GIF continuous-motion gate: 3-phase static PPT jump-cut MUST fail, continuous motion MUST pass
    bad_vis_dir = tmp_p / 'bad_vis'
    bad_vis_dir.mkdir()
    jumpcut_frames = []
    for f in range(45):
        im = Image.new('RGB', (400, 160), (255, 255, 255))
        im.putpixel((f, 0), (254, 254, 255))  # prevent Pillow frame dedup, mimicking ffmpeg 75-frame static jumpcut
        ph = 0 if f < 15 else (1 if f < 30 else 2)
        for x in range(30 + ph * 80, 60 + ph * 80):
            for y in range(60, 80):
                im.putpixel((x, y), (29, 78, 216))
        jumpcut_frames.append(im)
    jumpcut_frames[0].save(
        bad_vis_dir / 'jumpcut.gif', save_all=True, append_images=jumpcut_frames[1:], duration=50, loop=0
    )
    res_gif_bad = subprocess.run(
        tw_lint + [str(good_md), '--visual-dir', str(bad_vis_dir)],
        capture_output=True, text=True,
    )
    assert res_gif_bad.returncode != 0 and 'GIF-STATIC-JUMPCUT' in res_gif_bad.stderr, res_gif_bad.stderr

    good_vis_dir = tmp_p / 'good_vis'
    good_vis_dir.mkdir()
    smooth_frames = []
    for f in range(45):
        im = Image.new('RGB', (400, 160), (255, 255, 255))
        x0 = 20 + f * 6
        for x in range(x0, x0 + 24):
            for y in range(65, 82):
                im.putpixel((x, y), (29, 78, 216))
        smooth_frames.append(im)
    smooth_frames[0].save(
        good_vis_dir / 'smooth.gif', save_all=True, append_images=smooth_frames[1:], duration=50, loop=0
    )
    subprocess.run(tw_lint + [str(good_md), '--visual-dir', str(good_vis_dir)], check=True)
print('technical-writing anti-pill, Ch10 depth, and GIF continuous-motion checks OK', flush=True)

# 2. quality-gate cross-host PreToolUse hook & self-review forgery checks
qg_engine = [sys.executable, str(root / 'quality-gate/scripts/gate_engine.py')]
qg_hook = [sys.executable, str(root / 'quality-gate/scripts/pre_publish_hook.py')]
with tempfile.TemporaryDirectory() as qg_tmp:
    qp = Path(qg_tmp)
    doc = qp / 'chapter.md'
    doc.write_text('## 1. 测试章节\n\n<image source="imgs/a.png" />\n\n正文内容。' * 120, encoding='utf-8')
    pkt = qp / 'packet.json'
    subprocess.run(
        qg_engine + [
            'prepare-review',
            '--domain', 'technical-writing',
            '--target', str(doc),
            '--rubric', str(root / 'technical-writing/references/critic-rubric.md'),
            '--writer-session', 'sess-writer-01',
            '--out-packet', str(pkt),
        ],
        check=True,
    )
    verdict_file = qp / 'verdict.json'
    verdict_file.write_text(
        json.dumps({
            'verdict': 'PASS',
            'benchmark_compared': 'Ch10',
            'checks': {
                f'k{i}': {'pass': True, 'evidence': 'Verified against Chapter 10 benchmark thoroughly.'}
                for i in range(6)
            },
            'blocking_issues': [],
        }),
        encoding='utf-8',
    )
    # Self-evaluation (critic_session == writer_session) MUST fail
    forged = subprocess.run(
        qg_engine + [
            'record-critic',
            '--packet', str(pkt),
            '--verdict-json', str(verdict_file),
            '--critic-session', 'sess-writer-01',
            '--out-receipt', str(qp / 'receipt.json'),
        ],
        capture_output=True, text=True,
    )
    assert forged.returncode != 0 and 'Self-evaluation forbidden' in forged.stderr, forged.stderr

    # Fake random critic_session without host transcript MUST also fail
    fake_sess = subprocess.run(
        qg_engine + [
            'record-critic',
            '--packet', str(pkt),
            '--verdict-json', str(verdict_file),
            '--critic-session', 'nonexistent-forged-subagent-999',
            '--out-receipt', str(qp / 'receipt.json'),
        ],
        capture_output=True, text=True,
    )
    assert fake_sess.returncode != 0 and 'attestation failed' in fake_sess.stderr, fake_sess.stderr

    # Unverified Notion replace_content MUST be denied across Antigravity, Claude Code, and Cursor
    unverified_body = doc.read_text(encoding='utf-8').replace('imgs/a.png', 'file-upload://12345')
    for host_name, sample_payload, deny_token in [
        (
            'antigravity',
            {
                'hookEventName': 'PreToolUse',
                'toolCall': {
                    'name': 'call_mcp_tool',
                    'args': {
                        'ServerName': 'notion_notion',
                        'ToolName': 'notion-update-page',
                        'Arguments': {'page_id': 'p1', 'command': 'replace_content', 'new_str': unverified_body},
                    },
                },
            },
            '"decision": "deny"',
        ),
        (
            'claude',
            {
                'hook_event_name': 'PreToolUse',
                'tool_name': 'mcp__notion_notion__notion-update-page',
                'tool_input': {'page_id': 'p1', 'command': 'replace_content', 'new_str': unverified_body},
            },
            '"permissionDecision": "deny"',
        ),
        (
            'cursor',
            {
                'hook_event_name': 'beforeMCPExecution',
                'tool_name': 'notion-update-page',
                'tool_input': {'page_id': 'p1', 'command': 'replace_content', 'new_str': unverified_body},
            },
            '"permission": "deny"',
        ),
    ]:
        h_res = subprocess.run(qg_hook, input=json.dumps(sample_payload), capture_output=True, text=True, check=True)
        assert deny_token in h_res.stdout, (host_name, h_res.stdout)
print('quality-gate anti-forgery and multi-host PreToolUse deny checks OK', flush=True)

# 3. motion-explainer offline checks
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
    data = [{'char': c, 'start': i / 10, 'end': (i + 1) / 10} for i, c in enumerate(text)]
    stamps = folder / 'source.jsonl'

    def write(rows):
        stamps.write_text(''.join(json.dumps(r) + '\n' for r in rows))

    align = [sys.executable, str(base / 'scripts/narration.py'), 'align', str(script), tmp, '--speed', '1.25']
    for invalid in [data[1:], data + [dict(char='错', start=6.7, end=6.8)], list(reversed(data))]:
        write(invalid)
        assert subprocess.run(align, capture_output=True).returncode != 0
        assert not (folder / 'timeline.json').exists()
    write(data)
    subprocess.run(align, check=True)
    timeline = json.loads((folder / 'timeline.json').read_text())
    assert abs(timeline['cues']['travel'] - text.index('移到') / 12.5) < .001
    assert (folder / 'captions.srt').read_text().count('-->') == len(lines)
    print('Aligned cues, SRT, speed and bad inputs OK', flush=True)

    for mode, duration in [('silent', 12), ('narrated', 7.1)]:
        target = folder / (mode + '.mp4')
        opts = ['env', 'SAVE=' + str(target)]
        if mode == 'narrated':
            opts += ['NARRATION_DIR=' + tmp]
        subprocess.run(opts + ['node', 'film.cjs'], cwd=project, check=True)
        streams = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(target)
        ]))['streams']
        assert [s['codec_type'] for s in streams] == (['video', 'audio'] if mode == 'narrated' else ['video'])
        assert all(abs(float(s['duration']) - duration) < .12 for s in streams)
        print(mode, [(s['codec_name'], s['duration']) for s in streams], flush=True)
