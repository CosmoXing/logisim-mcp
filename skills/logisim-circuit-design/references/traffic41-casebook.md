# 4.1 交通灯 casebook：双向独立预置 + 倒计时 + 黄闪

> 实测环境：Logisim-evolution 4.1.0（`source="4.1.0"`），1 kHz 仿真频率。
> 目标电路 9 个：`MAIN / PRE / CNT / DET / FSM / DIV / LAMP / ART_ROAD / ART_FRAME`，
> 双时钟（1 Hz 秒脉冲 + 4 Hz 黄闪），4 组拨码、6 路灯光、2 位数码管。
> 相关结构化坑：`v41-dff-appearances`、`v41-register-en`、`v41-comparator-unsigned`、
> `v41-tunnel-width`、`v41-dip-splitter-order`、`v41-clock-ticks`、`v41-headless-state-shot`。

## 1. 需求拆成电路

题面是“双向独立预置时长的十字路口”，容易在“预置的是绿灯还是总时长”上理解错。
本次采用的语义是：**拨码值 = 该方向总通行时间，最后 5 秒黄灯闪，绿灯 = 预置 − 5**。
例如东西拨 25，就是绿 20 秒 + 黄 5 秒；如果老师要求“绿 25 + 黄 5”，把预置拨 30 即可。
这个语义先和需求方对齐，再画状态图，能省掉后面大量返工。

| 模块 | 职责 |
|---|---|
| PRE | 2 个 4 位 2:1 MUX：东西/南北各存两个预置，`sel` 选当前方向 |
| CNT | 两个 4 位 BCD 寄存器倒计时；`+1111` 实现减 1；9→0 借位；同步装载；`started` 标志；未启动时显示直通预置 |
| DET | 3 个比较器：`T==0`、`U≤6`、`U≤1`，与 `started` 组合出 `five` / `one` |
| FSM | 2 个 DFF：`Q1=方向`、`Q0=黄灯`；`D0=¬Q0·five + Q0·¬one`；`D1=Q1⊕(Q0·one)`；`sel=D1`，`load=Q0·one` |
| DIV | 2 个 DFF 二分频再二分频，4 Hz → 1 Hz 方波，供黄灯闪 |
| LAMP | 红=`¬active`；绿=`active·¬yellow`；黄=`active·yellow·flash`，六路输出由 4 组灯复用 |
| ART_ROAD / ART_FRAME | 纯图形子电路：大路口、四向斑马线、显示框，不含逻辑 |

状态机只有 4 个状态，直接用两个 DFF 写次态，比用计数器译码更好查：
东西绿 → 东西黄 → 南北绿 → 南北黄 → 东西绿。`load` 只在“黄灯且剩 1 秒”时有效，
装载的是**下一个方向**的预置值；`sel` 用次态方向，保证切换当拍显示就刷新。

## 2. 4.1 实测几何（本项目真正用到的）

| 元件 | 端口（相对 `loc`） |
|---|---|
| DFF（`appearance=logisim_evolution`） | D(-10,10) CLK(-10,50) Q(50,10) ~Q(50,50) R(20,60) S(20,0)，框 60×60 |
| DFF（`appearance=classic`） | D(-40,20) CLK(-40,0) Q(0,0) ~Q(0,20) R(-10,30) S(-30,30) |
| Register | Q(60,30) D(0,30) EN(0,50) CLK(0,70) CLR(30,90)，框 60×90；EN/CLR 高有效 |
| MUX 2:1 | in0(-30,-10) in1(-30,10) sel(-20,20) out(0,0) |
| Adder | A(-40,-10) B(-40,10) S(0,0) Cin(-20,-20) |
| Comparator | A(-40,-10) B(-40,10) gt/eq/lt(0,-10/0/+10)；倒计时必须 `mode=unsigned` |
| Tunnel | 端口就是 `loc`；4 位总线必须写 `width=4` |
| DipSwitch(4, south) | 端口 #0..#3 在 `loc.x+60..+90`，从左到右；`number=4` |
| Splitter(4, 默认) | 总线(0,0)，b0..b3 在 (20,-40..-10)；b0 在最上/最右一侧 |
| Hex Digit Display | 数据口就是 `loc`，固定 4 位；小数点口 (20,0) |
| Button | 端口就是 `loc`；按下为 1 |

