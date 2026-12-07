# EVE 米白针织长袖与炭黑高腰短裤 · V3 完整制作流程

这份记录对应 `EVE09-IvoryJersey-Source.zip` 中的两件衣服，目标为《剑星》EVE 初始套装 `CH_P_EVE_09`。下面按实际制作顺序写出输入、操作、关键参数、返工和检查结果。要看外观先打开 `Gates/C-studio-front.png` 和 `Gates/C-studio-back.png`。想判断质感来自哪里，把 `Gates/A5-rear-welts.png` 的灰模袋口和 `Gates/C-twill-macro.png` 的最终布面并排打开。

| 包内入口 | 可以核对什么 |
| --- | --- |
| `V3-制作与质检.md` | 成品一览、各项指标、已知接触和测试边界 |
| `Workflow/Build/` | 本次制作使用的裁片、布料、UV、烘焙、着色、绑定、渲染和动作检测脚本定稿 |
| `Workflow/Inputs/` | 切割原网格用的原始分区索引、两套实物扫描的下载地址和逐文件 MD5 |
| `Workflow/关键工序日志.txt` | 从实际运行日志摘出的布料解算、腰头返工、修权、补针、重烘焙和 FBX 回读行 |
| `Gates/` | 建模灰模、通道拆图、成品灯光图、动作原图及标注、逐帧数据和视频 |
| `MANIFEST.json` | 质检包中各文件的字节数和 SHA-256 |

### 1. 从照片取设计信息，在原生 A-pose 上起版

用户的原照是背面。能从照片辨认的是米白贴身长袖、腰背的堆量、炭黑高腰短裤、后腰至裤脚的比例。肩背被头发挡住，正面领型也看不到。本版按素面圆领补全正面，两个后袋用袋唇表现。早期做的无模特图是二维外观参考，负责传达颜色、款式和穿着比例。这一版的承载网格直接在 EVE 的原生 A-pose 上裁制。上衣、短裤各自有低模、高模、裁片 UV 和材质槽。

