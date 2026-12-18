# AI 导演 · ai-director

把中文短剧从一句梗概或定稿推进到可拍分镜、视频生成提示词和逐镜验收。适合 Codex、Antigravity 及能加载 `SKILL.md` 的助手。可独立使用，也能与 `super-ai-scriptwriter` 交接。

**先看《袖口》 · [完整提示词](references/long.md) / [精简对照](references/example.md) / [时间预算](references/example.json)**

女儿偷偷改父亲的西装。最后四秒，折袖用一秒，帘后一句话用两秒，剩一秒给两人回头。针没有落下，下一镜就从这里接。

## 按问题查方法

|遇到的问题|可以直接用的资料|
|---|---|
|镜头写得很炫，观众看不清动作|[40 种运镜与失败替代拍法](references/camera.md) · [机位、灯光与声音](references/look.md)|
|演员像在赶台词，笑点被剪没了|[微表演、群戏与喜剧](references/performance.md) · [八种剪法和时间算例](references/editing.md)|
|不同平台对同一句提示词反应不同|[输入方式对照与返工](references/production.md) · [提示词改写](references/prompt.md)|
|想减少生成次数又不能截断动作|[离线分段规划](references/check.md) · [样片复盘与成本表](references/review.md)|

## 安装

以下命令适用于 macOS 或 Linux。选择对应客户端的目录，已安装同名技能时先检查旧版本，避免覆盖项目定制。

```sh
# Codex
git clone https://github.com/wangjianyiuzi-collab/ai-director.git ~/.agents/skills/ai-director

# Antigravity
git clone https://github.com/wangjianyiuzi-collab/ai-director.git ~/.gemini/antigravity/skills/ai-director
```

若客户端使用其他技能目录，将仓库根目录作为一个名为 ai-director 的子目录放入，确保其下直接包含 SKILL.md。已有共享目录映射时只装一次。新开会话后在技能列表确认。更新时在安装目录执行 `git pull --ff-only`。

## 三种用法

**定稿转分镜**　`$ai-director 把下面一场戏拆成24秒分镜。台词不动，标出谁先发现异常、切在哪个动作、哪里留出反应时间。`

**联合创作**　`/ai-director /super-ai-scriptwriter 一位裁缝发现客人穿错了西装。写一场戏，再交给导演输出逐镜提示词。` 需要另装同名编剧技能。未安装时可只调用导演，使用内置[分场卡](references/story.md)。

**诊断**　`只用 AI 导演检查这份时间线，按原速找出最赶的镜头，列出可以并行和必须串行的动作。先别改稿。`

## 离线检查

进入仓库根目录。检查器仅使用 Python 3.9+ 标准库，无需 API 密钥。阅读和编写分镜不依赖 Python。

```sh
python3 scripts/audit.py references/example.json
python3 scripts/plan.py references/example.json --seconds 8 10
python3 tests/verify.py
python3 tests/test_director.py
```

样例应得到 24 秒、6 镜、零硬冲突，并保留整集待核提醒。复制 JSON，按[字段说明](references/check.md)替换自己的数据。也可执行 `python3 scripts/audit.py - < plan.json`。退出码 0 仍需看 review，1 表示检出冲突，2 表示输入错误。第一套测试包含片段、模拟整集和 17 个反例。第二套测试核对长短稿、资源引用、边界约束和最少分段。分段示例把 24 秒排为三次 8 秒，输出累计切点 [8,16,24]。

## 工作流

|阶段|参考|交付|
|---|---|---|
|剧情与交接|[七条硬规则](SKILL.md) · [分场卡](references/story.md)|不可改项、动机、代价、未解问题|
|导演调度|[分镜方法](references/direction.md)|空间方位、视线、动作、反应与切点|
|生成准备|[提示词写法](references/prompt.md)|分段正文、参考素材分工、声音与接续|
|验收|[检查器](scripts/audit.py) · [复盘](references/review.md)|时间冲突、连戏风险、重做范围|

仓库包含通用方法与原创练习，未打包私人知识库、外部编剧代码或生成模型。检查器只分析填入的时间与状态，无法自动判断成片质量或预测传播效果。素材绑定、生成与发布由用户在相应平台完成。

[MIT License](LICENSE)
