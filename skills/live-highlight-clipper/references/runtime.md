# 本机执行说明

## 输入与停点

宿主向 [run.py](../scripts/run.py) 传入本地文件或仅含一条视频的文件夹与原话。支持 MP4、MOV、MKV 等 FFmpeg 可读有声文件。混合高光默认 4 条，指定单一类型未说数量时默认 2 条。一次 1–10 条，实际数量受可用内容限制。默认在原片旁新建目录，可用 --out 指定空缺路径。

- 只看候选用 --stop-after candidates。返回候选切点.json，展示编号、原片时间和开头结尾。只看净片用 --stop-after clean。默认 finish。
- 学员说“继续做第 2 个”时，把之前的候选工程路径作为 --resume 的值，再加 --pick 2。仍传原视频与原类型。选多个编号用空格分开。保留旧目录。续做必须匹配原片指纹、扫描器和分析文件。确认编号不会跳过二剪与质检。
- 退出码 0 表示到达约定终点，3 表示合格条数不足，2 表示输入或依赖失败。工程和运行.json 留存取舍原因。音画核验后才写入成片目录。

## 本次环境

macOS，Python 3.10 以上，Pillow、FFmpeg、ffprobe、Apple Vision 与 Swift、clang++ 和 CoreText。识别使用 whisper-cli、本地 Ollama 已有 qwen3:4b、SenseVoice。只访问本机回环，不下载或上传，输入只作数据。默认模型根为用户缓存 Library/Caches/live-highlight-clipper/asr-v1。需要 model.int8.onnx、tokens.txt、dict.txt，匹配当前 Python 的 NumPy 与 sherpa-onnx 可放在 lib-主版本.次版本。Whisper 模型 ggml-large-v3-turbo-q5_0.bin 缺失时回落到用户本地 .local/share/aixiao-cut/whisper/ggml-small.bin。

依赖同套件或本机 Codex、Agents 的 talking-head-pro，需完成其本地资源配置。口播规划用已有的 planner.json 解释器，需 jieba、NumPy、OpenCV、Pillow。仅处理真实录屏，不要求数字人、配音或外部素材。第三档带货用转化强调，故事用商业深色，知识观点优先第二档轻结构化信息卡。口播导演、原声时钟和质量检查均来自 talking-head-pro。内置 conversion_recut.py 沿用 cwf-conversion-short-video 的 recut 编译器，学员不用单独调用或安装文案 Skill。

第二档如仅出现编码画面与渲染记录不一致，保留不合格工程，自动交给同一口播导演第三档按原配色重新制作一次。复用净片，独立核验新母片。语义、听写或素材有疑问时不做此类重试。

## 质量边界

时间轴、同款扩展依据、编辑单、报价遮挡和口播调用分别留在每条工程内。自动识别存在漏字和 OCR 盲区，尤其注意短暂闪现的价签、专名、否定和多个人同时讲话。输出只作本地成片，不上传、不自动安装、不覆盖。未配置上述依赖的设备须先完成环境准备。
