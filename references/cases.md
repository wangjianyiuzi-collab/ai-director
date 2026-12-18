# 从公开项目中选了哪些做法

2026-12-18 按代码和文档逐项对照。下表是 17 个仓库中的 20 处实现、模板或测试，链接固定到当次读取的提交。按是否能改善本项目决定取舍。没有执行第三方工作流、安装其依赖或验证其成片效果。以下均为独立归纳，原项目代码和素材按各自许可使用。

|来源|观察到的设计|本项目的取舍|
|---|---|---|
|[LibTV 会话入口](https://github.com/libtv-labs/libtv-skills/blob/c609246c1eca69f6bc129bcbb5d64c36734e4a4a/skills/libtv-skill/SKILL.md#L22-L39)|会话、素材上传和任务进度各有步骤。|交付提示词时说明引用关系待实际绑定。不能把画布占位写法当成每家 API 的语法。|
|[LibTV 社区节点清单](https://github.com/yanshangcha01/libtv-shortdrama-storyboard/blob/78326bdef885b501a63e520de06fbdd335966ee6/examples/template/nodes_manifest.json#L2-L60)|角色与场景有固定身份，镜头按编号关联。|建立全局素材表，镜头只写用到的编号。保留上传顺序。|
|[DirectorSKILL 分镜表](https://github.com/wuwangzhang1216/DirectorSKILL/blob/c65ae0d14457053efb1e354c7e7f7e120d97fad1/assets/shot-plan-template.md#L5-L30)|每镜有叙事作用、调度起点和落点。|先决定观众必须看到的证据，再选景别。输出时只留拍摄需要的项。|
|[Huobao 分镜拆解](https://github.com/chatfire-AI/huobao-drama/blob/89f6571ecd8f439a2b33c14a77548eeb408f1932/backend/workspace/prompts/storyboard_breaker.md#L8-L40)|一条生成任务里包含若干子镜，并为对白预留时间。|继承两层时间线。原项目的段长和按篇幅换算的总时长不移植，另算反应和受力。|
|[waoowaoo 参考时长校验](https://github.com/waooAI/waoowaoo/blob/dfec20e32298ed675050329e4a41477024148399/src/lib/ai-registry/generation-reference-duration.ts#L37-L56)|单条和合计时长分开核验，缺值有不同结果。|万相 3.0 参考视频需报已知时长，不能默认未知输入为零。|
|[ArcReel 时长档位测试](https://github.com/ArcReel/ArcReel/blob/c38153a85e14a0c1b9db9644ffb0d50d67012aab/tests/unit/lib/script/reference_video/test_reference_video_duration_slots.py#L8-L73)|测试整数、非整数、档位空缺、重复值和超上限。|按固定档位找可行切点。锁时项目无解就解释原因，不能把原镜头偷偷取整。|
|[short-drama-production 离线样例](https://github.com/suihe1/short-drama-production/blob/dbd3310d92a68da532b432497a5b964d0383594f/examples/offline/storyboard.json#L1-L12)|一集下有生成段，段内用多个切镜承载方向、调度、目的。|整集示例分别提供剧情、可读分镜和机器时间表。保留项目 2–5 秒镜长。|
|[Seedance 导演技能的多模态示例](https://github.com/liyue-aigc/seedance-2-5-video-director/blob/ad0e68ba6ce24fb9ae9c67c9276061cef37663f1/references/multimodal-patterns.md#L20-L44)|对视频素材明确借哪段动作及舍弃哪些属性。|为人物外观、背景、运动分别标注来源。具体模型能力回查厂商。|
|[Seedance TVC 镜头接续](https://github.com/nutllwhy/seedance-tvc-director/blob/730a79268106898b3be74119006a0c89453af8d7/seedance-tvc-director/references/shot-handoffs-and-sound-bridges.md#L12-L24)|动作阶段、声桥、视线都能连接两个空间。|让电话铃先响再切抽屉。广告中的密度档位不作为短剧节奏指标。|
|[Camera Control 的分层验收](https://github.com/sirioberati/ai-filmmaking-camera-control-seedance-2-5/blob/602aa2348b0ae67589ce533fff571adced724811/docs/qa-prompt-and-video.md#L1-L35)|排队前核对提示词，生成后再抽帧确认运动。|把脚本检查与回看首、中、尾帧分开。冷幽默允许全程固定机位。|
|[SceneFlow 时间码修复](https://github.com/taruma/SceneFlow/blob/b22180b7d8d5108ba39c6613c8c2a2f227887d4f/.agents/skills/cue-time-repair/SKILL.md#L4-L25)|分钟进位时，纯数字很容易被当成总秒数。|内部统一用秒，出口才排成分秒，测试跨一分钟和小数镜长。|
|[Toonflow 连续性检查](https://github.com/HBAI-Ltd/Toonflow-app/blob/28b9018379d7cddbb5ff69bbaf4e402b3da9ce4b/packages/teams/storyboardTeam/knowledge/continuity.md#L1-L5)|物件、方位、着装和视线都要有改变依据。|相邻镜状态逐项交接，画外省略动作时写明过渡依据。|
|[Jellyfish 时长核查](https://github.com/Forget-C/Jellyfish/blob/80c49a6b77ca9a44389b6ea33100073e9c51fff4/backend/app/services/generation_canvas/check_duration.py#L78-L114)|区分预计值、固定值和检查范围，先比较明确数值。|生成段、成片镜头、全片时长各自独立。不能用总秒数相等替代动作可执行性。|
|[OnlyShot 视觉一致性反例](https://github.com/A-cat-with-carrots/OnlyShot/blob/86cbc3285070d97137ecb1ac8980ebae993299ad/references/visual-consistency-sop.md#L12-L20)|项目记录了将定妆阶段描述机械复用到分镜的负面结果。|引用定妆图时只继承身份。情绪与戏剧光线按分镜重写。此处仅借鉴其案例。|
|[VBench 主体一致性](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/subject_consistency.py#L52-L66)|对照相邻帧，也对照最初帧。|人工验片同时回看本镜前一帧与定妆基准。仓库未运行 VBench，不能据此宣称获得评分。|
|[Runway Python SDK 参数类型](https://github.com/runwayml/sdk-python/blob/e686bd7c1f186ee03704e010e522f3b5ef3a8edb/src/runwayml/types/text_to_video_create_params.py#L104-L120)|Gen-4.5 文生视频限制使用整数秒，提示词计量单位写到 UTF-16。|加入包含表情的边界测试。以厂商文档与指定 SDK 版本交叉核实。|
|[DirectorSKILL 行为样例](https://github.com/wuwangzhang1216/DirectorSKILL/blob/c65ae0d14457053efb1e354c7e7f7e120d97fad1/evals/evals.json#L5-L22)|每个输入对应要读取的文件和期望行为。|用真实请求检查是否尊重停点、选对资料、保留原台词。|
|[short-drama-production 审片状态](https://github.com/suihe1/short-drama-production/blob/dbd3310d92a68da532b432497a5b964d0383594f/scripts/reality-audit.mjs#L82-L112)|待核状态与通过分开记录。|保留 review，缺录音时只给估时。允许只写稿而不进入生成。|
|[VideoClaw 分镜阶段](https://github.com/HITsz-TMG/VideoClaw/blob/16c1ce0b553e30eff90ff1274e8a8a63c1d548a3/video-claw/references/workflow/create_storyboard.md#L19-L59)|把用户检查分镜设为流程停点。|保留按用户要求止步的能力，已明确要成稿时不追加确认。|
|[waoowaoo 分镜样本](https://github.com/waooAI/waoowaoo/blob/dfec20e32298ed675050329e4a41477024148399/standards/prompt-canary/storyboard_panels.canary.json#L1-L30)|地点、人物造型、原文、景别和运镜分开。|在视觉描述和锁定对白之间建立可对照关系。|

## 哪些做法会冲突

- 任务数与镜头数。一次生成可以含有六个剪辑镜头。一家产品的 8–15 秒段长和另一家广告模板的高频剪辑不能直接写成通用规则。
- 稳定性与戏剧性。镜头跟得再稳，如果观众没看到谁按下挂断键，就无法判断两通电话的关系。先在静帧或纸面验证因果，再决定用运动还是锁机位。
- 自动化与人的判断。能够算出时长和引用编号，不代表知道演员在想什么。用表演证据解释导演判断，用真实成片验收模型结果。

对照实践见[整集案例](../examples/repair.md)、[模型依据](models.md)和[复测任务](../tests/scenarios.md)。
