"""数据通路构件库（v6 实测几何）：寄存器 / 加法器 / 多路选择器 / ROM / 数码管 / LED / 文字注释，
外加确定性布线 net()、显式折线 path() 与悬空端点自检 verify_ends()。

用法（在 import lib8/route8 之后）：
    import kit8                      # 给 Board 打补丁
    b = lib8.Board("main")
    ra = b.register((560, 500), "REG_A")
    b.path("CLK", [(340, 380), (340, 770)])
    b.net("总线", mux["out"], ra["D"], rr["D"])
    b.verify_ends(); b.verify_nets(); b.verify_short()

几何全部来自 logisim-evolution 5.0 的 circ_probe / circ_geometry 实测，并经
真实引擎 -w 时序向量回归（实验九 50 行全过）。
"""
import lib8
import route8
from lib8 import Board

GRID = lib8.GRID

# ---------------------------------------------------------------- 实测几何
REGISTER_PORTS = {"D": (0, 30), "en": (0, 50), "clk": (0, 70),
                  "clr": (30, 90), "Q": (60, 30)}
REGISTER_BODY = (0, 0, 60, 90)

ADDER_PORTS = {"A": (-40, -10), "B": (-40, 10), "S": (0, 0),
               "Cin": (-20, -20), "Cout": (-20, 20)}
ADDER_BODY = (-40, -20, 0, 20)

MUX2_PORTS = {"in0": (-30, -10), "in1": (-30, 10), "sel": (-20, 20), "out": (0, 0)}
MUX2_BODY = (-30, -20, 0, 20)

ROM_PORTS = {"A": (0, 10), "Q": (240, 60)}
ROM_BODY = (0, 0, 240, 160)          # addrWidth<=4 时 240x160（14/32 位才是 240x220）

HDD_PORTS = {"p": (0, 0)}
HDD_BODY = (-20, -90, 55, 0)          # 数码管在引脚上方；下沿 = 引脚所在行，导线沿此行接入

LED_PORTS = {"p": (0, 0)}
LED_BODY = (0, -10, 20, 10)


# ---------------------------------------------------------------- 元件
def register(b, loc, label="", width=4):
    """带使能与异步清零的寄存器：D(0,30) en(0,50) clk(0,70) clr(30,90) Q(60,30)。"""
    w = f'<a name="width" val="{int(width)}"/>' if int(width) != 1 else ""
    lab = f'<a name="label" val="{label}"/>' if label else ""
    xml = (f'    <comp lib="{lib8.LIB_MEM}" loc="({loc[0]},{loc[1]})" name="Register">'
           f'{w}<a name="trigger" val="rising"/>{lab}</comp>\n')
    return b._add(xml, loc, dict(body=REGISTER_BODY, ports=REGISTER_PORTS))


def adder(b, loc, width=4, label=""):
    """加法器：A(-40,-10) B(-40,10) S(0,0) Cin(-20,-20) Cout(-20,20)，loc = 输出脚。"""
    lab = f'<a name="label" val="{label}"/>' if label else ""
    xml = (f'    <comp lib="{lib8.LIB_ARITH if hasattr(lib8, "LIB_ARITH") else "3"}" '
           f'loc="({loc[0]},{loc[1]})" name="Adder">'
           f'<a name="width" val="{int(width)}"/>{lab}</comp>\n')
    return b._add(xml, loc, dict(body=ADDER_BODY, ports=ADDER_PORTS))


def mux2(b, loc, width=4, label=""):
    """二选一多路选择器（总线数据选择）：in0(-30,-10) in1(-30,10) sel(-20,20) out(0,0)。"""
    lab = f'<a name="label" val="{label}"/>' if label else ""
    xml = (f'    <comp lib="{lib8.LIB_PLEXER if hasattr(lib8, "LIB_PLEXER") else "2"}" '
           f'loc="({loc[0]},{loc[1]})" name="Multiplexer">'
           f'<a name="width" val="{int(width)}"/><a name="select" val="1"/>{lab}</comp>\n')
    return b._add(xml, loc, dict(body=MUX2_BODY, ports=MUX2_PORTS))


def rom(b, loc, addr_w=3, data_w=4, contents="", label=""):
    """标准 ROM：A(0,10) Q(240,60)。contents 写 addr/data: a d + 十六进制值列表。"""
    lab = f'<a name="label" val="{label}"/>' if label else ""
    body = ROM_BODY if int(addr_w) <= 4 else (0, 0, 240, 220)
    xml = (f'    <comp lib="{lib8.LIB_MEM}" loc="({loc[0]},{loc[1]})" name="ROM">'
           f'<a name="addrWidth" val="{int(addr_w)}"/><a name="dataWidth" val="{int(data_w)}"/>'
           f'<a name="line" val="single"/><a name="misaligned" val="false"/>'
           f'<a name="contents" val="{contents}"/>{lab}</comp>\n')
    return b._add(xml, loc, dict(body=body, ports=ROM_PORTS))


def hexdisp(b, loc, label=""):
    """4 位十六进制数码管，数据口在 loc（引脚在显示体下方，导线从下往上接）。"""
    lab = (f'<a name="label" val="{label}"/><a name="labelvisible" val="true"/>'
           if label else "")
    xml = (f'    <comp lib="{lib8.LIB_IO}" loc="({loc[0]},{loc[1]})" '
           f'name="Hex Digit Display">'
           f'<a name="decimalPoint" val="false"/>{lab}</comp>\n')
    return b._add(xml, loc, dict(body=HDD_BODY, ports=HDD_PORTS))


