# 配音与字幕同步

先确定实际使用的音轨。用户只要分镜或已提供录音时，不发起合成。已有逐字时间戳可以直接跳到对齐。只有句级 SRT 时按句确定范围，听音频补关键动作的时码，不按字数均分冒充逐字时间。

## 服务选择

本系列首版使用火山方舟的豆包 Seed-Audio 1.5 文生音频。随附的 [Python 工具](../scripts/narration.py)只接入这条路径。模型版本、可用区域和单次长度以实际项目为准。

| 已确认的服务 | 授权与返回结果 |
| --- | --- |
| 火山方舟 Seed-Audio | 读取方舟授权的 API Key，按文生音频接口获取 WAV、SRT、JSONL。工具使用北京区域，默认版本可用 `--model` 指定 |
| [豆包语音专用接口](https://console.volcengine.com/speech/new/overview) | 新版使用语音控制台的 Key、资源 ID 与音色 ID，旧版按对应应用的授权方式调用。需要另接该服务的客户端，再转换时间戳 |

用户明确指定服务时照其选择执行。遇到 401 先核对凭据所属产品和接口，不把同一凭据轮流提交给不同服务。超时或下载失败时先核查原任务与已经落地的文件，避免重复收费。不要把密钥写入提示词、脚本、命令参数、仓库或输出。仅向已授权的服务提交台词和发音指示，排除制作说明、日志和私有素材。

## 台词与动作

按可读的短句准备一份 [JSON 旁白稿](../assets/starter/narration.json)。每项的 `id` 是稳定动作名，`text` 是实际发音的台词，包含标点。可选的 `anchor` 是本句唯一的触发词，省略时按句首。可选的 `caption` 是屏幕字幕，例如将口播“三十秒”显示为“30 秒”。把专业术语、数字和缩写的读法写在台词里，别让合成器念出镜头指令。

同一章尽量一次合成，章节过长时沿语义停顿分段。多段按每段实际时长和段间静音累计偏移，合并后再变速。音色一致性需要听辨，只有文字描述无法保证跨次合成完全相同。

## 有声示例

在允许制作的环境中，将 Skill 目录记为 `SKILL_DIR`，下面示范在全新的工程副本里操作。需要 Python 3.9+、Node.js、FFmpeg、ffprobe 和合适的中文字体。先按[制作指南](production.md)核对画幅与字体。

```sh
mkdir demo
cp -R "$SKILL_DIR/assets/starter/." demo/
cd demo
npm install
python3 "$SKILL_DIR/scripts/narration.py" synthesize narration.json take-01
python3 "$SKILL_DIR/scripts/narration.py" align narration.json take-01
NARRATION_DIR=take-01 SAVE=demo-v1.mp4 npm run wide
```

`synthesize` 会调用收费服务，读取安全注入的 `ARK_API_KEY` 或在交互终端隐藏输入。仅对未使用的目录生成音频。服务返回的下载链接有时效，工具会立即下载，不保存带签名的链接。可通过 `--direction` 指定语气和说话方式。若用户指定独立音色 ID，请按该服务实际支持的参数接入，别把文字描述当作音色绑定。

`align` 只读本地的 `narration.wav` 和 `source.jsonl`。每行需要 `{"char":"目标","start":0.8,"end":1.2}` 这样的记录，单位为秒。重新对齐会更新同目录的 `captions.srt` 和 `timeline.json`，要保留旧时间轴时先复制到新目录。对齐失败时停止导出，核对漏字、重复、单位和英文读音。工具忽略空白及普通标点，符号表达式、缩写和多音字仍需听辨。

## 接入自己的镜头

`timeline.json` 中的 `cues` 记录每个触发词开始的秒数，`captions` 记录每条字幕的起止时间和文本。示例里 `open` 展开色卡、`reveal` 显出点位、`travel` 移动圆点、`result` 画出方向。换题材时同步替换这些名字、顺序检查和 `scene()`，把字幕渲染保留在图形之后。

例如，旁白读到“常量名”时在原地换值，读到“查定义”才展开第二条路径。两个词分属两条字幕时分别取 `cues.constant` 和 `cues.lookup`。动作结束后先让观众看清落点，再转入下一步。不要让整张图随字幕一起切换。

`align --speed 1.08` 会把原时码除以 1.08。模板用同一倍率处理音频，片尾留 1.5 秒，不再二次变速。变速或重新剪辑后核对首句、中段、最后一句和关键术语，确认没有提前揭示答案、逐渐失步或截断片尾。更换音轨后重新对齐。

```sh
ffprobe -v error -show_entries stream=codec_type,codec_name,duration,width,height,r_frame_rate -of compact demo-v1.mp4
```

分别检查画面、听感和字幕。交付时说明所用服务和仍未核实的部分。视频可附独立 SRT，工程只打包获准共享的素材。原始音频、带签名链接和鉴权数据不随 Skill 上传。
