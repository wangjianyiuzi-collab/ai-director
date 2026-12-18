# 时间、连戏与生成检查

要按镜内动作导出多镜提示词，见[执行稿字段与命令](execution.md)。对白可以设 `hold` 保护句后同镜留白。成片对照用[实测标记](review.md)，提交稿与复测稿分别登记。

兼容旧式标题 `【镜01｜本段00–04秒／全片00:30–00:34｜侧面近景】`。局部稿开头写了 `全片00:30至00:54` 时按这个区间校验，显式指定的 offset 与 duration 必须和它一致。截取时保留标题里的机位说明。没有总区间时仍按 offset 计算，默认从零开始。

在技能根目录运行，Python 3.9+ 标准库即可。以 `-` 替代路径可以读取标准输入。脚本只读本地数据，不修改输入，不访问平台。先用[片段](example.json)或[完整一集](../examples/repair.json)作副本，把内容换成自己的。

## 先选任务

|要做什么|命令|得到什么|
|---|---|---|
|查现有计划|`python3 scripts/audit.py examples/repair.json`|原稿秒数、镜数、对白估时与实测条数、错误和待复核项|
|检查指定入口能否沿用原来的剪点|`python3 scripts/audit.py references/example.json --profile veo-3.1-ref`|此例原来是 24 秒一段，预期报错。不会帮你换剪点|
|只重排生成边界|`python3 scripts/plan.py references/example.json --profile veo-3.1-ref`|3 次，每次 8 秒，累计段尾为 8、16、24|
|给人看的逐镜稿|`python3 scripts/export.py examples/repair.json --part 3`|第 3 段，含机位、画面、声音、双时间码和起止状态|
|模型稿|`python3 scripts/export.py examples/repair.json --profile seedance-2.0 --part 6`|按该预设重新分段，单取第 6 段。改用 2.5 时相同反转在第 3 段|
|取对白、语气与同期声|`python3 scripts/export.py examples/repair.json --audio`|独立的全片声音清单，保留原始时钟。不会生成音频|

退出码 0 表示未检出硬冲突。仍要读 `review`。检查器以 1 表示硬冲突。2 表示输入不合法或不能按要求规划、导出。导出正文走标准输出，待核提醒走标准错误，便于复制。不要用示例的检查结果替自己的稿子背书。

**只改一场时用原镜号。** 例如下列两条命令都覆盖同一段。第一条先从源稿提取镜 16 到 18，再用另一入口排这 11 秒。第二条先按方舟 2.0 给全片重排，再取其第 6 段的声音清单。

```sh
python3 scripts/export.py examples/repair.json --shots 16 18 --profile runway-kling3.0-multi
python3 scripts/export.py examples/repair.json --audio --profile seedance-2.0 --part 6
```

`--shots` 含首尾，按原镜号取连续镜头。先检查源稿的戏剧、连戏及依赖，再截取。不能在连拍中间进出。只截取时保留范围内的原分段，作为剪辑片段查看，加上模型或时长选项时另排。全片的硬错误仍需先修。可灵多镜只输出分镜字段，多段一次取出是 JSON 数组，指定一段时是单个对象。

## 三个时钟

|字段|计算起点|例子|
|---|---|---|
|`duration`、每镜 `start/end`、整集剧情节点的 `at`|本次提交的第一帧为 0|镜 18 从 67 到 72|
|动作 `at` 和 `seconds`|该镜起点|从镜内 2 秒开口，持续 1.7 秒，对应全片 69–70.7 秒|
|`segments`|本次提交起点，填写累计结束秒数|[24,48,72,96] 代表四段各 24 秒|
|`offset`|本片段在全片的开始时间，缺省为 0|《袖口》从全片 12 秒开始，重排生成段不动此值|

### 焦点放到演员身上

顶层写 `scope` 为 `episode` 或 `excerpt`、正数 `duration` 和非空 `shots`。每镜写 `start`、`end`、`action`、`camera`、`sound`、`in`、`out` 和 `beats`。动作有自己的时长，别只登记台词。

下面是镜 18 的局部摘录。完整镜头还包括接通前的三拍和按断电话，见 [repair.json](../examples/repair.json)。

```json
[
  {
    "id": "s18b4", "at": 2, "seconds": 1.7, "after": ["s18b3"],
    "what": "眼看她，对橙机郑重地说", "uses": ["师傅嘴"],
    "speaker": "师傅", "identity": {"师傅声线": "低缓年长男声"},
    "line": "她手机坏了。", "reaction": "两人对视1.3秒，她收起笑，挂断。"
  },
  {
    "id": "s18b5", "at": 3.7, "seconds": 1.3, "after": ["s18b4"],
    "what": "对视，笑意退掉", "uses": ["唐姐嘴"]
  }
]
```

