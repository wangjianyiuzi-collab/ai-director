# 从导演稿到模型输入

**核对日期 2026-12-18**。下列依据是具体产品或接口的公开文档。没有调用收费生成服务。预设名称是本仓库的本地选项，不能当作厂商的模型 ID。以提交时账户、地区、任务类型与对应文档为准。更新预设时同时复测 [脚本](../scripts/profiles.py) 和 [边界用例](../tests/test_profiles.py)。

## 先选入口

1. 先写交付给人的导演稿。它保留全片时间、逐镜预算、动机、连续性和原台词。以用户给定的时长与字数为准。
2. 确认是画布、网页还是 API，明确版本、生成模式、分辨率和参考媒体。**只知道 LibTV 时不能推断底层模型。** [LibTV 团队的公开技能](https://github.com/libtv-labs/libtv-skills/blob/c609246c1eca69f6bc129bcbb5d64c36734e4a4a/skills/libtv-skill/SKILL.md)描述会话入口。它无法证明某个画布节点支持哪些时长或模板。保留用户的全局编号，按实际节点检查素材连接。
3. 模型稿只留本次需要的主体、动作、机位、声音和接续。下表每行限定适用任务。预设按公开时长取值做排段，在支持的情况下检查字符数和部分素材上限。没有勾选项时也能使用通用稿。不可据此宣称请求一定成功或画面能精确卡点。
4. 用 `plan.py` 看可行分段，`export.py` 看实际提示词，`audit.py` 校验已有剪点。传入 `--profile` 后按具体时长档位规划。未注明收录的语言、地区、画质、声音、额度、模型停用情况需在提交时复核。

## 21 个离线预设

下表全部使用秒。区间取整数，逗号分隔的数字只取所列档位。「画面稿」保留说话的可见动作，完整台词单独运行 `--audio` 取出。这个选择用于保护原词和时间，不代表模型没有声音功能。

|本地选项|适用条件和时长|投喂方式与证据|
|---|---|---|
|`seedance-2.0`|方舟新生成 4–15|按顺序说清事件，先后比强塞秒表更重要。[2.0 指南](https://docs.volcengine.com/docs/ark/seedance-2-0-prompt-guide?lang=zh) · [参数](https://docs.volcengine.com/docs/ark/create-video-generation-task-api?lang=zh)|
|`seedance-2.5`、`seedance-2.5-flash`|方舟新生成 4–30，不含编辑或延长|交代素材角色、场景和镜头变化。可按顺序或时间组织。本库用段内时间。[2.5 指南](https://docs.volcengine.com/docs/ark/seedance-2-5-prompt-guide?lang=zh) · [参数](https://docs.volcengine.com/docs/ark/create-video-generation-task-api?lang=zh)|
|`wan-2.7-t2v`|百炼 wan2.7-t2v 文生 2–15，正文最多 5000 字符|用自然语言描述单镜或多镜，勿沿用旧版 shot_type。[API](https://help.aliyun.com/zh/model-studio/text-to-video-api-reference) · [写法](https://help.aliyun.com/zh/model-studio/text-to-video-prompt)|
|`wan-3.0`、`wan-3.0-ref-video`|百炼 wan3.0-video 新生成。无视频 2–30，有视频见下文。正文最多 20000 字符|总体描述后标序号与连续的段内时段。各类素材按类型分别计序。[API](https://help.aliyun.com/zh/model-studio/wan3-video-generation-api-reference) · [分镜示例](https://help.aliyun.com/zh/model-studio/wan3-video-generation-prompt-guide)|
|`veo-3.1`、`veo-3.1-ref`|Google Cloud veo-3.1-generate-001 的 720p 常规文生选 4,6,8。资产参考图模式仅 8|输出英文画面稿。参考图与第一帧分开，声音另对照。不要套用已停用的 Gemini API 预览 ID。[规格](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate) · [入口说明](https://ai.google.dev/gemini-api/docs/video)|
|`omni-1.2`、`omni-1.2-frames`|Google Cloud gemini-omni-1.2-flash 常规文生 3–15，首尾帧 3–10|先定主体和场景关系，再写变化与落点。预览、延长与普通生成分开。[模型卡](https://docs.cloud.google.com/gemini/platform/models/gemini/omni-1-2-flash) · [文生参数](https://docs.cloud.google.com/gemini/platform/models/video/generate-videos-from-text)|
|`gen4.5-t2v`、`gen4.5-i2v`|Runway Gen-4.5 文生或图生 2–10，1000 个 UTF-16 码元|文生描述环境与运动，图生以运动为主。导出画面稿。[产品说明](https://help.runwayml.com/hc/en-us/articles/46974685288467-Creating-with-Gen-4-5) · [图生指南](https://help.runwayml.com/hc/en-us/articles/48324313115155-Image-to-Video-Prompting-Guide) · [SDK 计量口径](https://github.com/runwayml/sdk-python/blob/e686bd7c1f186ee03704e010e522f3b5ef3a8edb/src/runwayml/types/text_to_video_create_params.py#L104-L120)|
|`runway-kling3.0-multi`|Runway 文生 kling3.0_standard 自定义分镜，合计 3–15，每镜整数秒，最多 6 镜|导出 providerSettings 片段，每镜 prompt 3–512 字符。只适用于 customize。[参数](https://docs.dev.runwayml.com/assets/inputs/) · [SDK](https://github.com/runwayml/sdk-python/blob/e686bd7c1f186ee03704e010e522f3b5ef3a8edb/src/runwayml/types/text_to_video_create_params.py#L538-L588)|
|`runway-kling4.0-t2v`、`runway-kling4.0-flash-t2v`|Runway 文生 kling_4 为 3–30，kling_4_flash 为 3–20|仅核输出秒数，用时间段描述镜头。未核混合语言计量、画幅和参考素材。不可套到原厂网页、视频编辑或 LibTV。[参数](https://docs.dev.runwayml.com/assets/inputs/) · [4.0 字段](https://github.com/runwayml/sdk-python/blob/e686bd7c1f186ee03704e010e522f3b5ef3a8edb/src/runwayml/types/text_to_video_create_params.py#L1534-L1541) · [Flash 字段](https://github.com/runwayml/sdk-python/blob/e686bd7c1f186ee03704e010e522f3b5ef3a8edb/src/runwayml/types/text_to_video_create_params.py#L1634-L1642)|
|`hailuo-2.3-768p`、`hailuo-2.3-1080p`|MiniMax-Hailuo-2.3 图生，768P 选 6,10，1080P 只选 6，2000 字符|画面稿。运镜可用自然语言或厂商指令。一个方括号内为同时动作，顺序动作分开写。[图生 API](https://platform.minimax.io/docs/api-reference/video-generation-i2v)|
|`viduq3-turbo-i2v`、`viduq3-turbo-ref`|Vidu Q3 Turbo 单首帧 1–16，参考生 3–16。前者 20000 字符，后者 5000|图生导出画面稿。参考生按已建立的主体名绑定。使用自写提示时注意推荐提示开关。即使入口允许 1 秒，短剧单镜仍须 2–5 秒。[首帧参数](https://platform.vidu.com/docs/api-reference/video-models/vidu-q3/image-to-video) · [参考参数](https://platform.vidu.com/docs/api-reference/video-models/vidu-q3/reference-to-video)|
|`ltx-2.5-fast-1080p24`、`ltx-2.5-pro-1080p24`|LTX-2.5 文生或图生，1080p 24 fps。Fast 为 6 到 20 的偶数，Pro 为 6,8,10|自然段写动作，用切镜词标出转场和声音延续。更换帧率须重查。音频驱动不适用本表。[档位](https://docs.ltx.io/models/ltx-2-5) · [创作指南](https://docs.ltx.io/api-documentation/implementation-guides/prompting-guide)|

### 特别容易混淆的边界

- **对白格式**。[方舟声音选项](https://docs.volcengine.com/docs/ark/create-video-generation-task-api?lang=zh)建议将台词置于双引号内。[Google 视频写作指南](https://docs.cloud.google.com/gemini/platform/models/video/best-practice?hl=en)建议用说话动作后接冒号，避免引号出现在画面。这里 Omni 以这种方式写对白，Veo 按英文画面稿与中文声音清单分开交付。中文发音效果、声画同步均待实测。
- **可灵**。上述三项仅限 Runway。3.0 多镜的单镜 `duration` 是整数，哪怕合计 12 秒，其中一镜为 3.5 秒也不能按该结构交付。4.0 与 Flash 都不套用 3.0 的分镜字段。[接入文档](https://docs.dev.runwayml.com/assets/inputs/)也列出 4.5 的自动时长。固定时长项目不采用自动识别。
- **Vidu**。Q3 Turbo 参考生视频的[同一页](https://platform.vidu.com/docs/api-reference/video-models/vidu-q3/reference-to-video)里，分辨率说明提到 1–16 秒，`duration` 字段则明确列出 3–16。按后者保守排段。

- **Seedance**。[方舟接口](https://docs.volcengine.com/docs/ark/create-video-generation-task-api?lang=zh)对中文约 500 字给的是建议。本工具按中文正文总字符做保守提醒，绝不截断。全模态参考的图片、视频、音频数量上限依次为 2.0 的 9/3/3、2.5 的 30/10/10、2.5 Flash 的 10/5/5。2.0 不能只给音频。21 张项目图放在素材库中，不等于 21 张都要绑定在一次生成里。2.5 编辑任务按原视频处理，不可指定固定输出秒数。接口返回的整数时长可能省略不足一秒部分，验片需看真实文件。
- **万相 3.0**。[视频输入](https://help.aliyun.com/zh/model-studio/wan3-video-generation-api-reference)最多 5 段，单段 1–15 秒，合计最多 15 秒。输入视频合计加本次输出不能超过 30 秒。例如同一请求送入 6 秒与 4 秒参考片，留给输出的上限是 20 秒。不同请求引用的输入不同要分开核。图片、视频、音频分开按上传顺序排列，实际用图1、视频1、音频1等对应指代。导出时按明确填写的 [bindings](check.md) 映射，不能只凭画布编号推断。带视频时工具的 2 秒下限来自本项目单镜规则，官方给出的是合计上限。
- **锁定台词**。输出文字不等于音轨。用 `--audio` 对照原词。若中文台词不能稳定保留，推荐画面与录音分轨，并在交付时注明。生成脚本不发送文件或调用付费服务。

## 只作写法参考的入口

- [可灵 3.0](https://ir.kuaishou.com/zh-hans/news-releases/news-release-details/keling30xiliemoxingquanmianshangxian/) 与 [可灵 4.0](https://ir.kuaishou.com/zh-hans/news-releases/news-release-details/kelingaixinyidaimoxingklin1g-40zhengshishangxian/) 的快手发布说明分别提及最长 15 秒、30 秒。3.0 Omni 可按镜头设计，4.0 涉及多关键帧。未核到各入口的完整档位表，不能把公布上限推成任选整数秒。先读用户实际界面，再用 `--lengths` 或 `--seconds`。
- [Pikaframes](https://pika.art/apps/pikaframes) 先排列 2–5 张关键帧，再描述相邻两帧之间如何改变。时长由各次过渡组成。两张图的特殊档位不能直接外推到五张图。
- [Luma Agents](https://docs.agents.lumalabs.ai/agents/generations/) 区分关键帧位置和参考图用途。按新入口示例准备数据，避免照抄旧 Ray 2 字段。
- [Grok Imagine](https://docs.x.ai/developers/model-capabilities/video/generation) 区分文本生成、参考生成和编辑。编辑时沿用源时长，不按文生参数自由指定。
- [混元开源模型手册](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5/blob/main/assets/HunyuanVideo_1_5_Prompt_Handbook_EN.md) 用主体与环境相对运动说明速度。开源推理脚本的帧数建议不能替代云服务限额。
- [Sora 2 写作示例](https://developers.openai.com/cookbook/examples/sora/sora2_prompting_guide/) 仅用于研究视听表达。按 [OpenAI 弃用表](https://developers.openai.com/api/docs/deprecations) 不提供这些已停用 API 的排段预设。

## 同一场戏怎么改

以《袖口》镜 5 和镜 6 为例。下列只展示一处取舍，平台上传素材时再核对正式语法。

**方舟 2.0，多镜按顺序写**　镜头一，桌面特写，裁缝把合拢的剪刀推开，拿起穿好线的针。镜头二，回两人中景，帘后男人带笑说“谁说我答应借了？”尾字一落，两人同时转头，针停在布上方。

**万相 3.0，按段内时间写**　镜头一 [0–4 秒] 木台上剪刀擦桌滑开，焦点跟到白线。镜头二 [4–8 秒] 袖口已经折起。帘后传来“谁说我答应借了？”说完才有帘环轻响，视线转向帘子。

**Runway 图生，已有剪刀特写首帧**　手腕向右带开合拢的剪刀。手指从浅盘里捏起针，白线沿盘沿滑过。摄影机不动，焦点从刀背移向白线。这里仅生成第一个镜头，反应用下一条素材拍。

**Veo 参考图，英文画面稿**　Close on the tailor sliding the closed shears away. He lifts a threaded needle. Cut to a two-shot with the curtain between their faces. Both look toward the curtain together. The needle stops just short of the cuff. 中文画外音独立配入，不凭提示词承诺口型。

**海螺 1080P，保留 24 秒又不截断镜头**　原版六个 4 秒镜头与 6 秒档位无法整除对齐。若镜数可调，把镜 2 和镜 5 各拆为两个 2 秒镜头。镜 2 在提问中途切至裁缝，原声跨切只读一次。镜 5 在推完剪刀后切至拿针特写。成片镜长依次为 4、2、2、4、4、2、2、4。四次生成各 6 秒，另配贯穿前两段的提问声轨。原稿锁定六镜或禁止跨段对白时保留无解提示。
