# AI 导演 · ai-director

把中文短剧写成能拍的分镜，再按实际模型入口整理提示词。适用于 Codex、Antigravity 和支持 `SKILL.md` 的助手。可以独立使用，也可以接续 `super-ai-scriptwriter` 的定稿。

> 唐姐把亮着的手机推过去。“师傅，能把我手机修坏吗？”
>
> 师傅看了一眼钟。“坏到几点？”

[看完 96 秒原创短剧《坏到几点》](examples/repair.md) · [看一段 1941 字符的完整导演稿](references/long.md) · [对照 21 个模型入口](references/models.md) · [查看 17 个 GitHub 仓库的参考案例](references/cases.md)

## 从 15 秒样片开始

**“坏到几点？”这句晚了约 1.6 秒才开口，镜头却只晚切了 0.21 秒。** 师傅问完，唐姐能在同一镜头里反应的时间从计划的 1.1 秒缩到约 0.31 秒。一次真实文生视频把这两种偏差区分开了。

[四镜五句的实测对照](examples/repair-15.md) · [复制下一版提示词](examples/repair-15.md#下一版执行稿) · [用自己的剧本练习](references/execution.md)

以下三条离线命令分别查看新版导演稿、输出可粘贴的五段式执行稿、复算旧片的实测偏差。模型、秒数、画幅另列。需要本地 JSON 清单时，将 `--execution` 换成 `--execution-json`。

```sh
python3 scripts/export.py examples/repair-15.json
python3 scripts/export.py examples/repair-15.json --profile seedance-2.5 --execution
python3 scripts/compare.py examples/repair-15-v1.json examples/repair-15-observed.json
```

这是独立开场。下方 96 秒整集沿用另一套节奏。复盘从人工标记计算，不会自动观看视频，也不会请求生成。

## 一句台词能不能拍得完

《坏到几点》第 18 镜只有 5 秒。唐姐用自己的黑手机打给下属，桌上的橙手机响了。师傅当面接通，说“她手机坏了。”

|镜内时间|要拍到的事|
|---|---|
|0–2 秒|重拨、亮屏、铃响、接通。两机同框|
|2–3.7 秒|师傅望着唐姐，对橙机说完整句|
|3.7–5 秒|她收起笑，继续看着他。最后 0.6 秒用拇指挂断|

反应与挂断可重叠，听懂之前不能先变脸。检查器能核对填入的先后关系和时长。演员是否说得自然、观众是否听懂，要试读和看片。

## 三种直接用法

- **分镜**　`$ai-director 把下面一场戏拆为 24 秒。对白不改，写出镜头何时开始动、在哪里停，逐镜计算动作和反应时间。`
- **锐评与修改**　`$ai-director 找出这场喜剧最难看懂的一拍，解释缺了什么画面，保留原笑点改一版。先给文字稿。`
- **换模型**　`$ai-director 用这份分镜分别写方舟 Seedance 2.0 和 2.5 的输入。台词逐字保留，尽量少生成。把不能兼容的条件挑出来。`

也可以直接用自然语言点名“AI 导演”。要联合创作时先让已安装的超级 AI 编剧写定人物动机、代价和不可改项，再由导演接管分镜。未安装时使用[内置分场卡](references/story.md)。

## 安装

macOS 或 Linux 选择对应客户端的目录执行一条。先检查是否有同名定制版，已有跨客户端映射时只安装一次。

```sh
# Codex
git clone https://github.com/wangjianyiuzi-collab/ai-director.git ~/.agents/skills/ai-director

# Antigravity
git clone https://github.com/wangjianyiuzi-collab/ai-director.git ~/.gemini/antigravity/skills/ai-director
```

若客户端使用其他目录，将整个仓库放在其技能目录下的 `ai-director/`，保证下一级直接可见 `SKILL.md`。新开会话后在技能列表确认。更新时在安装目录执行 `git pull --ff-only`。也可只阅读示例，无需安装。

## 同一份剧本换入口会怎样

下表是保留[《袖口》](references/example.md)六个 4 秒镜头的离线排段。数字只统计计划生成次数，未计算重试与费用。适用条件和官方链接见[模型依据](references/models.md)。另有[两份剧本的 42 组离线结果](tests/scenarios.md#两份样例的离线结果)。

|指定入口|结果|不同之处|
|---|---|---|
|方舟 Seedance 2.5 新生成|1 × 24 秒|按段内时间写，保留对白|
|方舟 Seedance 2.0 新生成|2 × 12 秒|按镜头先后写，每段交代起幅|
|万相 3.0 带 6 秒与 4 秒视频参考|2 × 12 秒|单次输出剩余上限 20 秒|
|Google Cloud Veo 3.1 参考图|3 × 8 秒|英文画面稿，中文对白另列|
|Runway 接入的可灵 3.0 Standard 自定义分镜|2 × 12 秒|输出两组 `providerSettings`，各含三镜|
|海螺 2.3 图生 1080P|原剪点无解|第一个 6 秒落在镜头中间。允许改剪点才用[八镜方案](references/models.md)|

### 复现

进入仓库根目录。下面只使用 Python 3.9+ 标准库，不需要密钥，不生成视频或音频。

```sh
python3 scripts/audit.py examples/repair.json
python3 scripts/plan.py references/example.json --profile wan-3.0-ref-video --input-video-seconds 6 4
python3 scripts/export.py examples/repair.json --profile seedance-2.5 --part 3
python3 scripts/export.py examples/repair.json --audio
```

第一条应得到 96 秒、24 镜、19 句对白估时。第二条给出两次各 12 秒。第三条只导出揭晓两部手机关系的段落。去掉 `--profile seedance-2.5` 可以查看同段的机位、镜内时间和声画交接。已有项目可从[时间线样本](references/example.json)和[字段说明](references/check.md)开始。每个动作和短句由作者或助手写入，脚本负责核对与排版，不能从空时间表猜出表演。

## 按问题阅读

|遇到的问题|方法与实例|
|---|---|
|剧情没内容，反转靠解释|[七条硬规则与任务入口](SKILL.md) · [人物选择和反转](references/story.md)|
|镜头炫，观众却看不清|[场面调度](references/direction.md) · [40 种运镜及替代方案](references/camera.md) · [焦点、声音与光线](references/look.md)|
|人物像赶台词，笑点不落地|[喜剧、群戏与动物表演](references/performance.md) · [剪辑和时间算例](references/editing.md)|
|模型换了，提示词也要改|[同一镜的三种写法](references/prompt.md) · [制片与返工](references/production.md)|
|要验证自己的改动|[创作复测题和测试命令](tests/scenarios.md) · [试播与成本记录](references/review.md)|

公开版包含原创练习、通用方法和一条 15 秒样片的脱敏实测数据。个人笔记、原视频、外部编剧代码和模型权重未随仓库分发。样片的生成记录与人工测量只适用于对应版本。下一版稿和 96 秒整集未做整套生成验证。API、产品界面与地区权限可能变化，提交前核对当前入口。

[MIT License](LICENSE)