原始身体数据来自用户提供的 `CH_P_EVE_09_CloudFit.zip`。取其中 `CH_P_EVE_09_Fit.blend` 和 `FBX/CH_P_EVE_09_LOD0.fbx`，在工作目录分别称作 `NativeEVE.blend`、`Original.fbx`。在 Blender 4.3.2 中读取 `CH_P_EVE_09_LOD0` 和 `CH_P_EVE_09_Rig`。前者是原装试穿和转权用的 LOD0，含 85,629 顶点、132,945 个三角面。后者有 201 根骨骼，原网格有 141 个顶点组。保留骨名、父子关系、绑定变换和原版动作。游戏把头部作为独立资源装配，云端试穿图展示的是这份原衣可提供的身体范围。[原版适配素材](https://github.com/chengqina1995-bot/3d_mod/tree/main/references/stellar-blade/eve)

读取顶点、三角索引、材质序号、顶点组名称和权重矩阵后，转换到制版坐标 `(x, y, z) = (原 y, −原 x, 原 z)`，长度按米。原网格曾按材质和连通片标号，保留原索引顺序，以便最后找回确切的遮挡面。`native_depth.py` 从两块主要表面提取前、后深度图，格距 0.8 mm。`patterns.py` 同时查询这两张图和原网格的三角面空间索引，确定衣片边缘、朝向与身体净空。

### 2. 先裁短裤，再沿实际腰头裁上衣

1. 短裤分左前、左后、右前、右后四片，外加独立腰头。先定位高腰线、臀峰、裆线和左右腿口，再按原生大腿的切向收裤脚。一般贴身基准外偏约 2.55 mm，内腿局部从约 2.0 mm 起算，再按原表面修整。右腿后口外圈的中位高度由上一版的 856.926 mm 提到 882.808 mm。两版的同一口径测量相差约 25.9 mm。
2. 上衣为前片、后片、左右袖，先定肩斜、袖窿、腕口、下摆，再沿 EVE 两侧胸部建立前片支点。对胸间做跨接，逐渐过渡至胸下和腋前。`z = 1.330 m` 截面上，用左右各 70 mm 的前表面作参照，中线内凹从素体的 32.031 mm、V2 的 28.598 mm，收为 V3 的 6.540 mm。其他高度和侧面继续用自身曲率。
3. 后领用局部包络消除原衣矩形附件留下的突起，再沿颈根重裁开口。领口、袖口、上下摆和腿口有约 1.5–1.7 mm 的向内折返。上衣下摆按已经裁好的短裤腰头生成，两层重合高度处给外层约 2.65 mm 的径向净空。
4. 输出 `Build/top.npz`、`Build/shorts.npz` 及同名 JSON。里面记录网格、原版定位、裁片归属、开口和外表面范围。后面的烘焙、遮挡和运动检测都据此区分外面、内折以及接缝。

复核胸间、后领和裤口可分别打开 `Gates/A8-chest-bridge.png`、`Gates/A9-back-neck.png`、`Gates/A6-leg-hem.png`。同口径的前后版本数据在 `Gates/A-pattern-comparison.json`。

### 3. 在三个实际尺寸的样筒上解算褶皱，再放回衣片

`cloth_v3.py` 在 Blender Cloth 中分别建立腰、袖管、腕口的椭圆样筒，每次从空场景开始。内侧放碰撞模具，固定两端，在筒面不同高度放强弱不一、绕周向略有偏移的抓点。第 1 帧保持裁剪长度，第 35 帧压到穿着长度，第 56 帧取稳定后的形状。帧率 30，局部试样重力 Z 为 −3.4 m/s²，质量参数 0.055，每帧解算精度 7 步，拉伸、抗压、剪切刚度分别为 19、16、6。碰撞间距 0.8 mm，自碰间距 0.9 mm。腰样弯曲刚度 0.024，两个袖样 0.012。

| 样筒 | 两个半径 × 穿着长度 | 顶点 / 随机种子 | 相对裁剪长度的压缩 | 选定截面峰数 / 样片最大位移 |
| --- | --- | --- | --- | --- |
| 腰背 | 130 × 89 × 134 mm | 6,640 / 441 | 17.36% | 6 / 1.949 mm |
| 袖管 | 38 × 33 × 105 mm | 3,172 / 909 | 13.42% | 4 / 0.989 mm |
| 腕口 | 26 × 24 × 75 mm | 2,600 / 652 | 15.25% | 2 / 1.060 mm |

`cloth_surface.py` 把样筒的周向和长度对应到裁片。腰前与腰后、小臂与肘弯、袖身与腕口各用自己的方向和衰减范围。低频位移改变外轮廓，高频部分保留给高模和法线。在 `Gates/A3-back-folds.png` 看腰背的主次褶，在 `Gates/A7-sleeve-folds.png` 看袖管。三个原始位移场放在源工程 ZIP 的 `ClothWorkflow/Build/cloth-*.npy`，可以单独打开或重新使用。穿着动作通过骨骼驱动这些已成形的褶皱，本次执行的是离线样片模拟。

### 4. 展开裁片，建立高低模与可烘焙的缝制细节

`unwrap.py` 按每块裁片的三维边长做保形展开。约束上衣前中线沿 UV 的 V 轴，腰头按中间一圈真实弧长摊成直带，纹路沿 U 轴。`pack_panels.py` 使用裁片轮廓装箱，每个岛在 U、V 方向等比缩放。`apply_uv.py` 把逐面角 UV 写回低模的 `Tailor_UV0`。两件衣物的有效覆盖率依次为 60.10% 和 55.34%，含折返面的 texel aspect 第 90 百分位为 1.0369、1.0504。正反棋盘格、裁片形状、正面 56 个前中点及 9 排腰头的方向检查均在 `Gates/B*`。

`model.py` 建立两套可编辑网格，低模用于绑定、渲染与导出，高模从低模细分并加入折边、领缘罗纹、褶谷、后袋唇、缝沟、局部抽皱和分段线迹。袋口主唇峰高约 0.88 mm，副唇约 0.32 mm，两端逐渐收薄。腰、腿口等位置的针距约 2.7 mm。看完袋口近景后又给左右袋口各补 28 针，后中缝左右各补 38 针，共 132 个独立锁式针迹。针顶略提亮，周围布面保留细凹和粗糙度变化。`back_stitch.py` 记录了这次局部修改，定稿的 `model.py` 也在建模时调用它。

| 衣物 | 游戏低模 | 编辑高模 | 材质槽 |
| --- | ---: | ---: | --- |
| 米白针织长袖 | 19,456 三角面 | 176,892 多边形 | `MI_EVE_IvoryKnit` |
| 炭黑高腰短裤 | 19,296 三角面 | 194,728 多边形 | `MI_EVE_CharcoalTwill` |

### 5. 从高模烘焙结构，再用真实扫描做面料

`bake.py` 用 CPU Cycles 做 Selected to Active。逐件只启用对应高低模，以低模作活动对象，18 个样本，投射笼外推 6.5 mm、最大射线 16 mm、边缘扩展 16 px。主切线法线为 2048 × 2048、16 位、DirectX −Y。AO 另走一次光线追踪，输出 2K 灰度。追加的 132 针位于高模，最后单独重烘短裤法线和 AO，重新生成布面通道并渲染近景。

`materials.py` 读取 Poly Haven 两套 CC0 实物扫描，每套取 2K 原始底色、粗糙度、DirectX 法线。米白长袖选 Cotton Jersey，保留细密线圈。炭黑短裤选 Denim Fabric 的细棉斜纹区域作纹理来源，依照目标重新染成炭黑。两套扫描各通道在相同坐标、尺度、方向取样。上衣裁切左上角 `(780,805)`、边长 250 px，短裤为 `(1350,760)`、边长 230 px。将边缘过渡成可循环图样，生成 1K 细节图。原始六张扫描的下载地址、文件大小和 MD5 在 `Workflow/Inputs/Scans/sources.json`。[针织扫描](https://polyhaven.com/a/cotton_jersey) · [斜纹扫描](https://polyhaven.com/a/denim_fabric) · [授权](https://polyhaven.com/license)

主染色锚点用 sRGB `(228,220,209)` 和 `(24,24,29)`。区域遮罩区分平面、受拉部位、袋唇、线迹和褶谷。实烘 AO 在线性空间以 18% 和 16% 分别影响两件的局部底色，另保留缝边局部遮蔽。把扫描中标准化的纱线明暗按 78%、粗糙度按 22% 合成细节遮罩，将它同时用于线性色彩 ±5% 和粗糙度 ±0.04。这样近看同一根纱线，能对应上明暗、微起伏和反光宽度。两件金属度均为零。

| 每件随源包提供的图 | 分辨率 | 用途与读法 |
| --- | --- | --- |
| `BC` | 2K | sRGB 底色，含布面差异和局部染色 |
| `N` | 2K，16 位 | 切线法线，存储 DirectX −Y，承载折边、褶皱和针脚 |
| `ORM` | 2K | 线性数据，R 为 AO、G 为粗糙度、B 为金属度 |
| `DetailN` | 1K，16 位 | 和细节遮罩对齐平铺的布纹法线 |
| `DetailMask` | 1K 灰度 | 同步调制纱线的微底色和粗糙度 |

在有效 UV 像素内，上衣和短裤的底色亮度跨度分别为 40.86 和 20.07 个八位色阶。粗糙度平均 0.885、0.876，两件共同的实测范围约 0.800–0.937。AO 均值分别为 0.8773、0.9162。原始统计在 `Gates/B-pixel-statistics.json`。单色染布在柔光远景里仍然克制，可以用 `Gates/C-knit-macro.png` 和 `Gates/C-twill-macro.png` 分别核对纱线与针脚。

### 6. 组装材质、继承骨架、修权并导出

在 `finish.py` 中将十张图接入两个 Blender 材质。底色读 sRGB，其余读 Non-Color。Blender 在进入其切线法线节点前转换绿通道，一次转换后合成主、细法线。微纹理上衣平铺 34 次、短裤 30 次。UE 4.26 配套导入脚本建立 `MSM_Cloth` 材质，使用 `BlendAngleCorrectedNormals` 合成两层法线。Cloth 系数分别为 0.50、0.24，绒光强度为 1.04、0.68。实例可调 `BaseColorTint`、`RoughnessScale`、`DetailTiling`、`FuzzIntensity`。Blender 的细绒和 UE 布料模型使用各自的着色实现，UE 参数留在源工程里供引擎实测。

`model.py` 在原版对应表面用 Nearest Face Interpolated 将顶点组转给两件低模，按名字匹配，保留每顶点至多四组并归一化。`weights_local.py` 对接缝约 11 mm 的窄带做过渡，参数 5，上衣涉及 342 个点，短裤 288 个点。在原版待机第 36 帧近景中看到肩后鼓包，`shoulder_fit.py` 用同一相机重新量轮廓，左右肩后各修 109 个点。重新测试跑跳第 80 帧、抬臂扭转第 85 帧、步行第 21 帧和抱臂第 120 帧，随后由 `commit_fit.py` 把选定权重写入定稿并重新导出。

FBX 只选择两件低模和原始骨架，前向 −Y、向上 Z，使用面平滑、切线、三角化，关闭导出叶骨与烘焙动画。输出 `UE426/EVE09-Outfit.fbx`。源工程另存 `UE426/Covered-LOD0-triangles.txt`，内容是 13,159 个被整片衣物覆盖的原装 LOD0 三角面索引。开口边留余量，需以原模型的三角面顺序解释这些索引。游戏中显隐以及其他 LOD 的遮挡需要在目标工程处理。

### 7. 用空场景重新导入 FBX，检查实际导出物

`exchange.py` 先后在空场景里导入原版 FBX 和交付 FBX，比较每根骨骼的名字、父骨与绑定变换，并按坐标映射找回缝线处分裂的顶点。`check_exchange_uv.py` 对上衣 58,368 个面角、短裤 57,888 个面角逐一比对 UV0，最大绝对误差约 2.98 × 10⁻⁸。201 根骨骼的最大关节位置差为 0.000466 mm，旋转差为 0.000406°。两件的实际权重数均在 2–4 之间，最大归一化误差约 2.39 × 10⁻⁷。

`reimport_motion.py` 取回读的坐标、三角面、权重，在原 EVE 动作骨架上驱动，逐帧检查腰头层叠、同侧外露皮肤、跨肢体接触等。源工程保留三段原版动作和两段专门的压力动作。下表按实际抽样，范围均含首尾。

| 动作 | 帧号 | 样本 |
| --- | --- | ---: |
| 原生 A-pose | 1 | 1 |
| 原版 `Proto_Walk` | 0–36，每帧 | 37 |
| 原版 `P_Eve_Peaceful_Idle02` | 0–240，间隔 12 | 21 |
| 原版 `Eve_Sit_ArmFolding_Loop` | 0–240，间隔 12 | 21 |
| 自制 `Fit_RunJump` | 52–140，间隔 2 | 45 |
| 自制 `Fit_ReachTwist` | 1–137，间隔 4 | 35 |

对 160 个姿势，将游戏衣片外表面和原装试穿壳的可见皮肤按肢体分区，检查实际相交及皮肤顶点伸出外表面的情况，同侧外露容差 0.01 mm。另外，用原版网格自身跑同一姿势，只有同帧、同肢体组合且在原版相交位置 18 mm 范围内的接触才归到“原版已证实”。所有采样里腰头互穿、同侧皮肤穿出均为零。步行第 3、21、23 帧和坐姿第 12、24、36、48、60、72、84 帧仍有部分跨肢体接触不能逐点归因，单帧最多分别有 20、31 个顶点。逐一查看了这十帧近景，在这些画面里未见穿洞。例如步行第 3 帧的原版手、腿还有约 4.4–4.6 mm 间距。`Gates/D-motion.json` 保留逐帧数据，`Gates/D-cross-limb-review.json` 保留这十帧的距离及归因依据。`D-contact-cross-*` 另存带标注和无标注的图。

### 8. 渲染外观，以及数值没有直接暴露的返工

- A 组在 Blender Workbench 下展示高模灰模。使用 820 × 820 像素的独立近景检查胸间、颈缘、折边、袖管和后袋。B 组用棋盘格和拆开的底色亮度、粗糙度、AO 图查裁片方向和材质分区。
- C 组在低模上使用最终贴图与正式材质，用中性柔光、斜侧光和带暖侧主光与柔轮廓光的三点棚光观察。Cycles 使用 AgX，曝光 −0.1、最高 192 个自适应样本、阈值 0.012，关闭降噪。中景看上衣轮廓和裤子黑位，侧光看褶谷、袋唇和袖口，针织与袋口各有独立微距。
- D 组的数字来自回读 FBX。动作视频和局部图用定稿编辑场景的相同骨架与权重渲染，采用工作台材质辨认接触。160 个采样画面按 14 fps 编成 `Gates/D-motion.mp4`，480 × 550 像素，约 11.43 秒。编号是不同动作的抽样顺序。每个接触位置可同时查原图和 JSON。

| 返工时看到什么 | 实际怎么处理 | 到哪里看结果 |
| --- | --- | --- |
| 腰带摊直后，试跑在静止帧也报 50 对腰头相交 | 取成形裤腰作边界重算外层衣摆，保留约 2.65 mm 径向净空，然后重跑试样和完整动作 | `Workflow/关键工序日志.txt`、`Gates/D-motion.json` |
| 数字已经较低，待机后肩轮廓仍有局部突起 | 用固定机位追踪第 36 帧的肩后轮廓，局部改权并回看抬臂、跑跳、步行、抱臂 | `Gates/D-contact-idle-armpit-plain.png`、`Gates/D-contact-overhead-armpit-plain.png` |
| 后领在动作中能看到内部，裤口内侧不易肉眼判断 | 按原颈根与内腿调整裁片，使用单面材质，从走、跳、抬臂三个后视角检查领缘，再单独拍裤口内侧 | `Gates/D-contact-rear-collar-jump-plain.png`、`Gates/D-contact-inseam-plain.png` |
| 袋口轮廓已立起来，微距仍缺乏线迹 | 沿袋口和后中缝补 132 针，重烘短裤法线和 AO，更新粗糙度与底色，重拍定稿 | `Gates/A5-rear-welts.png`、`Gates/C-twill-macro.png` |

### 9. 两个 ZIP 如何交付

源工程 ZIP 包含可编辑的 `Source/EVE09-IvoryJersey.blend`、十张正式地图 `Maps/`、`UE426/` 下的 FBX、遮挡索引及导入脚本，还有三份布料位移样片。发布前将源包解压至独立目录再启动 Blender，按相对路径 `//../Maps/` 打开，核对两件衣服的高低模、材质输入、201 根骨骼、5 段动作和十张贴图。`Workflow/Audit/release_source.py` 保存了这个检查。

本质检包保留 49 张原始 PNG、动作 MP4、逐帧数据、制作摘要和本流程。PNG 以 ZIP 的 Store 模式逐字节收录，文件大小上限按 20,000,000 字节核对。正文与脚本以 ZIP 无损压缩。公开交付物是云端验证过的源工程。《剑星》PC 客户端内的穿着、UE 4.26 材质编译、游戏遮挡、烹饪与安装均留待 Windows 端确认。源包 `README.md` 记载接力导入的位置和方法。


### 附录 A　按定稿脚本复查或重建

以下是将实际调用整理成相对路径后的 Linux / Bash 顺序。`Build/` 下是制作时的脚本快照。`restore_inputs.py` 是整理本包时新增的恢复工具，把已公开的素材还原成脚本需要的输入。先把本包的 `Workflow/` 完整复制到一个可写工作目录，并在这个副本中执行。下载并分别解压原版适配素材和 V3 可编辑源工程。系统使用 Blender 4.3.2、FFmpeg，普通 Python 使用 NumPy、SciPy、OpenCV、Pillow，Blender 的 Python 也需要可以导入 NumPy 和 SciPy。Workbench 渲染需要可用的图形上下文，云端使用 Linux 桌面的图形环境。原包目录和工作目录相互独立。[原版适配素材 ZIP](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/references/stellar-blade/eve/CH_P_EVE_09_CloudFit.zip) · [本版可编辑源工程 ZIP](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-Source.zip)

**准备输入和模型。** 下列三个示例路径用各自的解压目录替换，工作目录里应已能看到 `Build/`、`Inputs/`、`UE426/`、`restore_inputs.py`。从扫描清单下载六张 PNG 时按清单文件名保存到 `Inputs/Scans/`，对照每项 MD5。这样得到的是当时进入生成器的同一份数据。

```bash
set -e
cd "/你的工作目录/Workflow"
native_dir="/原版适配素材的解压目录"
source_dir="/V3源工程的解压目录"
mkdir -p Build Gates Maps Source UE426 Inputs/Scans
cp "$native_dir/CH_P_EVE_09_Fit.blend" NativeEVE.blend
cp "$native_dir/FBX/CH_P_EVE_09_LOD0.fbx" Original.fbx

python3 - <<'PY'
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

folder = Path("Inputs/Scans")
for material in json.loads((folder / "sources.json").read_text()).values():
    for channel in material["channels"].values():
        target = folder / channel["file"]
        if target.exists():
            content = target.read_bytes()
        else:
            with urlopen(channel["url"], timeout=120) as response:
                content = response.read()
        if len(content) != channel["size"] or hashlib.md5(content).hexdigest() != channel["md5"]:
            raise ValueError(f"扫描文件与制作版本不符 {target}")
        target.write_bytes(content)
PY

# 前缀使 Blender 在脚本出错时返回非零状态
blend() {
    blender -b "$@"
}
blend NativeEVE.blend --python-exit-code 1 -P restore_inputs.py -- . "$source_dir/Source/EVE09-IvoryJersey.blend"
python3 Build/native_depth.py
blend --python-exit-code 1 -P Build/cloth_v3.py
blend --python-exit-code 1 -P Build/patterns.py
python3 Build/cloth_surface.py
python3 Build/unwrap.py
python3 Build/uvstats.py
blend --python-exit-code 1 -P Build/model.py
blend Build/Model.blend --python-exit-code 1 -P Build/apply_uv.py
blend Build/Draft.blend --python-exit-code 1 -P Build/weights_local.py -- 5
blend Build/Draft.blend --python-exit-code 1 -P Build/bake.py
python3 Build/materials.py
blend Build/Weights5.blend --python-exit-code 1 -P Build/finish.py
scene=Source/EVE09-IvoryJersey.blend
blend "$scene" --python-exit-code 1 -P Build/shoulder_fit.py
blend Build/ShoulderFit.blend --python-exit-code 1 -P Build/commit_fit.py
```

恢复工具从原版 LOD0 重建 `donor.npz` 的坐标、面、材质、权重和组名，检查三角面顺序，再使用包内原始 `tri-labels.npy`。它从已交付 V3 工程取回两个自制压力动作，原版三段动作仍由 `NativeEVE.blend` 读入。整理本包时另开目录验证，恢复的五张数据表逐元素一致，分区索引字节一致。`Fit_RunJump` 的 559 条曲线、82,732 个键，以及 `Fit_ReachTwist` 的 36 条曲线、4,968 个键，在两份文件中逐条比较过键值、控制柄和插值。

**回读和渲染。** 在同一个 shell 中继续，`scene` 仍指向上段产生的工程。`exchange.py` 会先重开空场景。`gate_a.py` 和 `gate_bc.py` 要在定稿工程上运行，才有相应相机、灯光和正式材质。最后一条 FFmpeg 调用示范用相同分辨率和播放速率从帧序列生成回放，已发布的视频保留在 `Gates/D-motion.mp4`。

```bash
blend --python-exit-code 1 -P Build/exchange.py
blend --python-exit-code 1 -P Build/check_exchange_uv.py
blend "$scene" --python-exit-code 1 -P Build/reimport_motion.py
blend "$scene" --python-exit-code 1 -P Build/native_contacts.py
blend "$scene" --python-exit-code 1 -P Build/audit_cross_range.py
blend "$scene" --python-exit-code 1 -P Build/gate_a.py
blend "$scene" --python-exit-code 1 -P Build/gate_bc.py -- --checker
blend "$scene" --python-exit-code 1 -P Build/gate_bc.py
blend "$scene" --python-exit-code 1 -P Build/contact_views.py
python3 Build/annotate_contacts.py
blend "$scene" --python-exit-code 1 -P Build/film.py -- --only-video
ffmpeg -framerate 14 -start_number 0 -i 'Build/frames/%04d.png' -frames:v 160 -c:v libx264 -pix_fmt yuv420p Gates/D-motion.mp4
```

定稿脚本已包含后袋线迹。在历史工作稿上单独补针时，实际调用顺序为 `back_stitch.py` → `bake.py -- --shorts-only` → `materials.py` → `refresh_maps.py` → 重渲 A、C 图。另用 `contact_views.py -- --all-cross` 逐帧看完十个待归因姿势。`Audit/sewing_audit.py` 在解压后的源文件里读取高低模面数和后部独立针脚数。`Build/verify_v3.py` 最后汇总，它还读取制作时保存的 V2 裁片基线及独立解压检查目录。已测出的跨版本截面在 `Gates/A-pattern-comparison.json`，定稿的综合记录在 `Gates/D-asset-verification.json`。

只想确认自己拿到的是否为同一版，可以在解压后的源工程上运行下面这条核查。`release_source.py` 会重新读相对贴图、骨架、动作和材质端口，并在该解压目录的上一级写 `source-check.json`。质检包本身可用下一段 Python 根据内置清单逐文件验证，包括全部原图。

```bash
blend "$source_dir/Source/EVE09-IvoryJersey.blend" --python-exit-code 1 -P Audit/release_source.py -- --verify "$source_dir"
python3 - "/质检ZIP所在目录/EVE09-IvoryJersey-V3-QC.zip" <<'PY'
import hashlib
import json
import sys
from zipfile import ZIP_STORED, ZipFile

with ZipFile(sys.argv[1]) as qc:
    files = json.loads(qc.read("MANIFEST.json"))
    assert set(qc.namelist()) == set(files) | {"MANIFEST.json"}
    for name, record in files.items():
        data = qc.read(name)
        assert len(data) == record["bytes"]
        assert hashlib.sha256(data).hexdigest() == record["sha256"]
        if name.lower().endswith(".png"):
            assert qc.getinfo(name).compress_type == ZIP_STORED
    print("校验通过，文件数", len(files))
PY
```

### 附录 B　Windows 接力位置

`Workflow/UE426/Import_Outfit.py` 是源工程同名导入脚本的副本。实际导入时在源包 `UE426/` 目录运行，旁边有交付 FBX，上一级有 `Maps/`。脚本默认读取现有骨架 `/Game/Art/Character/PC/CH_P_EVE_01/CH_P_EVE_01_Skeleton`，可通过 `EVE_UE_SKELETON` 指向本机工程里对应的真实骨架。导入到 `/Game/EVE09IvoryJersey` 后检查两件材质槽与十张图，合入初始套装的对应资产路径并处理原 LOD0 遮挡，再在 Windows 端检查引擎显示、烹饪输出和角色实际动作。本次云端验证到 FBX 回读及 UE 导入脚本语法为止。
