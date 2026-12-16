"""时序向量测试（双工程策略）：把 Clock/数码管/LED 换成引脚生成测试副本，
再用 Logisim 本体 `-w` 跑 `<set>/<seq>` 时序向量。

背景：Logisim 的 `-w` 每行会重置状态，单行向量只能测组合逻辑；但只要把时钟列写成
0→1 的一对行（clk=0 / clk=1）并用 <set>/<seq> 标注执行顺序，就是真正的逐拍时序测试。
交付件保留 Clock 与 Hex Digit Display（演示友好），测试副本把它们换成可驱动的引脚。

向量行格式（与 Logisim -w 一致）：
    表头：列名 [位宽]，如 "D0 D1 CLK R[4] <set> <seq>"
    数据：每行 = 各列值 + set 序号 + seq 序号；无关输出列写 <DC>
    一拍 = clk=0 一行 + clk=1 一行；时钟列 0→1 即一个上升沿
"""

import os
import re
import subprocess

_PIN = ('<comp lib="{lib}" loc="{loc}" name="Pin">'
        '<a name="type" val="{kind}"/><a name="facing" val="{face}"/>'
        '{width}<a name="label" val="{label}"/></comp>')


def make_twin(circ_path, out_path=None):
    """生成测试副本。返回 (副本路径, {"clocks": [列名], "displays": [...], "leds": [...], "circuits": {...}})。

    变换（loc 不变，父电路连线不受影响；计数器按电路各自计）：
      Clock             → 输入引脚 CP / CP2 / CP3 …（facing=east）
      Hex Digit Display → 4 位输出引脚，列名取其 label，否则 DISP1…
      LED               → 1 位输出引脚，列名取其 label，否则 LED1…
    注意：一次匹配要么是自闭合标签，要么是成对标签，绝不二次替换。
    """
    text = open(circ_path, encoding="utf-8").read()
    out_path = out_path or re.sub(r"\.circ$", "", circ_path) + "_seqtest.circ"
    info = {"clocks": [], "displays": [], "leds": [], "circuits": {}}

    # Pin 只在声明了 <tool name="Pin"> 的库（Wiring）里存在；副本里替换出来的引脚
    # 必须写进那个库号，照抄原件的 lib（I/O=6）会报“库6中缺少组件Pin”。
    m_pin_lib = re.search(r'<lib\b[^>]*name="(\d+)"[^>]*>\s*<tool name="Pin"', text)
    pin_lib = m_pin_lib.group(1) if m_pin_lib else "0"

    def _loc(comp):
        m = re.search(r'loc="\((-?\d+),(-?\d+)\)"', comp)
        return f"({m.group(1)},{m.group(2)})" if m else "(0,0)"

    def _label(comp, prefix, idx):
        m = re.search(r'<a name="label" val="([^"]*)"', comp)
        if m and m.group(1).strip() and re.fullmatch(r"[A-Za-z_]\w*", m.group(1).strip()):
            return m.group(1).strip()
        return f"{prefix}{idx}"

    def _sub(kind, m, counters):
        comp = m.group(0)
        prefix = {"clock": "CP", "display": "DISP", "led": "LED"}[kind]
        counts = counters[kind]
        counts[0] += 1
        name = _label(comp, prefix, counts[0])
        info[{ "clock": "clocks", "display": "displays", "led": "leds"}[kind]].append(name)
        width = '<a name="width" val="4"/>' if kind == "display" else ""
        return _PIN.format(lib=pin_lib, loc=_loc(comp),
                           kind="input" if kind == "clock" else "output",
                           face="east" if kind == "clock" else "west",
                           width=width, label=name)

    # 逐电路处理：跨电路的 Port 名互不影响，同一电路内按序编号
    marks = [(m.group(1), m.start(), m.end()) for m in re.finditer(
        r'<circuit name="([^"]+)">', text)]
    ends = [text.index("</circuit>", st) for _, st, _ in marks]
    out, pos = [], 0
    for (cname, st, tag_end), en in zip(marks, ends):
        out.append(text[pos:st])
        seg = text[st:en + len("</circuit>")]
        counters = {"clock": [0], "display": [0], "led": [0]}
        circ_cols = {"clocks": [], "displays": [], "leds": []}
        for kind in ("clock", "display", "led"):
            comp_name = {"clock": "Clock", "display": "Hex Digit Display",
                         "led": "LED"}[kind]
            pattern = re.compile(
                r'<comp\b[^>]*name="' + comp_name + r'"[^>]*(?:/>|>.*?</comp>)', re.S)

            def _cb(m, kind=kind, counters=counters, circ_cols=circ_cols):
                comp = m.group(0)
                prefix = {"clock": "CP", "display": "DISP", "led": "LED"}[kind]
                counts = counters[kind]
                counts[0] += 1
                name = _label(comp, prefix, counts[0])
                col_key = {"clock": "clocks", "display": "displays", "led": "leds"}[kind]
                info[col_key].append(name)
                circ_cols[col_key].append(name)
                width = '<a name="width" val="4"/>' if kind == "display" else ""
                return _PIN.format(lib=pin_lib, loc=_loc(comp),
                                   kind="input" if kind == "clock" else "output",
                                   face="east" if kind == "clock" else "west",
                                   width=width, label=name)

            seg = pattern.sub(_cb, seg)
        info["circuits"][cname] = circ_cols
        out.append(seg)
        pos = en + len("</circuit>")
    out.append(text[pos:])
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(out))
    return out_path, info


def auto_rows(cycles, inputs, clock="CP", expect=None):
    """生成 clk 0/1 成对的向量行。inputs: 每拍输入（保持不变）；expect: 每拍期望输出 dict。"""
    keys = sorted(inputs)
    rows, n = [], 0
    for i in range(cycles):
        for clk in ("0", "1"):
            n += 1
            vals = [str(inputs[k]) for k in keys] + [clk]
            if expect is not None:
                vals += [str(expect[i].get(k, "<DC>")) for k in sorted(expect[i])]
            rows.append((keys + ([clock] if clock else []),
                         vals, n))
    return rows


def write_vec(path, header, rows):
    """rows: [字符串行] 或 [(列名们, 值们, seq)]。set 列统一按 1 处理。"""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header + "\n")
        for r in rows:
            fh.write((r if isinstance(r, str) else
                      " ".join(list(r[1]) + ["1", str(r[2])])) + "\n")


def parse_result(txt):
    """从 -w 输出里解析 通过/失败 行数；没有则 (None, None)。"""
    txt = txt.decode("utf-8", "ignore") if isinstance(txt, (bytes, bytearray)) else txt
    m = re.search(r"通过：(\d+)，失败：(\d+)", txt)
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))


def failures(txt):
    """失败明细（第几行、哪个信号、实际值），最多 20 条。"""
    txt = txt.decode("utf-8", "ignore") if isinstance(txt, (bytes, bytearray)) else txt
    out, cur = [], None
    for ln in txt.splitlines():
        m = re.match(r"^(\d+)\s*$", ln)
        if m:
            cur = int(m.group(1))
            continue
        m = re.match(r"^\s{2}(\S+) = (\S+)", ln)
        if m and cur is not None:
            out.append(f"第 {cur} 行: {m.group(1)} = {m.group(2)}")
    return out[:20]


def _failures(txt):  # 兼容旧名
    return failures(txt)
