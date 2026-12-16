# -*- coding: utf-8 -*-
"""v41 版本工具定义（由 server.py 的 TOOLS 拆出单独保存）。"""

TOOL_NAMES = ['circ41_check', 'circ41_ports']

TOOLS = [{'name': 'circ41_check',
  'description': '用 Logisim-evolution 4.1 内核（无头）真实加载 .circ：返回加载错误、主电路与电路清单。4.1 的库索引是 '
                 'Wiring0/Gates1/Plexers2/Arithmetic3/Memory5/I/O6/Base9，子电路符号固定 220 宽、20px '
                 '间距；交付前用这个工具确认文件真能打开。需要 4.1 jar（LOGISIM41_JAR / logisim.local.json 的 logisim41_jar / '
                 '系统常见安装位置自动搜索）。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径'}},
                  'required': ['file']}},
 {'name': 'circ41_ports',
  'description': '用 4.1 内核读取元件的真实端口坐标与包围盒（factory 留空列全部）。用途：核对生成的连线是否落在端口上、子电路实例是否按 220 宽/20px '
                 '间距排布、元件体是否压线。返回每行形如 name@(x,y) bounds=(x,y): w,h : #0=(x,y) w1OUT ...',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'circuit': {'type': 'string', 'description': '电路名，默认 main'},
                                 'factory': {'type': 'string',
                                             'description': "精确工厂名（如 'AND Gate'、'HA'、'Register'）；留空=全部"},
                                 'mode': {'type': 'string',
                                          'enum': ['ports', 'bounds'],
                                          'description': 'ports=端口+包围盒（默认）；bounds=只要包围盒'}},
                  'required': ['file']}}]


def handle(name, args, srv):
    """4.1 内核探针（真实加载 / 端口包围盒）。"""
    import os
    import subprocess

    f = os.path.abspath(args["file"])
    if not os.path.isfile(f):
        return False, f"文件不存在: {f}"
    try:
        if name == "circ41_check":
            out = srv.kit_41.check(f)
        else:
            cn = args.get("circuit", "main") or "main"
            if (args.get("mode") or "ports") == "bounds":
                out = srv.kit_41.bounds(f, cn)
            else:
                out = srv.kit_41.ports(f, cn, args.get("factory", "") or "")
    except RuntimeError as exc:
        return False, str(exc)
    except subprocess.TimeoutExpired:
        return False, "4.1 探针超时"
    return True, out.strip()