- `id` 在本文件中唯一。`after` 为必须全部结束才能开始的动作 ID 列表，允许跨镜。听到半句就反应时应标出真实触发点，不要强加整句的结束依赖。
- `uses` 为互斥资源。说话人自动占用其嘴，咀嚼和吹气也应使用同一资源名。眼睛与右手可同时活动，但能否表演仍需排练。时间紧不代表一定说不完，没试读时用 `cps` 每秒 4 字作提醒。只有按真实录音量过才能填 `measured: true`。
- `speaker` 对应 `locks` 中的「角色名声线」，用 `identity` 绑定本次发声。`locks` 也能固定外观。`initial`、每镜 `in/out` 使用同一组扁平键，后续沿用之前的状态。跨镜省略时在后一镜 `bridge` 用同名键解释。不能借过渡改身份。
- `reaction` 用于编排台词后的文字，仍需给反应单列动作和秒数。未申报的动作、角色或因果不会被自动推断。

### 整集证据

`hook` 为含 `at`、`what` 的对象。`emotion` 和 `turn` 为这类对象的数组。用 `beat` 指向对应动作，时间须落在该动作内。检查首尾和相邻事件间距。`wins` 列出每次 `gain`、`cost`、`impact`，可用 `gain_beat`、`cost_beat` 指向证据。没有胜利填空数组。集尾 `cliffhanger` 写未决问题，`cliffhanger_beat` 指向末镜。`deleted` 每项有 `plot` 与 `origin`，来源标明真人或模拟。程序可以消除纯标点差异，无法判断同义改写和是否真删。片段会保留整集待核提醒。

## 排段条件

```sh
python3 scripts/plan.py references/example.json --seconds 8 10
python3 scripts/plan.py references/example.json --lengths 4 6 8
python3 scripts/plan.py references/example.json --profile wan-3.0-ref-video --input-video-seconds 6 4
python3 scripts/export.py references/example.json --profile runway-kling3.0-multi --part 2
```

- `range` 写连续上下限，只有档位就写 `lengths`。无设置的通用排段按 20–30 秒，传入[具体预设](models.md)则用该入口的时长。命令行可覆盖同类设置。给定预设时最终取交集，不能扩大平台范围。只给 `--lengths` 而无预设时，以命令行档位取代旧的连续范围。
- `keep_next: true` 指本镜和下一镜要在同一次生成。必须在本镜后另起一段则写 `cut_after: true`。两者互斥。顶层 `max_shots` 可限制每次生成的镜头数，单镜流程填 1。
- 输出 `calls`、`durations` 与累计 `segments`。只在原有镜尾中找切点，先最少次数，再尽量均分。不含返工、价格、预留帧或语义质量。换剪点后不得复用旧正文中的段内时间。导出时用相同选项自动重排。
- 无解时不改变对白、不取整、不硬切。若用户允许改镜长，先重排动作与声轨，再运行检查。

## 正文和素材

- 完整稿用 `style` 和逐镜结构化字段，也可用像《袖口》一样带标准镜号与双时间码的 `prompt`。自由格式可核字数和引用，不能自动拆镜。标准标题下逐镜比对台词文字及先后，无法核实画面含义。
- 模型稿用 `style_short` 和每镜 `short`，口播从 `beats` 提取，别重复写入画面句。原声缩写可放 `sound_short`。若本镜恰好是段尾，`exit_short` 补充易漂移的结束状态。已有首帧时用 `motion` 写动作，文生画面稿可填 `style_visual`。英文画面稿填 `style_en`、逐镜 `visual_en` 与 `entry_en`。脚本不会自行翻译、缩写或切掉对白。
- `chars: [1900,2000]` 针对原始 `prompt` 去掉首尾空白后的字符数。导出时 `--chars 1900 2000` 检查每一段实际正文，包括段内换行、标点和标题。超范围即报错，不能用填充词凑数。Runway Gen-4.5 的 UTF-16 上限另算。
- `assets` 是项目编号表，例如 `["@图片1","@图片7","@图片21","@视频2","{{Mixed 3}}"]`。`bindings` 是这次生成按实际顺序选用的子集，例如 `["@图片21","@图片1"]`，省略时按全表核对。一次检查共用这份清单。各段使用不同绑定时分开核查。单次绑定表不能凭空出现新素材。
- 导演稿保留项目全局编号。万相 3.0 模型稿如有数字引用，需显式按上传顺序填有类型的 `bindings`。例如先传项目图 21 再传图 1，导出时将它们写成图 1 和图 2，同时列出映射供复核。程序不认识附件内容，Mixed 类型、真实连线、声线及模型设置须在对应界面核对。
