import copy
import json
import sys
from pathlib import Path

base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base))
from scripts.audit import audit  # noqa: E402

ref = base / "references"
p = json.loads((ref / "example.json").read_text(encoding="utf8"))
assert p["prompt"] in (ref / "example.md").read_text(encoding="utf8")
assert audit(p)["review"] == ["局部片段，整集规则待核"]


def fail(case, op, match, source=p):
    q = copy.deepcopy(source)
    op(q)
    r = audit(q)
    assert match in str(r["errors"]), (case, r)
    print(case, "检出", match)


assert not audit(p)["errors"]
fail("1秒镜", lambda q: q["shots"][0].update(end=1), "镜长")
fail("6秒镜", lambda q: q["shots"][0].update(end=6), "镜长")
fail("剪点跳空", lambda q: q["shots"][1].update(start=4.1), "时间断开")
fail("台词后无反应时间", lambda q: q["shots"][2]["beats"][-1].update(seconds=2), "超时")
fail(
    "边说边吹",
    lambda q: q["shots"][2]["beats"].append(
        dict(at=1, seconds=1, uses=["裁缝嘴"], what="吹笛")
    ),
    "同时占用",
)
fail(
    "女人错配男声",
    lambda q: q["shots"][3]["beats"][0].update(identity={"女人声线": "男"}),
    "声线或形象冲突",
)
fail("跳过折袖", lambda q: q["shots"][5]["in"].update({"动作": "缝完"}), "连戏")
fail(
    "跨场跳切",
    lambda q: (
        q["shots"][0]["out"].update(地点="小店"),
        q["shots"][1]["in"].update(地点="街头"),
    ),
    "连戏",
)
fail("漏绑定", lambda q: q.update(prompt="@图片1", assets=[]), "缺引用")
fail("生成段过短", lambda q: q.update(segments=[8, 24]), "生成时长")
fail("超字数", lambda q: q.update(chars=[1, 10]), "字符越界")
ep = dict(
    scope="episode",
    duration=96,
    shots=[
        dict(
            start=i,
            end=i + 4,
            action="测试",
            beats=[dict(what="测试", at=0, seconds=4)],
            **{"in": {"x": 1}, "out": {"x": 1}},
        )
        for i in range(0, 96, 4)
    ],
    segments=[24, 48, 72, 96],
    hook=dict(at=3, what="测试"),
    emotion=[dict(at=t, what="测试") for t in (30, 60, 90)],
    turn=[dict(at=90, what="模拟")],
    wins=[dict(gain="模拟", cost="模拟", impact="模拟")],
    cliffhanger="模拟",
    deleted=[dict(plot=str(i), origin="模拟") for i in range(5)],
)
assert not audit(ep)["errors"]
print("96秒边界数据通过，非真实剧集")
for key, value, match in [
    ("hook", dict(at=3.1, what="测试"), "钩子"),
    ("emotion", ep["emotion"][1:], "情绪波动"),
    ("turn", [], "逆转"),
    ("wins", [{"gain": "成功"}], "胜利"),
    ("cliffhanger", "", "悬念"),
    ("deleted", ep["deleted"][:4] + ep["deleted"][:1], "五种"),
]:
    fail(
        "整集 " + key, lambda q, key=key, value=value: q.update({key: value}), match, ep
    )
print("测试完成")
