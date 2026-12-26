"""Generate a Doubao narration take, or align an existing one without network access."""
import argparse
import getpass
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unicodedata
from urllib import error, parse, request


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKC', text).casefold()
                   if c.isalnum() or unicodedata.category(c).startswith('S'))


def read_script(path):
    lines = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(lines, list) or not lines:
        raise ValueError('需要非空的旁白数组')
    ids = set()
    for i, row in enumerate(lines, 1):
        key, text = row['id'], row['text']
        if not key or not isinstance(key, str) or key in ids:
            raise ValueError(f'第 {i} 句需要唯一的 id')
        ids.add(key)
        phrase = normalized(text)
        if not phrase or '\n' in text:
            raise ValueError(f'第 {i} 句应为单行旁白')
        if 'anchor' in row:
            token = normalized(row['anchor'])
            if not token or phrase.find(token) < 0 or phrase.find(token) != phrase.rfind(token):
                raise ValueError(f'第 {i} 句的触发词必须恰好出现一次')
    return lines


class Direct(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def generate(lines, folder, model, direction):
    if folder.exists():
        raise ValueError('请为新配音选择未使用的目录，已有音轨可直接 align')
    key = os.environ.get('ARK_API_KEY')
    if not key and sys.stdin.isatty():
        key = getpass.getpass('Ark API Key: ')
    if not key:
        raise ValueError('缺少 ARK_API_KEY')
    text = ''.join(row['text'] for row in lines)
    body = dict(model=model, content=[dict(type='text', text=direction +
                '。仅朗读以下台词，保持相同音色，无音乐、无音效、无环境声。台词如下。\n' + text)],
                output_format='wav', audio_config=dict(sample_rate=44100),
                include=['subtitles.srt', 'subtitles.jsonl'], watermark=True)
    req = request.Request('https://ark.cn-beijing.volces.com/api/v3/contents/generations',
                          data=json.dumps(body, ensure_ascii=False).encode(),
                          headers={'Authorization': 'Bearer ' + key.strip(),
                                   'Content-Type': 'application/json'})
    folder.mkdir(mode=0o700, parents=True)
    direct = request.build_opener(Direct)
    with direct.open(req, timeout=520) as res:
        content = json.load(res)['content']
    files = {'narration.wav': content['audios'][0]['url']}
    for item in content.get('subtitles', []):
        if item['format'] in ('srt', 'jsonl'):
            files['source.' + item['format']] = item['url']
    for name, url in files.items():
        parsed = parse.urlsplit(url)
        if parsed.scheme != 'https' or not (parsed.hostname or '').endswith('.volces.com'):
            raise ValueError('下载域名与预期不符，请核对服务文档')
        with direct.open(url, timeout=120) as res:
            data = res.read()
        if not data or (name.endswith('.wav') and data[:4] != b'RIFF'):
            raise ValueError('返回文件异常，请核对服务结果')
        (folder / name).write_bytes(data)
    if 'source.jsonl' not in files:
        raise ValueError('未返回逐字时间戳，请保留音频并另行对齐')


def srt_time(ms):
    hours, left = divmod(ms, 3600000)
    minutes, left = divmod(left, 60000)
    seconds, frac = divmod(left, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{frac:03}'


def align(lines, folder, speed):
    if not 0.5 <= speed <= 2:
        raise ValueError('速度倍率应在 0.5 到 2 之间')
    audio = folder / 'narration.wav'
    duration = float(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'default=nw=1:nk=1', str(audio)], text=True))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('音轨时长无效')
    chars, times = [], []
    with (folder / 'source.jsonl').open(encoding='utf-8-sig') as source:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            start, end = float(row['start']), float(row['end'])
            if not 0 <= start <= end <= duration + 0.05 or (times and start < times[-1][0]):
                raise ValueError('时间戳逆序或超出音轨范围')
            for char in normalized(row['char']):
                chars.append(char)
                times.append((start, end))
    transcript = ''.join(chars)
    offset, cues, captions = 0, {}, []
    for i, row in enumerate(lines, 1):
        phrase = normalized(row['text'])
        if not transcript.startswith(phrase, offset):
            raise ValueError(f'配音与第 {i} 句不一致，请核对读音、漏字和重复')
        pos = offset + phrase.find(normalized(row.get('anchor', '')))
        cues[row['id']] = times[pos][0] / speed
        start = round(times[offset][0] * 1000 / speed)
        offset += len(phrase)
        end = round(times[offset-1][1] * 1000 / speed)
        if end <= start or (captions and captions[-1][1] > start):
            raise ValueError(f'第 {i} 句字幕时段无效，检查是否拆开了同一词')
        captions.append([start, end, row.get('caption', row['text'])])
    if offset != len(chars):
        raise ValueError('时间戳末尾有多余台词')
    srt = ''.join(f'{i}\n{srt_time(a)} --> {srt_time(b)}\n{s}\n\n'
                  for i, (a,b,s) in enumerate(captions, 1))
    output = {'duration': duration / speed, 'speed': speed, 'cues': cues,
              'captions': [[a/1000,b/1000,s] for a,b,s in captions]}
    (folder / 'captions.srt').write_text(srt, encoding='utf-8')
    (folder / 'timeline.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{len(lines)} 句，音频 {duration / speed:.2f} 秒')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    synth = modes.add_parser('synthesize', help='调用火山方舟，可能产生费用')
    synth.add_argument('--model', default='doubao-seed-audio-1-5-261128')
    synth.add_argument('--direction', default='一位工程师用自然的普通话给同事讲解技术原理，语速适中，吐字清楚')
    sync = modes.add_parser('align', help='从已有 WAV 和 JSONL 生成字幕及动画时间轴')
    sync.add_argument('--speed', type=float, default=1.0)
    for cmd in [synth, sync]:
        cmd.add_argument('script', type=Path)
        cmd.add_argument('folder', type=Path)
    opts = parser.parse_args()
    lines = read_script(opts.script)
    if opts.mode == 'synthesize':
        generate(lines, opts.folder, opts.model, opts.direction)
    else:
        align(lines, opts.folder, opts.speed)


if __name__ == '__main__':
    try:
        main()
    except error.HTTPError as e:
        sys.exit(f'HTTP {e.code}，请核对方舟模型权限和服务状态，请勿自动重复提交')
    except (OSError, subprocess.SubprocessError) as e:
        sys.exit(f'{type(e).__name__}，检查输入文件、ffprobe 或网络状态')
    except (ValueError, KeyError, IndexError, TypeError) as e:
        sys.exit(f'输入或返回格式错误，{e}')