def led(b, loc, label=""):
    """LED 指示灯，端口在 loc，显示体在右侧。"""
    lab = f'<a name="label" val="{label}"/>' if label else ""
    xml = (f'    <comp lib="{lib8.LIB_IO}" loc="({loc[0]},{loc[1]})" name="LED">'
           f'{lab}</comp>\n')
    return b._add(xml, loc, dict(body=LED_BODY, ports=LED_PORTS))


def text(b, loc, s, size=16, bold=True, halign="left"):
    """文字注释（lib=Base）。中文可以正常显示；电路名/元件标签请用 ASCII。"""
    font = f"SansSerif bold {size}" if bold else f"SansSerif plain {size}"
    b.comps.append(
        f'    <comp lib="{lib8.LIB_BASE}" loc="({loc[0]},{loc[1]})" name="Text">'
        f'<a name="text" val="{s}"/><a name="font" val="{font}"/>'
        f'<a name="color" val="#000000"/><a name="halign" val="{halign}"/>'
        f'<a name="valign" val="base"/></comp>\n')
    b._blocked_cache = None
    return loc


def tff(b, loc, label=""):
    """T 触发器（classic 外观）：T(-40,20) CLK(-40,0) Q(0,0) NQ(0,20) R(-10,30) S(-30,30)。"""
    lab = f'<a name="label" val="{label}"/>' if label else ""
    xml = (f'    <comp lib="{lib8.LIB_MEM}" loc="({loc[0]},{loc[1]})" name="T Flip-Flop">'
           f'<a name="trigger" val="rising"/><a name="appearance" val="classic"/>{lab}</comp>\n')
    return b._add(xml, loc, dict(body=lib8.dff_geom()["body"],
                                 ports={"T": (-40, 20), "CLK": (-40, 0), "Q": (0, 0),
                                        "NQ": (0, 20), "R": (-10, 30), "S": (-30, 30)}))


_orig_splitter = Board.splitter


def splitter(b, loc, fanout=4, facing="east"):
    """分线器（appear=center）。west 朝向只镜像 x：b0 仍在最上（-10*(n//2) 起步）。
    资料里「west 位口在总线下方」是 appear=left 的情形，别混用。"""
    return _orig_splitter(b, loc, fanout, facing)


# ---------------------------------------------------------------- 布线
def _tracks(lo, hi, span=260):
    ts = list(range(int(lo) - span, int(hi) + span + 1, GRID))
    mid = (int(lo) + int(hi)) // 2
    ts.sort(key=lambda t: abs(t - mid))
    return ts


def _cands(q, p):
    """候选折线：直线 / 两种 L / 竖直、水平通道的 Z（通道由近及远）。"""
    if q[0] == p[0] or q[1] == p[1]:
        yield [q, p]
    yield [q, (p[0], q[1]), p]
    yield [q, (q[0], p[1]), p]
    for t in _tracks(min(q[0], p[0]), max(q[0], p[0])):
        yield [q, (t, q[1]), (t, p[1]), p]
    for t in _tracks(min(q[1], p[1]), max(q[1], p[1])):
        yield [q, (q[0], t), (p[0], t), p]


def path(b, name, pts):
    """显式折线布线：逐段轴对齐，过 route8 严格自检（共线重叠/端点压线/压引脚）。"""
    b.w(name, pts)


def net(b, name, *pts):
    """确定性布线：把若干端点并进同一网络。每条候选折线先过严格自检再落地，
    全部候选失败时抛错并附最后一次的失败原因（比裸 A* 稳，不会把拐角压在别的网上）。"""
    pts = [p for p in pts if p is not None]
    if len(pts) < 2:
        raise RuntimeError(f"[{b.name}] {name} 至少要两个端点")
    verts = [pts[0]]
    for p in pts[1:]:
        order = sorted(verts, key=lambda q: abs(q[0] - p[0]) + abs(q[1] - p[1]))
        done, last = False, None
        for q in order:
            for c in _cands(q, p):
                try:
                    b.w(name, c)
                except RuntimeError as e:
                    last = e
                    continue
                verts.extend(c)
                done = True
                break
            if done:
                break
        if not done:
            raise RuntimeError(f"[{b.name}] {name} 布不到 {p}\n   {last}")
    b._net_terms.setdefault(name, set()).update(pts)


def verify_ends(b):
    """悬空端点自检：每个导线端点必须是 元件端口 / 同网另一段的端点（拐角）/
    落在同网线段上（T 接）。抓「画到半空的线」。"""
    ports = {(gx * GRID, gy * GRID) for (gx, gy) in b.all_ports}
    bad = []
    for name, segs in b.nets.items():
        if name == "_poly":
            continue
        ends = {}
        for (x1, y1, x2, y2) in segs:
            for p in ((x1, y1), (x2, y2)):
                ends[p] = ends.get(p, 0) + 1
        for p, cnt in ends.items():
            if p in ports or cnt >= 2:
                continue
            on = any((y1 == y2 == p[1] and min(x1, x2) < p[0] < max(x1, x2))
                     or (x1 == x2 == p[0] and min(y1, y2) < p[1] < max(y1, y2))
                     for (x1, y1, x2, y2) in segs)
            if not on:
                bad.append((name, p))
    if bad:
        raise RuntimeError(f"[{b.name}] 悬空导线端点：" +
                           "; ".join(f"{n}@{p}" for n, p in bad[:8]))
    return True


# ---------------------------------------------------------------- 打补丁
Board.register = register
Board.adder = adder
Board.mux2 = mux2
Board.rom = rom
Board.hexdisp = hexdisp
Board.led2 = led
Board.text_note = text
Board.tff = tff
Board.splitter = splitter
Board.path = path
Board.net = net
Board.verify_ends = verify_ends
