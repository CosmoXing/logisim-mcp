# -*- coding: utf-8 -*-
"""v40 版本工具定义（由 server.py 的 TOOLS 拆出单独保存）。"""

TOOL_NAMES = ['circ40_check', 'circ40_ports', 'circ40_save']

TOOLS = [{'name': 'circ40_check',
  'description': '用 Logisim-evolution 4.0 内核（无头）真实加载 .circ：返回加载错误、主电路与电路清单。4.0 的库索引是 '
                 'Wiring0/Gates1/Memory2/I/O3/Base4，toolbar 里的 <tool> 必须带 lib 属性；元件几何与 5.0 '
                 '经典布局一致（子电路动态宽度、10px 间距）。交付前用这个工具确认文件真能打开。需要 4.0 jar（LOGISIM40_JAR / logisim.local.json 的 '
                 'logisim40_jar / 系统常见安装位置自动搜索）。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径'}},
                  'required': ['file']}},
 {'name': 'circ40_ports',
  'description': '用 4.0 内核读取元件的真实端口坐标与包围盒（factory 留空列全部）。用途：核对生成的连线是否落在端口上、子电路实例是否按经典布局（30 宽/10px '
                 '间距）排布、元件体是否压线。返回每行形如 name@(x,y) bounds=(x,y): w,h : #0=(x,y) w1OUT ...',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'circuit': {'type': 'string', 'description': '电路名，默认 main'},
                                 'factory': {'type': 'string',
                                             'description': "精确工厂名（如 'AND Gate'、'HA'、'Register'）；留空=全部"},
                                 'mode': {'type': 'string',
                                          'enum': ['ports', 'bounds'],
                                          'description': 'ports=端口+包围盒（默认）；bounds=只要包围盒'}},
                  'required': ['file']}},
 {'name': 'circ40_save',
  'description': '用 4.0 内核重新加载并保存 .circ，产出原生 4.0 格式（source=4.0.0、库索引改成 0~4、toolbar/mappings 的 tool 带 lib '
                 '属性）。out 省略时写成 <原名>-40.circ。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'out': {'type': 'string', 'description': '输出路径（可选）'}},
                  'required': ['file']}}]


def handle(name, args, srv):
    """4.0 内核探针（真实加载 / 端口包围盒 / 重存）。"""
    import os
    import subprocess

    f = os.path.abspath(args["file"])
    if not os.path.isfile(f):
        return False, f"文件不存在: {f}"
    try:
        if name == "circ40_check":
            out = srv.kit_40.check(f)
        elif name == "circ40_save":
            out = srv.kit_40.save(f, args.get("out", "") or "")
        else:
            cn = args.get("circuit", "main") or "main"
            if (args.get("mode") or "ports") == "bounds":
                out = srv.kit_40.bounds(f, cn)
            else:
                out = srv.kit_40.ports(f, cn, args.get("factory", "") or "")
    except RuntimeError as exc:
        return False, str(exc)
    except subprocess.TimeoutExpired:
        return False, "4.0 探针超时"
    return True, out.strip()
