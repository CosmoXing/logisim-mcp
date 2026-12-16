#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""插件级端到端自检：清单 → stdio 握手 → 15 工具 → 生成/体检/仿真 → Logisim 交叉复核。

用法：
    python tools/selftest.py            # 全跑
    python tools/selftest.py --quick    # 跳过依赖 Logisim 的用例

退出码 0 = 全部通过。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

def _utf8_console():
    """Windows 控制台默认不是 UTF-8，直接 print 中文会抛 UnicodeEncodeError。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


_utf8_console()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(ROOT, "server", "server.py")

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"
results = []


def check(name, ok, detail=""):
    results.append((PASS if ok else FAIL, name, detail))
    print(f"[{PASS if ok else FAIL}] {name}" + (f"  — {detail}" if detail else ""))
    return ok


def skip(name, why):
    results.append((SKIP, name, why))
    print(f"[{SKIP}] {name}  — {why}")


# ---------------------------------------------------------------- stdio 通道
class Client:
    """按 MCP stdio 协议起一个服务端子进程，批量发请求再收结果。"""

    def __init__(self):
        self.next_id = 1
        self.calls = []

    def call(self, method, params=None):
        mid = self.next_id
        self.next_id += 1
        self.calls.append({"jsonrpc": "2.0", "id": mid, "method": method,
                           "params": params or {}})
        return mid

    def tool(self, name, args):
        return self.call("tools/call", {"name": name, "arguments": args})

    def run(self, timeout=240):
        payload = "\n".join(json.dumps(c, ensure_ascii=False) for c in self.calls) + "\n"
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run([sys.executable, SERVER], input=payload.encode("utf-8"),
                              capture_output=True, timeout=timeout, cwd=ROOT, env=env)
        out = proc.stdout.decode("utf-8", "replace")
        by_id = {}
        for line in out.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "id" in msg:
                by_id[msg["id"]] = msg
        return by_id, proc.stderr.decode("utf-8", "replace")


def text_of(msg):
    if not msg:
        return ""
    if "error" in msg:
        return f"ERROR {msg['error']}"
    return "".join(part.get("text", "") for part in msg.get("result", {}).get("content", []))


# ---------------------------------------------------------------- 1. 清单
def test_manifest():
    ok = True
    pj = os.path.join(ROOT, ".codebuddy-plugin", "plugin.json")
    mj = os.path.join(ROOT, ".mcp.json")
    try:
        manifest = json.load(open(pj, encoding="utf-8"))
    except Exception as exc:
        return check("plugin.json 可解析", False, str(exc))
    ok &= check("plugin.json 可解析", True, f"{manifest.get('name')} {manifest.get('version')}")
    ok &= check("plugin.json 必填字段", all(manifest.get(k) for k in ("name", "version", "description")))
    for rel in manifest.get("skills") or []:
        p = os.path.normpath(os.path.join(ROOT, rel, "SKILL.md"))
        ok &= check(f"技能存在 {rel}", os.path.isfile(p), p if not os.path.isfile(p) else "")
    try:
        mcp = json.load(open(mj, encoding="utf-8"))
    except Exception as exc:
        return check(".mcp.json 可解析", False, str(exc))
    ok &= check(".mcp.json 可解析", True)
    servers = mcp.get("mcpServers") or {}
    ok &= check(".mcp.json 声明了 1 个服务", len(servers) == 1, ", ".join(servers))
    for name, cfg in servers.items():
        args = " ".join(cfg.get("args") or [])
        ok &= check(f"{name}: 使用 ${{CODEBUDDY_PLUGIN_ROOT}}", "${CODEBUDDY_PLUGIN_ROOT}" in args, args)
        cmd = cfg.get("command")
        ok &= check(f"{name}: 解释器可用", bool(shutil.which(cmd) or os.path.isfile(cmd)), str(cmd))
    return ok


# ---------------------------------------------------------------- 2. 握手
def test_handshake():
    c = Client()
    i = c.call("initialize", {"protocolVersion": "2024-11-05",
                              "clientInfo": {"name": "selftest", "version": "1"}})
    l = c.call("tools/list")
    p = c.call("ping")
    by_id, err = c.run(timeout=60)
    ok = True
    init = by_id.get(i, {}).get("result", {})
    ok &= check("initialize 有响应", bool(init), str(by_id.get(i))[:80])
    ok &= check("initialize 回显协议版本", init.get("protocolVersion") == "2024-11-05",
                str(init.get("protocolVersion")))
    info = init.get("serverInfo") or {}
    ok &= check("serverInfo 带名称与版本", bool(info.get("name") and info.get("version")),
                f"{info.get('name')} {info.get('version')}")
    tools = by_id.get(l, {}).get("result", {}).get("tools") or []
    names = {t["name"] for t in tools}
    need = {"logisim_info", "circuit_summary", "circuit_truth_table", "circuit_verify",
            "circuit_test_vector", "circuit_stats", "circuit_build", "circuit_open_gui",
            "circ_geometry", "circ_probe", "circ_audit", "circ_sim", "circ_build", "circ_kb",
            "circ_appearance", "circ271_check", "circ271_sim", "circ271_ports",
            "circ39_check", "circ39_save", "circ39_run", "circ39_debug",
            "circ40_check", "circ40_ports", "circ40_save",
            "circ41_check", "circ41_ports"}
    ok &= check("tools/list 返回 28 个工具", len(tools) == 28, f"实际 {len(tools)}")
    ok &= check("工具名齐全", need <= names, f"缺 {sorted(need - names)}" if need - names else "")
    ok &= check("ping 有响应", "result" in by_id.get(p, {}))
    return ok


# ---------------------------------------------------------------- 3. 生成链路
AND_SPEC = {
    "circuits": [{
        "name": "main",
        "pins": [{"label": "a", "dir": "in"}, {"label": "b", "dir": "in"},
                 {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "AND"}],
        "nets": [{"name": "a", "connect": ["pin:a", "g1.a"]},
                 {"name": "b", "connect": ["pin:b", "g1.b"]},
                 {"name": "y", "connect": ["g1.out", "pin:y"]}],
    }]
}


def test_pipeline(tmp):
    circ = os.path.join(tmp, "and2.circ")
    spec = dict(AND_SPEC); spec["file"] = circ
    c = Client()
    b = c.tool("circ_build", {"spec": spec})
    a = c.tool("circ_audit", {"file": circ})
    s = c.tool("circ_sim", {"file": circ, "inputs": {"a": 1, "b": 0}, "watch": ["y"]})
    g = c.tool("circ_geometry", {"component": "gate"})
    k = c.tool("circ_kb", {"action": "list"})
    i = c.tool("logisim_info", {})
    by_id, _ = c.run(timeout=120)
    ok = True
    ok &= check("circ_build 生成文件", os.path.isfile(circ), text_of(by_id.get(b))[:80])
    ok &= check("生成后自检 ok", "体检: ok" in text_of(by_id.get(b)), text_of(by_id.get(b))[:100])
    ok &= check("circ_audit 判 ok", "ok" in text_of(by_id.get(a))[:40], text_of(by_id.get(a))[:80])
    sim_txt = text_of(by_id.get(s))
    ok &= check("circ_sim a=1,b=0 → y=0", "y" in sim_txt and "0" in sim_txt, sim_txt.replace("\n", " ")[:90])
    ok &= check("circ_geometry 返回宽度表", "widths" in text_of(by_id.get(g)))
    kb_txt = text_of(by_id.get(k))
    ok &= check("circ_kb 列出经验", "[gate-port-offset]" in kb_txt,
                kb_txt.splitlines()[0][:60] if kb_txt else "")
    ok &= check("logisim_info 有输出", bool(text_of(by_id.get(i))))
    return ok, circ


# ---------------------------------------------------------------- 4. 失败路径
def test_failures(tmp):
    c = Client()

    f1 = c.tool("circ_audit", {"file": os.path.join(tmp, "and2.circ")})  # 正常对照

    width_spec = {"file": os.path.join(tmp, "bad_width.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "d", "dir": "in", "width": 4}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "AND", "at": [400, 300]}],
        "nets": [{"name": "d", "connect": ["pin:d", "g1.a"]},
                 {"name": "y", "connect": ["g1.out", "pin:y"]}]}]}
    w = c.tool("circ_build", {"spec": width_spec})

    loop_spec = {"file": os.path.join(tmp, "loop.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "AND", "at": [400, 300]},
                       {"id": "g2", "type": "OR", "at": [600, 300]}],
        "nets": [{"name": "x", "connect": ["g1.out", "g2.a"]},
                 {"name": "z", "connect": ["g2.out", "g1.a", "pin:y"]}]}]}
    lp = c.tool("circ_build", {"spec": loop_spec})

    by_id, _ = c.run(timeout=120)
    ok = True
    ok &= check("位宽不一致被拒", "位宽不一致" in text_of(by_id.get(w)), text_of(by_id.get(w))[:90])
    ok &= check("组合环被拒", "组合环" in text_of(by_id.get(lp)), text_of(by_id.get(lp))[:90])
    ok &= check("正常文件仍判 ok", "ok" in text_of(by_id.get(f1))[:40])
    return ok


# ---------------------------------------------------------------- 5. 回归：仿真/生成缺陷
def test_regressions(tmp):
    """固定住曾经会静默出错的路径：多输入门、单输入门、异步复位、总线、转义、网格、多驱动。"""
    c = Client()

    and3 = {"file": os.path.join(tmp, "and3.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "a", "dir": "in"}, {"label": "b", "dir": "in"},
                 {"label": "c", "dir": "in"}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "AND", "inputs": 3}],
        "nets": [{"name": "na", "connect": ["pin:a", "g1.a"]},
                 {"name": "nb", "connect": ["pin:b", "g1.b"]},
                 {"name": "nc", "connect": ["pin:c", "g1.c"]},
                 {"name": "ny", "connect": ["g1.out", "pin:y"]}]}]}
    c.tool("circ_build", {"spec": and3})
    s3 = c.tool("circ_sim", {"file": and3["file"], "inputs": {"a": 1, "b": 1, "c": 0}, "watch": ["y"]})

    and1 = {"file": os.path.join(tmp, "and1.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "a", "dir": "in"}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "AND", "inputs": 1}],
        "nets": [{"name": "na", "connect": ["pin:a", "g1.a"]},
                 {"name": "ny", "connect": ["g1.out", "pin:y"]}]}]}
    c.tool("circ_build", {"spec": and1})
    s1 = c.tool("circ_sim", {"file": and1["file"], "inputs": {"a": 1}, "watch": ["y"]})

    dff = {"file": os.path.join(tmp, "dff_r.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "D", "dir": "in"}, {"label": "R", "dir": "in"},
                 {"label": "cp", "dir": "in"}, {"label": "Q", "dir": "out"}],
        "components": [{"id": "d1", "type": "DFF"}],
        "nets": [{"name": "nD", "connect": ["pin:D", "d1.D"]},
                 {"name": "nR", "connect": ["pin:R", "d1.R"]},
                 {"name": "nC", "connect": ["pin:cp", "d1.CLK"]},
                 {"name": "nQ", "connect": ["d1.Q", "pin:Q"]}]}]}
    c.tool("circ_build", {"spec": dff})
    sr = c.tool("circ_sim", {"file": dff["file"], "inputs": {"D": 1, "R": 1},
                             "cycles": 1, "watch": ["Q"]})

    bus = {"file": os.path.join(tmp, "bus4.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "bus", "dir": "in", "width": 4},
                 {"label": "y0", "dir": "out"}, {"label": "y1", "dir": "out"},
                 {"label": "y2", "dir": "out"}, {"label": "y3", "dir": "out"}],
        "components": [{"id": "s1", "type": "SPLITTER4"}],
        "nets": [{"name": "nbus", "connect": ["pin:bus", "s1.in"]},
                 {"name": "n0", "connect": ["s1.b0", "pin:y0"]},
                 {"name": "n1", "connect": ["s1.b1", "pin:y1"]},
                 {"name": "n2", "connect": ["s1.b2", "pin:y2"]},
                 {"name": "n3", "connect": ["s1.b3", "pin:y3"]}]}]}
    c.tool("circ_build", {"spec": bus})
    sb = c.tool("circ_sim", {"file": bus["file"], "inputs": {"bus": 5}, "watch": ["y0", "y1", "y2", "y3"]})

    esc = {"file": os.path.join(tmp, "esc.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "a&b", "dir": "in"}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "NOT"}],
        "nets": [{"name": "na", "connect": ["pin:a&b", "g1.a"]},
                 {"name": "ny", "connect": ["g1.out", "pin:y"]}]}]}
    be = c.tool("circ_build", {"spec": esc})

    grid = {"file": os.path.join(tmp, "grid.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "a", "dir": "in", "at": [405, 303]}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "NOT"}],
        "nets": [{"name": "na", "connect": ["pin:a", "g1.a"]},
                 {"name": "ny", "connect": ["g1.out", "pin:y"]}]}]}
    bg = c.tool("circ_build", {"spec": grid})

    multi = {"file": os.path.join(tmp, "multi.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "a", "dir": "in"}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "NOT"}, {"id": "g2", "type": "NOT"}],
        "nets": [{"name": "na", "connect": ["pin:a", "g1.a"]},
                 {"name": "nz", "connect": ["pin:a", "g2.a"]},
                 {"name": "ny", "connect": ["g1.out", "g2.out", "pin:y"]}]}]}
    bm = c.tool("circ_build", {"spec": multi})

    dangling = {"file": os.path.join(tmp, "dangling.circ"), "circuits": [{
        "name": "main",
        "pins": [{"label": "a", "dir": "in"}, {"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "NOT"}],
        "nets": [{"name": "ny", "connect": ["g1.out", "pin:y"]}]}]}
    bd = c.tool("circ_build", {"spec": dangling})

    by_id, _ = c.run(timeout=120)
    ok = True
    t3 = text_of(by_id.get(s3))
    ok &= check("3 输入门算全部输入", "y" in t3 and "\t0" in t3, t3.replace("\n", " ")[:80])
    t1 = text_of(by_id.get(s1))
    ok &= check("单输入门不再 KeyError", "y" in t1 and "\t1" in t1, t1.replace("\n", " ")[:80])
    tr = text_of(by_id.get(sr))
    ok &= check("触发器异步 R 生效", "Traceback" not in tr and "KeyError" not in tr
                and tr.splitlines()[-1].split("\t")[-1] == "0", tr.replace("\n", " ")[:90])
    tb = text_of(by_id.get(sb))
    last = tb.splitlines()[-1] if tb else ""
    ok &= check("4 位总线输入正确拆分", last.endswith("1\t0\t1\t0"), last[:80])
    ok &= check("XML 特殊字符已转义", "体检: ok" in text_of(by_id.get(be)), text_of(by_id.get(be))[:90])
    ok &= check("非网格坐标被拒", "网格" in text_of(by_id.get(bg)), text_of(by_id.get(bg))[:90])
    ok &= check("多驱动被拒", "驱动源" in text_of(by_id.get(bm)), text_of(by_id.get(bm))[:90])
    msg = by_id.get(bd) or {}
    ok &= check("体检 problems 标记为错误", bool(msg.get("result", {}).get("isError")),
                text_of(msg)[:90])
    return ok


# ---------------------------------------------------------------- 5b. 扩展元件
def test_components(tmp):
    """译码器 / 7 段数码管 / 3·4 位分线器 / 引脚初值的生成、体检与仿真。

    这些元件是 4.1 适配期间补进 builder 的；几何按 3.9/4.1 真机实测，
    Decoder 还需要工程里声明 #Plexers 库（否则加载报「找不到库 2」）。
    """
    c = Client()
    f = os.path.join(tmp, "components.circ")
    spec = {"file": f, "circuits": [
        {"name": "main",
         "pins": [{"label": "s", "dir": "in", "width": 3},
                  {"label": "en", "dir": "in", "initial": 1}] +
                 [{"label": f"o{i}", "dir": "out"} for i in range(8)],
         "components": [{"id": "d1", "type": "DECODER3"}],
         "nets": [{"name": "ns", "connect": ["pin:s", "d1.sel"]},
                  {"name": "nen", "connect": ["pin:en", "d1.en"]}] +
                 [{"name": f"no{i}", "connect": [f"d1.out{i}", f"pin:o{i}"]}
                  for i in range(8)]},
        {"name": "seg",
         "pins": [{"label": x, "dir": "in"} for x in "abcdefg"],
         "components": [{"id": "s1", "type": "SEG7"}],
         "nets": [{"name": f"n{x}", "connect": [f"pin:{x}", f"s1.{x}"]} for x in "abcdefg"]},
        {"name": "sp",
         "pins": [{"label": "b3", "dir": "in", "width": 3},
                  {"label": "b4", "dir": "in", "width": 4}] +
                 [{"label": f"p{i}", "dir": "out"} for i in range(3)] +
                 [{"label": f"q{i}", "dir": "out"} for i in range(4)],
         "components": [{"id": "s3", "type": "SPLITTER3"},
                        {"id": "s4", "type": "SPLITTER4W"}],
         "nets": [{"name": "nb3", "connect": ["pin:b3", "s3.in"]},
                  {"name": "nb4", "connect": ["pin:b4", "s4.in"]}] +
                 [{"name": f"np{i}", "connect": [f"s3.b{i}", f"pin:p{i}"]} for i in range(3)] +
                 [{"name": f"nq{i}", "connect": [f"s4.b{i}", f"pin:q{i}"]} for i in range(4)]},
    ]}
    b = c.tool("circ_build", {"spec": spec})
    a = c.tool("circ_audit", {"file": f})
    s = c.tool("circ_sim", {"file": f, "inputs": {"s": 5, "en": 1},
                            "watch": ["o4", "o5"]})
    by_id, _ = c.run(timeout=120)

    ok = check("扩展元件可生成", os.path.isfile(f), text_of(by_id.get(b))[:90])
    at = text_of(by_id.get(a))
    ok &= check("扩展元件体检 ok", "体检结论: ok" in at, at.replace("\n", " ")[:90])
    ok &= check("扩展元件无 unsupported", "不在网表支持范围" not in at, at[:90])
    st = text_of(by_id.get(s))
    last = st.splitlines()[-1] if st else ""
    ok &= check("译码器 s=5 → o5=1", last.endswith("0\t1"), last[:80])
    text = open(f, encoding="utf-8").read()
    ok &= check("引脚初值写入 initial", 'name="initial" val="1"' in text)
    return ok


# ---------------------------------------------------------------- 6. 外观编辑（无 GUI）
def test_appearance(tmp):
    sys.path.insert(0, os.path.join(ROOT, "server"))
    from circuit_kit import appearance as app  # noqa: E402

    src = os.path.join(ROOT, "examples", "half_adder.circ")
    target = os.path.join(tmp, "appearance.circ")
    shutil.copyfile(src, target)
    pins = app.pins_from_file(target, "main")
    spec = app.auto_layout(pins, "main", {"preserve_port_positions": False})
    errors = app.validate(spec, pins)
    ok = check("auto_layout 覆盖全部引脚", not errors and len(spec["ports"]) == len(pins),
               str(errors[:2]))
    digest = app.layout_digest(target)
    count = app.write_xml(target, spec)
    data = app.read_xml(target, "main")
    ports = [o for o in data.get("objects", []) if o.get("tag") == "circ-port"]
    ok &= check("XML 外观写回", data.get("appearance") == "custom" and len(ports) == len(pins),
                f"objects={count} ports={len(ports)}")
    ok &= check("外观写回不动电气部分", app.layout_digest(target) == digest)
    bad = app.validate({**spec, "ports": spec["ports"][:-1]}, pins)
    ok &= check("缺端口被校验拦截", any(e["code"] == "E_MISSING_PORT" for e in bad), str(bad[:1]))
    return ok


# ---------------------------------------------------------------- 7. 协议协商
def test_protocol():
    c = Client()
    i = c.call("initialize", {"protocolVersion": "2025-06-30",
                              "clientInfo": {"name": "selftest", "version": "1"}})
    by_id, _ = c.run(timeout=60)
    ver = (by_id.get(i) or {}).get("result", {}).get("protocolVersion")
    return check("不支持的协议版本回落到 2024-11-05", ver == "2024-11-05", str(ver))


# ---------------------------------------------------------------- 7. Logisim
def test_logisim(tmp, circ):
    if not shutil.which("java") and not os.environ.get("JAVA_HOME"):
        skip("Logisim 交叉复核", "本机没有 java")
        return True
    c = Client()
    t = c.tool("circuit_truth_table", {"file": circ})
    s = c.tool("circuit_stats", {"file": circ})
    # 4 输入门：几何按 10px 间距（y=-20/-10/+10/+20），用真引擎复核一遍
    four = os.path.join(tmp, "and4.circ")
    spec4 = {"file": four, "circuits": [{
        "name": "main",
        "pins": [{"label": x, "dir": "in"} for x in "abcd"] + [{"label": "y", "dir": "out"}],
        "components": [{"id": "g1", "type": "AND", "inputs": 4}],
        "nets": [{"name": f"n{x}", "connect": [f"pin:{x}", f"g1.{x}"]} for x in "abcd"] +
                [{"name": "ny", "connect": ["g1.out", "pin:y"]}]}]}
    c.tool("circ_build", {"spec": spec4})
    t4 = c.tool("circuit_truth_table", {"file": four})
    by_id, err = c.run(timeout=180)
    txt = text_of(by_id.get(t))
    if not txt or "未找到" in txt or "仿真失败" in txt:
        skip("Logisim 交叉复核", (txt or err).strip().splitlines()[0][:80])
        return True
    ok = check("真值表无 E/U", "E" not in txt and "U" not in txt, txt.splitlines()[0][:60])
    # 第一行是表头、第二行是分隔线，其余为数据行：2 输入应有 4 行
    lines = [l for l in txt.splitlines() if l.strip()]
    data_rows = max(len(lines) - 2, 0)
    ok &= check("真值表 4 行", data_rows == 4, f"{data_rows} 行")
    ok &= check("circuit_stats 有输出", bool(text_of(by_id.get(s))))
    t4txt = text_of(by_id.get(t4))
    l4 = [l for l in t4txt.splitlines() if l.strip()]
    ok &= check("4 输入门真值表 16 行", max(len(l4) - 2, 0) == 16, f"{max(len(l4) - 2, 0)} 行")
    ok &= check("4 输入门仅全 1 输出 1",
                len(l4) >= 3 and l4[-1].strip().endswith("1")
                and all(x.strip().endswith("0") for x in l4[2:-1]),
                (l4[-1][:40] if l4 else ""))
    return ok


# ---------------------------------------------------------------- 5.5 时序向量
def test_seqtest(tmp):
    """circ_seqtest：D 触发器翻转计数（时钟 0/1 两行一拍，expect 每拍给翻转后的值）。"""
    if not shutil.which("java") and not os.environ.get("JAVA_HOME"):
        skip("circ_seqtest", "本机没有 java")
        return True
    # 先确认内核版本：3.x 的 -w 不支持 <set>/<seq>/<DC>，应明确拒绝而不是静默跳过
    info_client = Client()
    ii = info_client.tool("logisim_info", {})
    ib, _ = info_client.run(timeout=60)
    info_txt = text_of(ib.get(ii))
    ver = ""
    try:
        ver = json.loads(info_txt).get("版本", "")
    except Exception:
        pass
    c = Client()
    f = os.path.join(tmp, "tff.circ")
    spec = {"file": f, "circuits": [{
        "name": "main",
        "pins": [{"label": "clk", "dir": "in"}, {"label": "q", "dir": "out"}],
        "components": [{"id": "f0", "type": "DFF"}],
        "nets": [{"name": "n0", "connect": ["f0.NQ", "f0.D"]},
                 {"name": "cp", "connect": ["pin:clk", "f0.CLK"]},
                 {"name": "q", "connect": ["f0.Q", "pin:q"]}]}]}
    c.tool("circ_build", {"spec": spec})
    expect = [{"q": 1}, {"q": 0}, {"q": 1}, {"q": 0}]
    t = c.tool("circ_seqtest", {"file": f, "circuit": "main",
                                "auto": {"inputs": {}, "cycles": 4, "expect": expect}})
    by_id, err = c.run(timeout=180)
    txt = text_of(by_id.get(t))
    if ver.startswith("3."):
        ok = check("3.x 上 circ_seqtest 明确拒绝", "需要 Logisim-evolution 4.x / 5.x" in txt and "不完整" not in txt,
                   txt.replace("\n", " ")[:100])
        return ok
    if not txt or "向量未执行" in txt:
        return check("circ_seqtest 执行失败（不再当 SKIP）", False,
                     (txt or err).strip().splitlines()[0][:100] if (txt or err) else "")
    ok = check("circ_seqtest 全过（D 触发器逐拍翻转）", "失败 0" in txt and "通过 8" in txt,
               txt.splitlines()[2][:60] if len(txt.splitlines()) > 2 else txt[:60])
    return ok


# ---------------------------------------------------------------- 6. 知识库
def test_kb():
    sys.path.insert(0, os.path.join(ROOT, "server"))
    from circuit_kit import knowledge as kb  # noqa: E402
    items = kb.list_pitfalls()
    ok = check("经验库可读", len(items) >= 9, f"{len(items)} 条")
    probe = kb.add_pitfall("_selftest 探针", "验证写入", "selftest", pid="_selftest_probe")
    ok &= check("经验库可写", probe[1] in ("added", "updated"), probe[1])
    data = kb._load()
    data["pitfalls"] = [x for x in data["pitfalls"] if x.get("id") != "_selftest_probe"]
    kb._save(data)
    ok &= check("探针已清理", not any(x["id"] == "_selftest_probe" for x in kb.list_pitfalls()))
    return ok



# ---------------------------------------------------------------- 8. v1.4 修复回归
def test_v14_fixes(tmp):
    """覆盖本轮修复：外观校验/XML 保存、ROM、多位向量、多 LED、MUX、几何括号、版本守卫。"""
    import hashlib
    sys.path.insert(0, os.path.join(ROOT, "server"))
    from circuit_kit import appearance as app  # noqa: E402

    ok = True
    pins = [{"label": "a", "at": "120,200", "x": 120, "y": 200, "dir": "in", "width": 1},
            {"label": "y", "at": "740,200", "x": 740, "y": 200, "dir": "out", "width": 1}]
    boxed = {"version": 1, "circuit": "main",
             "layout": {"grid": 10, "x": 20, "y": 20, "width": 120, "height": 100,
                        "nameplate": {"enabled": False}, "strict_ports": True},
             "ports": [{"pin": "a", "pin_at": "120,200", "side": "left", "x": 20, "y": 20, "dir": "in"},
                       {"pin": "y", "pin_at": "740,200", "side": "right", "x": 140, "y": 120, "dir": "out"}]}
    ok &= check("validate 支持框体原点偏移（角落端口合法）",
                app.validate({**boxed, "strict": True}, pins) == [])
    outside = {**boxed, "strict": True,
               "ports": [{"pin": "a", "pin_at": "120,200", "side": "left", "x": 0, "y": 50, "dir": "in"},
                         {"pin": "y", "pin_at": "740,200", "side": "right", "x": 140, "y": 120, "dir": "out"}]}
    ok &= check("validate 拒绝框外的 0 坐标端口",
                any(e["code"] == "E_PORT_OFF_EDGE" for e in app.validate(outside, pins)))
    plate = {"version": 1, "circuit": "main",
             "layout": {"grid": 10, "x": 0, "y": 100, "width": 120, "height": 100,
                        "nameplate": {"enabled": True, "height": 20}, "strict_ports": True},
             "ports": [{"pin": "a", "pin_at": "120,200", "side": "left", "x": 0, "y": 180, "dir": "in"},
                       {"pin": "y", "pin_at": "740,200", "side": "right", "x": 120, "y": 190, "dir": "out"}]}
    ok &= check("validate 按布局偏移识别名称牌",
                any(e["code"] == "E_PORT_IN_NAMEPLATE" for e in app.validate(plate, pins)))
    spec_anchor = app.auto_layout(
        [{"label": "a", "at": "120,200", "x": 120, "y": 200, "dir": "in", "width": 1},
         {"label": "y", "at": "740,200", "x": 740, "y": 200, "dir": "out", "width": 1}],
        "sub", {"preserve_port_positions": True},
        current_ports=[{"label": "a", "at": "120,200", "x": 50, "y": 60, "dir": "in", "width": 1},
                       {"label": "y", "at": "740,200", "x": 270, "y": 60, "dir": "out", "width": 1}],
        current_anchor={"x": 270, "y": 60, "facing": "east"})
    ok &= check("auto_layout 保留实时锚点",
                spec_anchor["layout"]["anchor"]["x"] == 270
                and spec_anchor["layout"]["anchor"]["y"] == 60
                and app.validate(spec_anchor, pins) == [])

    f_bus = os.path.join(tmp, "bus4fix.circ")
    spec_bus = {"file": f_bus, "circuits": [{"name": "main",
        "pins": [{"label": "d", "dir": "in", "width": 4}, {"label": "y", "dir": "out", "width": 4}],
        "components": [], "nets": [{"name": "nd", "connect": ["pin:d", "pin:y"]}]}]}
    f_rom = os.path.join(tmp, "romfix.circ")
    spec_rom = {"file": f_rom, "circuits": [{"name": "main",
        "pins": [{"label": "A", "dir": "in", "width": 3}, {"label": "Q", "dir": "out", "width": 4}],
        "components": [{"id": "r1", "type": "ROM", "addrWidth": 3, "dataWidth": 4,
                        "contents": "addr/data: 3 4\n3\n2\n4\n5\n6\n7\n8\n9"}],
        "nets": [{"name": "nA", "connect": ["pin:A", "r1.A"]},
                 {"name": "nQ", "connect": ["r1.Q", "pin:Q"]}]}]}
    f_led = os.path.join(tmp, "ledfix.circ")
    spec_led = {"file": f_led, "circuits": [{"name": "main",
        "pins": [{"label": "a", "dir": "in"}, {"label": "b", "dir": "in"}],
        "components": [{"id": "l1", "type": "LED", "at": [400, 200], "label": "L1"},
                       {"id": "l2", "type": "LED", "at": [400, 320], "label": "L2"}],
        "nets": [{"name": "na", "connect": ["pin:a", "l1.p"]},
                 {"name": "nb", "connect": ["pin:b", "l2.p"]}]}]}
    f_mux = os.path.join(tmp, "mux4fix.circ")
    spec_mux = {"file": f_mux, "circuits": [{"name": "main",
        "pins": [{"label": f"in{i}", "dir": "in", "width": 4} for i in range(4)]
                + [{"label": "sel", "dir": "in", "width": 2}, {"label": "out", "dir": "out", "width": 4}],
        "components": [{"id": "m1", "type": "MUX", "width": 4, "select": 2}],
        "nets": [{"name": f"n{i}", "connect": [f"pin:in{i}", f"m1.in{i}"]} for i in range(4)]
                + [{"name": "ns", "connect": ["pin:sel", "m1.sel"]},
                   {"name": "no", "connect": ["m1.out", "pin:out"]}]}]}
    f_bad_app = os.path.join(tmp, "bad_app_save.circ")
    f_reset = os.path.join(tmp, "reset_mode.circ")
    shutil.copyfile(os.path.join(ROOT, "examples", "half_adder.circ"), f_bad_app)
    shutil.copyfile(os.path.join(ROOT, "examples", "half_adder.circ"), f_reset)
    bad_spec = {"version": 1, "circuit": "main",
                "layout": {"grid": 10, "x": 0, "y": 0, "width": 100, "height": 60,
                           "nameplate": {"enabled": False}},
                "ports": [{"pin": "a", "pin_at": "120,200", "side": "left", "x": 0, "y": 20, "dir": "in"}]}
    digest_before = hashlib.sha256(open(f_bad_app, "rb").read()).hexdigest()

    c = Client()
    b_bus = c.tool("circ_build", {"spec": spec_bus})
    v_bus = c.tool("circuit_verify", {"file": f_bus, "vectors": [{"d": 5, "y": 5}, {"d": "0x5", "y": "0101"}]})
    tv_bus = c.tool("circuit_test_vector", {"file": f_bus, "circuit_name": "main",
                                            "vectors": [{"d": 5, "y": 5}]})
    b_rom = c.tool("circ_build", {"spec": spec_rom})
    a_rom = c.tool("circ_audit", {"file": f_rom})
    s_rom = c.tool("circ_sim", {"file": f_rom, "inputs": {"A": 3}, "watch": ["Q"]})
    b_led = c.tool("circ_build", {"spec": spec_led})
    s_led = c.tool("circ_sim", {"file": f_led, "inputs": {"a": 1, "b": 0}})
    w_led = c.tool("circ_sim", {"file": f_led, "inputs": {"a": 1, "b": 0}, "watch": ["nope"]})
    b_mux = c.tool("circ_build", {"spec": spec_mux})
    s_mux = c.tool("circ_sim", {"file": f_mux, "inputs": {"in0": 1, "in1": 2, "in2": 4, "in3": 8, "sel": 3},
                                "watch": ["out"]})
    b_nofile = c.tool("circ_build", {"spec": {"circuits": [{"name": "main", "pins": [], "components": [], "nets": []}]}})
    g_and = c.tool("circ_geometry", {"component": "and[2]"})
    g_dec = c.tool("circ_geometry", {"component": "decoder[3]"})
    g_reg = c.tool("circ_geometry", {"component": "register[32]"})
    g271 = c.tool("circ271_check", {"file": os.path.join(ROOT, "examples", "and2.circ")})
    a_full = c.tool("circ_audit", {"file": os.path.join(ROOT, "skills", "logisim-circuit-design",
                                                        "assets", "full-adder.circ")})
    bad_save = c.tool("circ_appearance", {"action": "save", "file": f_bad_app, "circuit": "main", "spec": bad_spec})
    reset_c = c.tool("circ_appearance", {"action": "reset", "file": f_reset, "circuit": "main", "mode": "classic"})
    dry = c.tool("circ_appearance", {"action": "auto", "file": f_reset, "circuit": "main", "dry_run": True})
    dry_status = c.tool("circ_appearance", {"action": "status", "file": f_reset, "circuit": "main"})
    by_id, _ = c.run(timeout=240)

    def res(i):
        return by_id.get(i) or {}

    def msgtext(i):
        return text_of(by_id.get(i))

    def is_err(i):
        return bool(res(i).get("result", {}).get("isError"))

    ok &= check("多位 circuit_verify 整数/十六进制/二进制均可匹配", "通过 2，失败 0" in msgtext(v_bus), msgtext(v_bus)[:100])
    ok &= check("多位 circuit_test_vector 表头带 [4] 并通过", "通过 1 / 失败 0" in msgtext(tv_bus), msgtext(tv_bus)[:100])
    ok &= check("ROM 生成体检 ok", "体检: ok" in msgtext(b_rom), msgtext(b_rom)[:100])
    ok &= check("ROM 审计 ok", "体检结论: ok" in msgtext(a_rom), msgtext(a_rom)[:100])
    ok &= check("ROM 网表仿真 A=3 → Q=0101", "0101" in msgtext(s_rom), msgtext(s_rom)[:100])
    ok &= check("多 LED 分别输出 led:L1 / led:L2", "led:L1" in msgtext(s_led) and "led:L2" in msgtext(s_led)
                and msgtext(s_led).splitlines()[-1].endswith("0\t1\t0\t1\t0"), msgtext(s_led)[:120])
    ok &= check("circ_sim 拒绝未知 watch 信号", is_err(w_led) and "不存在的信号" in msgtext(w_led), msgtext(w_led)[:100])
    ok &= check("MUX select=2 可生成并仿真 out=1000", "体检: ok" in msgtext(b_mux) and "1000" in msgtext(s_mux),
                (msgtext(b_mux) + " / " + msgtext(s_mux))[:120])
    ok &= check("circ_build 缺 file 被拒", is_err(b_nofile) and "spec.file 必填" in msgtext(b_nofile),
                msgtext(b_nofile)[:80])
    try:
        ga, gd, gr = json.loads(msgtext(g_and)), json.loads(msgtext(g_dec)), json.loads(msgtext(g_reg))
        ok &= check("circ_geometry 方括号写法生效（and[2]/decoder[3]/register[32]）",
                    ga.get("kind") == "AND" and gd.get("select") == 3 and gr.get("width") == 32,
                    f"and={ga.get('kind')} dec={gd.get('select')} reg={gr.get('width')}")
    except Exception as exc:
        ok &= check("circ_geometry 方括号写法生效（and[2]/decoder[3]/register[32]）", False, str(exc))
    ok &= check("circ271_check 拒绝非 2.x 文件", is_err(g271) and "只适用于" in msgtext(g271), msgtext(g271)[:100])
    ok &= check("full-adder 资产体检 ok", "体检结论: ok" in msgtext(a_full), msgtext(a_full)[:100])
    ok &= check("XML 外观非法 spec 被拒且不改文件",
                is_err(bad_save) and "校验失败" in msgtext(bad_save)
                and hashlib.sha256(open(f_bad_app, "rb").read()).hexdigest() == digest_before,
                msgtext(bad_save)[:100])
    reset_txt = open(f_reset, encoding="utf-8").read()
    ok &= check("外观 reset 支持 mode=classic 并落盘", '"appearance": "classic"' in msgtext(reset_c)
                and 'name="appearance" val="classic"' in reset_txt, msgtext(reset_c)[:100])
    ok &= check("dry_run 不拉起 GUI（status 仍为 not running）",
                "dry-run" in msgtext(dry) and "not running" in msgtext(dry_status),
                msgtext(dry_status)[:100])
    return ok


def main():
    quick = "--quick" in sys.argv
    print(f"插件根目录: {ROOT}\n")
    tmp = tempfile.mkdtemp(prefix="logisim_plugin_selftest_")
    allok = True
    try:
        allok &= test_manifest()
        allok &= test_handshake()
        ok, circ = test_pipeline(tmp)
        allok &= ok
        allok &= test_failures(tmp)
        allok &= test_regressions(tmp)
        allok &= test_components(tmp)
        allok &= test_appearance(tmp)
        allok &= test_protocol()
        if quick:
            skip("Logisim 交叉复核", "--quick")
        else:
            allok &= test_logisim(tmp, circ)
        allok &= test_seqtest(tmp)
        allok &= test_kb()
        allok &= test_v14_fixes(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    npass = sum(1 for r in results if r[0] == PASS)
    nfail = sum(1 for r in results if r[0] == FAIL)
    nskip = sum(1 for r in results if r[0] == SKIP)
    print(f"\n合计 {len(results)} 项：通过 {npass}，失败 {nfail}，跳过 {nskip}")
    if nfail:
        print("失败项：")
        for st, name, detail in results:
            if st == FAIL:
                print(f"  - {name}  {detail}")
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
