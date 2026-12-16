# -*- coding: utf-8 -*-
"""v271 版本工具定义（由 server.py 的 TOOLS 拆出单独保存）。"""

TOOL_NAMES = ['circ271_check', 'circ271_sim', 'circ271_ports']

TOOLS = [{'name': 'circ271_check',
  'description': 'Logisim 2.7.1 / ITA 2.15·2.16 专用静态体检（与 circ_audit 的 5.0 语义不同；3.9/4.x/5.x 文件会直接拒绝并提示对应工具）。按 2.7.1 实测规则重建网表：Splitter '
                 '分支坐标、门电路输入排布、RAM 五个底部控制脚、Decoder/Mux 的 sel/en 必须从下方接入、导线不得穿元件体、位宽/多驱动/悬空检查。RAM 的 CS/OE、ROM '
                 '的 CS 悬空在 2.7.1 中等价使能，不会误报。注意：门体模型按原始 2.7.1（输入 x-50），对 ITA 2.15/2.16（输入 x-30）会把20px '
                 '输入短线误判为穿体；功能验证请用技能里的 ita_probe。输出 errors / warnings / '
                 'unknown_components（Adder、Shifter、子电路等不在支持范围）。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径（2.7.1 格式）'},
                                 'circuit': {'type': 'string', 'description': '电路名，默认 main'},
                                 'json': {'type': 'boolean', 'description': '输出完整 JSON，默认 false'}},
                  'required': ['file']}},
 {'name': 'circ271_sim',
  'description': 'Logisim 2.7.1 / ITA 2.15·2.16 网表级仿真（仅 2.7.x/2.15/2.16 文件；面向原始元件电路，如 DM / GRF / Controller）。驱动输入 Pin（按 '
                 'label，忽略大小写和空格）→ 打 cycles 个时钟脉冲 → 按 label 读引脚或 Tunnel。支持 '
                 'Pin/Tunnel/Splitter/Constant/基本门/Comparator/Decoder/Mux/RAM/ROM/Register；RAM 按 2.7.1 '
                 '语义（str≠0 即写、CS/OE 悬空=使能、Decoder disabled=0 输出 0）。子电路、Adder/Shifter 等未支持，会列入 '
                 'unknown_components 并标记本次结果不完整（isError）；含子电路的 2.15/2.16 整机验证请用技能里的 ita_probe（真实引擎）。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'circuit': {'type': 'string', 'description': '电路名，默认 main'},
                                 'inputs': {'type': 'object',
                                            'description': '输入引脚取值，如 {"ALU '
                                                           'result":"0x4","RD2":"0xdeadbeef","MemWrite":1}'},
                                 'cycles': {'type': 'integer', 'description': '时钟脉冲数，默认 0'},
                                 'clock': {'type': 'string',
                                           'description': '时钟引脚名；留空自动找 clk/clock/cp/ck 或 Clock 组件'},
                                 'watch': {'type': 'array',
                                           'items': {'type': 'string'},
                                           'description': '要观察的引脚名或 Tunnel label；留空返回全部输出引脚'}},
                  'required': ['file']}},
 {'name': 'circ271_ports',
  'description': 'Logisim 2.7.1 / ITA 2.15·2.16 端口几何（3.9/4.x/5.x 文件会拒绝）：列出电路内元件的真实端口坐标/位宽/方向（Splitter 分支、门输入、RAM '
                 '五控制脚、Decoder/Mux、子电路实例等）。component 按元件名子串过滤，留空列出全部。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径（2.7.1/2.15/2.16）'},
                                 'circuit': {'type': 'string', 'description': '电路名，默认 main'},
                                 'component': {'type': 'string', 'description': '元件名子串过滤，如 RAM / Splitter'}},
                  'required': ['file']}}]


def handle(name, args, srv):
    """2.7.1 / ITA 2.15·2.16 专属工具：版本守卫 + 独立语义层。"""
    import os
    if name == "circ271_check":
        f = os.path.abspath(args["file"])
        if not os.path.isfile(f):
            return False, f"文件不存在: {f}"
        guard = srv._circ271_guard(f)
        if guard:
            return False, guard
        src = srv.source_version(f)
        try:
            rep = srv.kit_271.check(f, args.get("circuit", "main"))
        except SystemExit as exc:
            return False, str(exc)
        except srv.ET.ParseError as exc:
            return False, f"XML 解析失败: {exc}"
        if args.get("json"):
            return not rep["errors"], srv._json_text(rep)
        note = ""
        if src.startswith(("2.15", "2.16")):
            note = (f"[ITA {src}] 几何按 ITA 实测；本工具门体按原始 2.7.1 建模，"
                    "20px 输入短线可能被误判为穿体。功能验证请用技能里的 ita_probe。\n")
        head = note + (f"2.7.1 体检: {rep['circuit']}  wires={rep['wires']}  "
                       f"components={rep['components']}  errors={len(rep['errors'])}  "
                       f"warnings={len(rep['warnings'])}")
        lines = [head]
        for e in rep["errors"]:
            lines.append("  ERROR " + e)
        for w in rep["warnings"]:
            lines.append("  WARN  " + w)
        if rep["unknown_components"]:
            lines.append("  unknown: " + "、".join(sorted(set(rep["unknown_components"]))))
        return not rep["errors"], "\n".join(lines)

    if name == "circ271_sim":
        f = os.path.abspath(args["file"])
        if not os.path.isfile(f):
            return False, f"文件不存在: {f}"
        guard = srv._circ271_guard(f)
        if guard:
            return False, guard
        try:
            cycles = int(args.get("cycles", 0) or 0)
        except (TypeError, ValueError):
            return False, "cycles 必须是整数"
        if cycles < 0 or cycles > 200000:
            return False, "cycles 需在 0~200000 之间"
        try:
            rep = srv.kit_271.simulate(
                f,
                args.get("circuit", "main"),
                args.get("inputs") or {},
                cycles,
                args.get("clock"),
                args.get("watch") or [],
            )
        except KeyError as exc:
            return False, str(exc)
        except SystemExit as exc:
            return False, str(exc)
        lines = [f"2.7.1 仿真: {rep['circuit']}  clock={rep['clock']}  pins={', '.join(rep['pins'])}"]
        if rep["cycles"]:
            labels = list(rep["cycles"][0]["values"].keys())
            if labels:
                lines.append("cycle  " + "  ".join(labels))
                for row in rep["cycles"]:
                    lines.append(f"{row['cycle']:5d}  " +
                                 "  ".join(str(row["values"].get(k)) for k in labels))
        lines.append("final: " + "  ".join(f"{k}={v}" for k, v in rep["final"].items()))
        if rep["unknown_components"]:
            lines.append("unknown: " + "、".join(sorted(set(rep["unknown_components"]))))
            lines.append("⚠ 含未支持元件（子电路/Adder/Shifter 等），本次仿真结果不完整；"
                         "请先展平子电路或改用对应内核的引擎探针")
            return False, "\n".join(lines)
        return True, "\n".join(lines)

    if name == "circ271_ports":
        f = os.path.abspath(args["file"])
        if not os.path.isfile(f):
            return False, f"文件不存在: {f}"
        guard = srv._circ271_guard(f)
        if guard:
            return False, guard
        try:
            rows = srv.kit_271.ports(f, args.get("circuit", "main"), args.get("component"))
        except SystemExit as exc:
            return False, str(exc)
        return True, srv._json_text(rows)

    return None