子电路实例仍是 4.1 的固定规则：输入 `loc.x-220`、输出 `loc.x`、20px 间距、
高 `20*max(入,出)+20`；实例不写 `lib`。

## 3. 这次用的工具链

这些工具是项目内 `_dev/tools41/` 的脚本，不是随包脚本；模式可以直接复用。

| 工具 | 作用 |
|---|---|
| `circ41gen.py` | Board/Comp/Project：生成 `.circ`、子电路实例、隧道、分线器；并查集连通性、短路、穿体、端口落点自检（隧道按虚拟网络合并） |
| `gen_mods.py` + `counter.py` | 生成 PRE/DET/FSM/DIV/LAMP 与 CNT 模块 |
| `main_builder.py` / `main_layout.py` | 生成竖排 MAIN、MAIN_TEST，放四组灯、路口/斑马线、显示框 |
| `Attrs.java` / `Factories.java` | 4.1 内核无头导出元件属性与库工厂，用来核对 `appearance`、`number`、`bitN` 等属性名 |
| `Render41.java` | 静态渲染某个电路为 PNG |
| `Render41Run.java` | 推进时钟到指定拍后渲染 |
| `Seq.java` | MAIN_TEST 的时序断言台：复位、装载、递减、黄灯、切向、预置独立、循环 |
| `MainShots.java` | **真实 MAIN** 上设置 DIP、推进 1 Hz/4 Hz、按“显示值 + 方向灯”停住并渲染，报告图 8~11 的来源 |
| `make_diagrams.py` | PIL 画报告示意图（系统框图、预置切换、状态图、CNT 结构） |

最有用的是 `MainShots` 的思路：**不用输入引脚，也不改交付文件**，直接在真实 MAIN 上
用反射改拨码值、用 `toggleClocks()` 推进，截图里保留拨码/时钟/按钮。

```java
CircuitState cs = CircuitState.createRootState(project, circ, Thread.currentThread());
Propagator prop = cs.getPropagator();
prop.propagate();

// DIP：InstanceState.getData() 的私有 int Value，位序可能与面板相反
Object data = cs.getInstanceState(dip).getClass().getMethod("getData").invoke(ins);
Field f = data.getClass().getDeclaredField("Value");
f.setAccessible(true);
f.setInt(data, rev4(value));
cs.markComponentAsDirty(dip);
prop.propagate();

// 推进时钟（1 kHz 下 1 Hz=500/500 ticks，4 Hz=125/125）
for (int i = 0; i < ticks; i++) if (prop.toggleClocks()) prop.propagate();

// 渲染必须 setShowState(true)，否则 LED 全是灭的
ComponentDrawContext ctx = new ComponentDrawContext(null, circ, cs, g, g);
ctx.setShowState(true);
```

停图条件不能只看数码管：南北倒计时也会经过 35、25 这类值，必须同时判断
**当前方向绿灯**（或目标黄灯）所在的 LED 坐标，否则会截到另一方向的同值画面。

## 4. 八条坑（都在这套电路里踩过）

**T1 库索引不是固定的。**
4.1 官方保存常用 Wiring0/Gates1/Plexers2/Arithmetic3/Memory5/I/O6/Base9，
但手写 0~6（Memory4/I/O5/Base6）同样能加载——`<lib name>` 是映射键，组件按 name 找库。
不要按“4.1 一定是 5/6/9”去改 `lib` 数字；先读文件自己的 `<lib>` 表。

