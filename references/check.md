# 可执行验收
从技能根目录执行 python3 scripts/audit.py references/example.json，或以 - 读取标准输入。仅使用 Python 3 标准库。exit 1 表示硬冲突，2 表示输入有误，0 仅表示没有检出硬冲突。review 仍要看，严禁以此宣布整集过审。
照 example.json 填写。scope 为 excerpt（片段）或 episode（全片）。duration 和所有时间是秒，镜头 start/end 相对本次提交起点。segments 是每次生成结束的累计秒数，只有需要生成时填，默认 range 为 [20,30]，项目另有规格就明确指定。成片镜长按实测入表。
locks 放全程不变的身份或声线。initial、每镜 in/out 使用相同的扁平键。状态自动延续。跨镜有意省略某动作，在后一镜 bridge 用相同的键说明。不能用 bridge 覆盖身份。每个 beat 的 at 相对本镜起点，seconds 包含准备或反应，what 写动作。uses 列出互斥资源如“甲嘴”，可并行的事件用不同资源。台词写 line，identity 绑定 locks 对应键。实测录音填 measured 为 true，估时默认每秒4字作提醒，cps 可改，标点、英文数字和情绪要单独试读。
全片额外填 hook 为含 at 和 what 的对象，emotion 和 turn 均为这种对象的数组，写清情绪前后、谁改变了局势。按时间间隔检查，包含首尾。wins 为含 gain、cost、impact 的数组，无胜利明确填空数组。cliffhanger 写未决问题。deleted 为含 plot、origin 的数组，来源必须区分真人或模拟，另对照剧本检查是否只是改写同一走向。申报的钩子和事件需人工比对真实镜头。缺证据就报告，不能编造。
可选 prompt 存一段真正提交的文本，chars 如 [1900,2000]，assets 例如 ["@图片1","@音频2"]。仅核对数字引用在清单内，另查平台是否绑定、素材内容和音色。整集多段逐段单测正文，另跑一次整集。
