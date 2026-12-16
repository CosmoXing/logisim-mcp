# -*- coding: utf-8 -*-
"""按 Logisim 版本分开保存的 MCP 工具定义与处理器。

每个版本一个模块（schema + 专属 handler），互不混放：

| 模块 | 版本 | 工具 |
|---|---|---|
| v50.py | 5.0 / 3.9 通用层 | logisim_info、circuit_*、circ_*（生成/体检/仿真/外观/经验库） |
| v271.py | 2.7.1 / ITA 2.15·2.16 | circ271_check / circ271_sim / circ271_ports |
| v39.py | 3.9 | circ39_check / circ39_save / circ39_run / circ39_debug |
| v40.py | 4.0 | circ40_check / circ40_ports / circ40_save |
| v41.py | 4.1 | circ41_check / circ41_ports |

server.py 只保留公共引擎（环境探测、真值表/向量、外观、MCP 主循环），
通过本包按名字分派到对应版本模块；工具名与顺序保持不变（单一 logisim 入口）。
"""

from . import v50, v271, v39, v41, v40

# 顺序与旧版 server.py 的 TOOLS 完全一致：core → 2.7.1 → 3.9 → 4.1 → 4.0
_MODULES = (v50, v271, v39, v41, v40)

TOOLS = []
for _m in _MODULES:
    TOOLS.extend(_m.TOOLS)

_MODULE_BY_TOOL = {}
for _m in _MODULES:
    for _name in _m.TOOL_NAMES:
        _MODULE_BY_TOOL[_name] = _m

VERSION_MODULES = {
    "5.0": v50,
    "2.7.1": v271,
    "2.15": v271,
    "2.16": v271,
    "3.9": v39,
    "4.0": v40,
    "4.1": v41,
}


def dispatch(name, args, srv):
    """按工具名分派到所属版本模块；未知工具返回 None。"""
    mod = _MODULE_BY_TOOL.get(name)
    if mod is None:
        return None
    return mod.handle(name, args, srv)