**T2 触发器有两套外观。**
不写 `appearance` 时是 60×60 的 evolution 外观，端口在 `D(-10,10) CLK(-10,50)`；
写 `classic` 才是 5.0 的 `D(-40,20) CLK(-40,0)`。两套都能加载，混用才会“线全错”。
本项目统一用 evolution，FSM/CNT/DIV 全按 60×60 表接线。

**T3 Register 的 EN 是高有效，CLK 与 CLR 分列。**
最初把 EN 当低有效、CLR 接到 EN，计数器一直保持初值。按
`EN(0,50) CLK(0,70) CLR(30,90)` 重接后正常；验证时看 Q 是否逐拍变化，不要只看线连上了。

**T4 Comparator 默认有符号。**
倒计时 9 被当成 −7，`U≤6` 误真，黄灯提前。所有比较 BCD/秒数的比较器都写
`mode=unsigned`。

**T5 隧道传总线必须写位宽。**
4 位总线隧道只写 `label` 会被当 1 位，表现为恒 0/U。每个同名端点都写
`<a name="width" val="4"/>`。

**T6 拨码 + 分线器的位序。**
Splitter 的 `bitN` 决定该分支取总线哪一位；本项目竖直布局里 b0 在最右、b3 在最左，
拨码 #0 在最左正好接 b3。要让左边开关权重 8、右边权重 1，必须
`bit0=0 bit1=1 bit2=2 bit3=3`。反过来写（`bit0=3..bit3=0`）连线全通、仿真也能跑，
但拨 25 实际是 50、拨 35 实际是 70——只有对照数码管才能发现。
DIP 运行时 `Value` 的位序还可能与面板相反，用 `rev4()` 设值后再用显示值回归。

**T7 时钟参数是 tick 数，不是赫兹。**
工程 `simulationFrequency=1000` 时，1 Hz 写 `high=500 low=500`，4 Hz 写 `125/125`。
写 `high=1 low=1` 会变成 500 Hz。双时钟电路里两个 Clock 的 label 要能区分（如 CLK1/CLK4）。

**T8 测试副本与交付文件分开。**
交付 MAIN 用 DIP + Clock；逐拍断言用另存的 MAIN_TEST：同位置换成输入 Pin（EWt/EWu/NSt/NSu、
CLK1/CLK4/RESET），其余网络不变。报告截图必须回到真实 MAIN 拍，图里不能出现测试引脚。
两边的显示值/灯态要一致；截图前先做一次“拨码→显示”对照。

## 5. 验证与报告截图

最终 8 项断言全部通过（东西 25 / 南北 55）：

| # | 场景 | 结果 |
|---|---|---|
| 1 | 复位/上电显示预置 | 25，灯态正确 |
| 2 | 每秒减 1，连续 5 拍 | 20，无跳数 |
| 3 | 剩 5 秒进黄灯 | 05，绿灯灭 |
| 4 | 黄灯 1 Hz 闪 | 亮灭交替 |
| 5 | 归零切南北 | 55，南北绿 |
| 6 | 南北运行中改东西 35 | 南北 52 不受影响 |
| 7 | 南北到 01 | 01，南北黄闪 |
| 8 | 切回东西并装载新值 | 35，继续 3 拍到 32 |

报告里 4 张测试图（25 / 05 / 55 / 35）全部由 `MainShots` 在真实 MAIN 上生成：
设置 DIP → 推进时钟 → 按显示值 + 方向灯停住 → `setShowState(true)` 渲染。
这样图里有拨码、时钟、按钮和真实灯态，和老师打开文件看到的一致。

交付前按这个顺序过一遍：

1. `circ41_check` 加载两个 `.circ`，0 报错；
2. 拨码逐位验证：1000/0100/0010/0001 → 显示 8/4/2/1；
3. 预置 25/55 跑一轮，确认 25→05→55→35 的切换点和黄闪；
4. 真实 MAIN 截图四张，检查图中无输入引脚、无 E/U；
5. 报告图文里的数值与截图逐项对照，避免“表里 35、图里 53”。
