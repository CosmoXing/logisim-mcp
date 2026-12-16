# -*- coding: utf-8 -*-
"""v50 版本工具定义（由 server.py 的 TOOLS 拆出单独保存）。"""

TOOL_NAMES = ['logisim_info', 'circuit_summary', 'circuit_truth_table', 'circuit_verify', 'circuit_test_vector', 'circuit_stats', 'circuit_build', 'circuit_open_gui', 'circ_geometry', 'circ_probe', 'circ_audit', 'circ_sim', 'circ_build', 'circ_seqtest', 'circ_kb', 'circ_appearance']

TOOLS = [{'name': 'logisim_info',
  'description': '探测本机 Logisim-evolution 版本、jar 路径、Java 运行时，以及可用的无头能力。接入后先调这个确认环境。',
  'inputSchema': {'type': 'object', 'properties': {}}},
 {'name': 'circuit_summary',
  'description': '解析 .circ 文件（XML），列出所有电路、引脚（名称/输入输出/位宽）、元件与导线数量。用于在仿真前了解电路接口。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径'}},
                  'required': ['file']}},
 {'name': 'circuit_truth_table',
  'description': '调用 Logisim 无头模式仿真，输出电路真值表。0/1 为确定值，U 为未知，E 为浮空/冲突（通常是漏接线）。行数默认截断到 4096 行（max_rows 可调），输入超过 '
                 '16 个会直接拒绝，避免指数爆炸。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径'},
                                 'timeout': {'type': 'integer', 'description': '超时秒数，默认 180'},
                                 'max_rows': {'type': 'integer', 'description': '真值表最多显示多少行，默认 4096'}},
                  'required': ['file']}},
 {'name': 'circuit_verify',
  'description': '把电路真值表与期望向量逐条比对，返回通过/失败明细。适合验证 AI 自己生成或修改的电路。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'vectors': {'type': 'array',
                                             'description': '期望用例，如 [{"a":0,"b":1,"y":0}] 或 '
                                                            '[{"in":{"a":0,"b":1},"out":{"y":0}}]',
                                             'items': {'type': 'object'}}},
                  'required': ['file', 'vectors']}},
 {'name': 'circuit_test_vector',
  'description': '用 Logisim-evolution 的原生测试向量引擎跑用例（-w，3.9 与 5.0 都支持，解析顺序相同），返回通过/失败计数与失败明细。注意：实测 -w '
                 '每一行都从初始状态重新求值，因此**只能验证组合逻辑**；时序电路请用 circ_sim（网表仿真）。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'circuit_name': {'type': 'string', 'description': '电路名，默认 main'},
                                 'vectors': {'type': 'array',
                                             'description': '用例列表，如 [{"a":0,"b":1,"s":1,"cout":0}]；多位引脚可用整数或 0x 十六进制，表头会自动补 [width]',
                                             'items': {'type': 'object'}}},
                  'required': ['file', 'vectors']}},
 {'name': 'circuit_stats',
  'description': '调用 Logisim 统计电路元件（引脚/门/导线等）数量，用于快速评估复杂度。',
  'inputSchema': {'type': 'object', 'properties': {'file': {'type': 'string'}}, 'required': ['file']}},
 {'name': 'circuit_build',
  'description': '按网表生成可被 Logisim 打开的 .circ 文件（自动布局布线）。spec '
                 '示例：{"file":"D:/x.circ","inputs":["a","b"],"gates":[{"id":"g1","type":"XOR","inputs":["a","b"]}],"outputs":[{"name":"y","from":"g1"}]}；门类型支持 '
                 'AND/OR/NAND/NOR/XOR/XNOR/NOT，每门 1~3 输入。',
  'inputSchema': {'type': 'object',
                  'properties': {'spec': {'type': 'object',
                                          'description': '网表定义，含 file/inputs/gates/outputs'}},
                  'required': ['spec']}},
 {'name': 'circuit_open_gui',
  'description': '用 Logisim 图形界面打开电路（供人工编辑）。注意：GUI 打开后本工具立即返回，不会阻塞。',
  'inputSchema': {'type': 'object', 'properties': {'file': {'type': 'string'}}, 'required': ['file']}},
 {'name': 'circ_geometry',
  'description': '查询元件真实端口偏移与包围盒（v5.0 probe_component 实测，数据源 knowledge.json）。component 支持 '
                 'gate/and[2]/or/not/nand/xor/xnor、dff/tff、splitter[4][west]、mux[4:1]、decoder[3]、register[32]、comparator[3]、ram8/rom32/bitextender、pin/constant/tunnel/clock/led/ground/sub；方括号可省略（and2 '
                 '/ decoder3 同义）；留空返回全表。select 表示选择位宽（n 位 → 2^n 路），width 表示数据位宽。',
  'inputSchema': {'type': 'object',
                  'properties': {'component': {'type': 'string', 'description': '元件名，可省略'},
                                 'select': {'type': 'integer', 'description': 'mux/decoder 的选择位宽（可选）'},
                                 'width': {'type': 'integer',
                                           'description': 'register/comparator/mux 的数据位宽（可选）'}}}},
 {'name': 'circ_probe',
  'description': '用 Logisim 自身的 Java 桥探测任意元件的真实几何：包围盒、端口坐标/位宽、属性表。component 留空则列出所有已加载库与元件名。首次调用会打开 Logisim '
                 'GUI 会话（可复用）。circ_geometry 只覆盖常用元件，TTL/算术库等冷门元件用这个。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径（用于加载库）'},
                                 'component': {'type': 'string',
                                               'description': '元件名，如 Register/Comparator；留空列库'},
                                 'lib': {'type': 'string', 'description': '库名/显示名（可选，重名时用）'},
                                 'attrs': {'type': 'object',
                                           'description': '属性覆盖，如 {"select":"3","width":"32"}'}},
                  'required': ['file']}},
 {'name': 'circ_audit',
  'description': '静态连接体检：解析 .circ 重建网表（支持寄存器/多路选择器/译码器/比较器），报告悬空网络、多驱动冲突、孤立端口、位宽冲突、10px '
                 '断口、元件体重叠。遇到不认识的元件时给出部分结果并标 partial，不再当作成功。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string', 'description': '.circ 文件绝对路径'}},
                  'required': ['file']}},
 {'name': 'circ_sim',
  'description': '网表级时序仿真（可多拍）。读入 .circ 重建网表后按拍推进：每拍先给 cp 一个完整脉冲，再读所有引脚/数码管/LED。用于验证计数器等时序电路（Logisim 的 -w '
                 '每行会重置，不可用）。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string'},
                                 'inputs': {'type': 'object', 'description': '输入引脚取值，如 {"EN":1}'},
                                 'cycles': {'type': 'integer', 'description': '时钟脉冲数，默认 0（上限 200000）'},
                                 'clock': {'type': 'string',
                                           'description': '时钟信号名；留空时自动识别 Clock 组件或名为 cp/clk/clock/ck 的引脚'},
                                 'watch': {'type': 'array',
                                           'items': {'type': 'string'},
                                           'description': '只看这些信号：引脚名、数码管 disp:<标签>、单 LED 用 led、多 LED 用 led:<标签|序号>；留空则全给。未知名字会报错并列出可用信号'}},
                  'required': ['file']}},
 {'name': 'circ_build',
  'description': '声明式生成多电路 .circ（自动布局 + 迷宫布线，不使用隧道）。spec '
                 '示例：{"file":"D:/x.circ","circuits":[{"name":"main","pins":[{"label":"a","dir":"in"},{"label":"y","dir":"out"}],"components":[{"id":"g1","type":"AND","at":[400,300]}],"nets":[{"name":"a","connect":["pin:a","g1.a"]},{"name":"y","connect":["g1.out","pin:y"]}]}]}；元件类型：AND/OR/NAND/NOR/XOR/XNOR/NOT/DFF/TFF/SPLITTER4/SPLITTER4W/SPLITTER3/CONST/DECODER3/SEG7/CLOCK/LED/DISPLAY/GROUND/REGISTER/ADDER/MUX/ROM/TEXT '
                 '或子电路名；引用写法 pin:标签、元件id.端口。MUX 支持 select 位宽（2^select 路），ROM 的 contents 写多行 addr/data 文本（自动转义）；write=true 时 file 必填（目录会自动创建），生成后自动体检。',
  'inputSchema': {'type': 'object',
                  'properties': {'spec': {'type': 'object', 'description': '含 file / circuits 的规格对象'},
                                 'write': {'type': 'boolean', 'description': '是否落盘，默认 true'},
                                 'verify': {'type': 'boolean',
                                            'description': '生成后跑一次 Logisim 真值表，检查是否出现 E/U（组合电路适用）'}},
                  'required': ['spec']}},
 {'name': 'circ_seqtest',
  'description': '时序向量测试（双工程策略，仅 Logisim-evolution 4.x / 5.x）：把文件里的 Clock 换成输入引脚 CP、Hex Digit Display 换成 4 位输出引脚、LED 换成 1 位输出引脚，生成 '
                 '*_seqtest.circ 测试副本，再用 Logisim 本体 `-w` 跑 <set>/<seq> 逐拍向量。适合验证计数器/状态机/带时钟的数据通路（-w '
                 '单行向量只测组合逻辑；circ_sim 是网表近似，两者互补）。3.x 的 -w 不支持 <set>/<seq>/<DC> 且每行重置，会明确拒绝；请用 circ39_run / circ_sim。\n'
                 '用法一：给 header + rows（Logisim -w 原生格式，一拍 = 时钟 0/1 两行，无关输出写 <DC>）；用法二：给 auto = {inputs:{...}, '
                 'cycles:N, expect:[{...},...]} 自动展开成 0/1 行（表头按位宽自动加 [width]，多位值支持整数/0x/二进制）。返回通过/失败行数、失败明细与副本里生成的引脚列名；临时 .vec 用后自动删除。',
  'inputSchema': {'type': 'object',
                  'properties': {'file': {'type': 'string',
                                          'description': '原始 .circ 路径（会生成 *_seqtest.circ 副本）'},
                                 'circuit': {'type': 'string', 'description': '要测试的电路名'},
                                 'header': {'type': 'string',
                                            'description': '向量表头，如 "D0 D1 CLK R[4] <set> <seq>"'},
                                 'rows': {'type': 'array',
                                          'items': {'type': 'string'},
                                          'description': '向量行；一拍 = 时钟 0 一行 + 1 一行；无关输出写 <DC>'},
                                 'auto': {'type': 'object',
                                          'description': '不写 header/rows 时用：{inputs:{引脚:值}, cycles:N, '
                                                         'expect:[{引脚:值},...], clock:时钟列名}；expect '
                                                         '是每拍结束后的期望，只约束时钟=1 的那一行'},
                                 'twin': {'type': 'string', 'description': '测试副本输出路径（默认原名 + _seqtest.circ）'}},
                  'required': ['file', 'circuit']}},
 {'name': 'circ_kb',
  'description': '经验库：action=list 列出已知坑；action=search 按关键词查；action=add 追加一条新经验（title/detail/evidence）。add '
                 '只写入运行时副本（LOCALAPPDATA 或 runtime/kb），不会改仓库里的 '
                 'server/circuit_kit/knowledge.json；要随仓库发布，需手动把条目搬进该文件。',
  'inputSchema': {'type': 'object',
                  'properties': {'action': {'type': 'string', 'enum': ['list', 'search', 'add']},
                                 'keyword': {'type': 'string'},
                                 'id': {'type': 'string', 'description': '条目短 id（可选，默认由标题生成）'},
                                 'title': {'type': 'string'},
                                 'detail': {'type': 'string'},
                                 'evidence': {'type': 'string'}},
                  'required': ['action']}},
 {'name': 'circ_appearance',
  'description': '编辑子电路外观（Logisim 5.0 的 Edit Circuit Appearance）。action=get 读取当前外观；auto '
                 '自动生成左入右出、带名称牌的整齐框体并应用（dry_run=true 只返回 spec，不启动 GUI）；apply 应用自定义 spec；preview 切到外观视图并截图；save 写回 .circ（带备份与校验；XML 兜底也先校验 spec 再落盘）；reset '
                 '恢复默认外观（GUI 支持 default_custom/logisim/classic，XML 支持 logisim/classic）；close 关闭 Logisim 会话；status 查状态。auto 保留实时端口与锚点坐标，避免父电路导线脱开；spec 里的 pin 可用标签或 pin_at '
                 '指定。注意：一旦移动端口，父电路导线不会自动跟随，必须在父电路（通常是 main）里打开Logisim 截图确认每个引脚仍连着线并完成重布，不能只用 '
                 'circ_audit/circ_sim 代替。重排子电路内部（紧凑布局）时：circ-port 的 x/y 是符号坐标、pin 才是内部 Pin 坐标，移动内部 Pin 只需同步 '
                 'pin；不要整块替换 circuit（会丢 a/appear）；lib 编号照抄原文件（触发器 lib=2，写成 4 会报「库4中缺少组件」）；改完用 Logisim 自身 -w '
                 '测试向量（含 <set><seq>）对保存前 .bak 逐行 diff，0 差异才算通过。需要 JDK 21+ 编译 Java 桥（tools/build_bridge.py）。',
  'inputSchema': {'type': 'object',
                  'properties': {'action': {'type': 'string',
                                            'enum': ['get',
                                                     'auto',
                                                     'apply',
                                                     'preview',
                                                     'save',
                                                     'reset',
                                                     'close',
                                                     'status']},
                                 'file': {'type': 'string', 'description': '.circ 文件绝对路径'},
                                 'circuit': {'type': 'string', 'description': '电路名，默认 main'},
                                 'spec': {'type': 'object', 'description': 'apply/preview 使用的外观 spec'},
                                 'layout': {'type': 'object',
                                            'description': 'auto 的排版参数（pitch/margin/nameplate 等）'},
                                 'mode': {'type': 'string', 'description': 'auto/apply: gui（默认）或 xml 兜底'},
                                 'dry_run': {'type': 'boolean', 'description': 'auto 只返回 spec，不应用'},
                                 'out': {'type': 'string', 'description': 'preview 截图输出路径'},
                                 'save': {'type': 'boolean', 'description': 'close 时是否先保存，默认 false'}},
                  'required': ['action', 'file']}}]


def handle(name, args, srv):
    """5.0/通用核心工具的实现保留在 server.py 的 _handle_core 中。"""
    return srv._handle_core(name, args)
