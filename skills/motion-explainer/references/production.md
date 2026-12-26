# Canvas 二维动画制作与导出

以下仅描述使用内置 Canvas 示例工程时的操作。适合精确控制二维几何、字幕和逐帧轨迹，所有画幅、字体和导出参数均可调整。

## 从素材到分镜

把起步工程复制到新的工作目录，所有改动留在副本。在允许渲染的环境中使用 Node.js 24、FFmpeg、ffprobe 和 npm。模板依赖 @napi-rs/canvas 1.2.0。中文字体优先冬青黑体简体中文，英文和代码分别使用 Helvetica Neue、Menlo。换系统时调整 film.cjs 的 type、sans、mono，并查看中文与标点。

先定位原片时码。抽取连续画面观察动作前后，特别留意摇杆接触、角色开始移动、受阻和结算之间的间隔。下面的命令从原视频截取 12 秒，按每秒两张排列。

```sh
ffmpeg -ss 00:00:30 -i input.mp4 -t 12 -vf "fps=2,scale=160:-2,tile=8x3:padding=4" -frames:v 1 overview.jpg
```

把分镜落到一张工作表里。对没有实录的原理片，把最后一列换成数据或设计依据。

| 成片秒数 | 观众要看懂的事 | 主体从哪里变到哪里 | 一句字幕 | 素材时码与性质 |
| --- | --- | --- | --- | --- |
| 26–29 | 颜色如何用于定位 | 绿点分成三角与椭圆，显露同位置的手机画面 | 先找脚下的绿圈，找不到就看头顶的三角。 | 录屏静帧加示意遮罩 |
| 37–41 | 为什么向右推 | 扇面展开，右上箭头带动摇杆 | 右上方有空当，摇杆往那边推。 | 方向示意，回放另用实录 |

## 改起步工程

assets/starter/film.cjs 内含 12 秒原创示例，不依赖外部图片。默认演示如何从颜色定位到前后帧位移。先修改 TITLE、D、blurWindows 和 scene，新增镜头可以拆成以秒为参数的函数。保留通用绘图和编码部分。

- 坐标原点在画布中心。横版可用范围是左右各 960、上下各 540。方版因整体放大 1.07，可用范围约为左右和上下各 673。给边缘留余量。16∶9 里的左右两个主体到了竖屏可改为上下出现。
- q(a,b) 在 a 到 b 秒从 0 平滑变为 1，速度和加速度在两端归零。用同一个进度驱动位置、圆角和大小，例如 `mix(42,260,q(2,2.9))`。spring 用于按键落下或车票盖章。真实轨迹不加弹簧。
- layer 管位移、缩放、旋转，op 管透明度，clip 管遮罩。用 dot、card、phone 作起点。保持对象身份的最简单办法是在整段里只画一次主体，把它的位置随时间改变。
- 示例用固定随机种子生成背景颗粒，避免画面闪烁。阴影和高光尽可能预绘成纹理。快速移动的图形在 blurWindows 内每帧取 3 个时间样本，采样窗口参数为 0.60 帧。字幕和录屏保持清楚，出现拖影就缩短区间。
- scene 只根据时间和已加载的数据画图。不能每调用一次就把位置加一，否则抽帧预览与正式导出会不同。所有异步读取放在 prepare，绘制时不请求网络或临时读取文件。

## 接入录屏和轨迹

示例从原片 32.45 秒起取 7 秒。先确认裁剪区域有完整控件和反馈。此处用等比缩放和补边适配模板手机的 540 × 984 内容区，素材已有恰当裁剪时去掉补边。录屏的帧率和成片的帧率可以不同。

```sh
mkdir -p frames
ffmpeg -ss 32.45 -i input.mp4 -t 7 -an -vf "fps=30,scale=540:984:force_original_aspect_ratio=decrease,pad=540:984:(ow-iw)/2:(oh-ih)/2" -q:v 2 -start_number 0 frames/%05d.jpg
```

下例把这 7 秒放在成片第 2 至 9 秒。按实际导出的末帧编号调整 last，替换模板里的 prepare 和 scene，不要同时留下两套同名函数。

```js
let loaded = -1
const first = 2, last = 209
async function prepare(seconds) {
  const index = cl(Math.floor((seconds - first) * 30), 0, last)
  if (index === loaded) return
  frame = await loadImage('frames/' + String(index).padStart(5, '0') + '.jpg')
  loaded = index
}
function scene() {
  phone(frame, .79, 0, -42)
  caption('真机回放', 430, first, first + 7)
}
```

上述例子在片段外停留首尾帧。成片按需要衔接前后镜头。回放速度改变时，让取帧和标注共用同一个时间函数。多段变速用数组保存“成片秒数、录屏秒数”并在相邻点之间插值。60 fps 输出只代表动画时间轴，不能据此声称手机或模型每秒处理 60 帧。

轨迹叠加要先统一坐标。若跟踪点来自原片，减去裁剪左上角，乘以缩放系数，加上补边偏移，再减去手机内容中心 (270,492)，在 phone 的回调里画标记。若已经在提取后的帧上测量，只需减中心。先用 3 个相隔较远的时刻对齐手指、控件和画面反馈，再做平滑。遮挡时短暂隐藏不可靠的点。光流补帧可能扭曲文字与细小目标，应以原帧核对结果。

## 预览和交付

在工程副本内执行。先看静帧再渲染。示例使用自己的输出名，保留此前的交付版本。

```sh
npm install
npm run proof
node film.cjs --square --proof 0 2.7 4.5 6 7.4 9.5 11.8
SAVE=wide-v1.mp4 npm run wide
SAVE=square-v1.mp4 npm run square
ffprobe -v error -show_entries stream=codec_type,width,height,r_frame_rate,nb_frames:format=duration:format_tags=title -of compact wide-v1.mp4
ffmpeg -i wide-v1.mp4 -vf "fps=1,scale=360:-2,tile=4x3:padding=3" -frames:v 1 review.jpg
```

最后一条适配 12 秒片长。长片可用每两秒一张的 fps=1/2，调整行列容纳整段。关键转场另取前、中、后三帧，正常速度看一遍字幕是否读得完。

无声版预期只有视频流。按实际目标核对时长、总帧数与比例。打包时只放可编辑文件、依赖清单、必要素材和轨迹，保持相对路径，排除 node_modules、缓存、令牌、内部接口响应和无关录屏。

## 带旁白的工程

上面的固定时长、预览时刻和单视频流预期适用于无声模式。设置 `NARRATION_DIR` 后，模板从该目录加载 `timeline.json` 和 `narration.wav`，使用实际音频时长和词级触发点，关闭示例中固定时间的运动模糊。预览时按动作时码选取静帧，在同一个命令里传入该目录。具体步骤见[配音与字幕同步](narration.md)。
