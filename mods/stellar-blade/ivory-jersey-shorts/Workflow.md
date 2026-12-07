# EVE 米白长袖与炭黑短裤 V3.1 · 完整制作流程

目标是《剑星》初始套装 `CH_P_EVE_09`。这次从已验收的 V3 可编辑工程接续，修改上衣的下摆、后肩、胸桥与针织褶皱。复核用的是最终导出的 FBX 和解压后重新打开的 Blender 工程。以下记录对应本次上传的文件。

首次制版、实物扫描来源、短裤袋唇与 132 针的构造、原版骨架导出等完整操作可在质检包的 `Workflow/历史/V3-完整制作流程.md` 阅读。该文件保留当时的参数。重建本次上衣，以本文和 `Workflow/Build/` 的脚本为准。[V3 基线提交](https://github.com/chengqina1995-bot/3d_mod/tree/9018a7565c95ae1f3c5bf43442cde854cabdbeee/mods/stellar-blade/ivory-jersey-shorts)

## 1　固定起点，先把可见问题定位到网格

- 用 Blender 4.3.2 打开上一版已交付的 `Source/EVE09-IvoryJersey.blend`。取 `IvoryJersey_LP`、`IvoryJersey_HP` 作修改对象。保留原版 `CH_P_EVE_09_Rig`、`CharcoalShorts_LP/HP`、可见身体、动作与材质实例。原始骨架导出的 LOD0 有 85,629 顶点和 132,945 个三角面。
- 对照 V3 背腰、后领和抬臂特写，检查后肩一带外表面朝向。在指定的后片区域发现 4 个三角形朝回身体。再检查 V3 右袖裁片，从袖口量到袖山，其 V 方向实际朝下。测量方法保存在 `fit31_shape_audit.py`。
- 在同一坐标系中测原裤腰与上衣下摆。V3 开口 92 点在各自水平面向外的间距为 2.82–9.49 mm。以同一骨架、同一姿势测胸口，步行、待机、坐姿的中线局部最深内凹为 4.352、4.389、4.481 mm。
- 记录短裤高低模顶点、表面索引、平滑标记、UV、材质槽、逐点骨组与权重的哈希。另记录五张短裤贴图、原 LOD0 遮挡清单、导入器与原分级算法的 SHA-256，用于成品回查。

## 2　按已验收的裤腰重裁上衣下摆

1. 读取上衣 V3 的静态裁片和布样解算前的 `cloth_rest`。沿已验收裤腰每 0.5° 发一条水平射线，采样 720 个方向。用 1.058 与 1.066 m 截面估算腰头切线，将目标开口放在 1.0703 m，名义径向净空取 1.86 mm。
2. 用三次 Hermite 曲线连接开口和 1.133 m 处的原腰身，上端保留原衣局部斜率。低端顺裤腰曲面收束。内折三圈向内退 0.16、0.48、0.82 mm，最里面一圈上收 1.25 mm。范围只覆盖躯干裁片。同一高度的小臂袖管继续使用自己的截面。
3. 对开口每个点从已验收短裤的 FBX 三角面插值裤腰权重。沿腰身向上渐变回上衣权重，使两层在屈髋时共同移动。
4. 在成品开口的 92 个实际顶点重复射线检查。全部命中裤腰，同高度径向净空 1.811–1.862 mm，中位数 1.861 mm。取到实际腰头三角面的欧氏最短距离时，中位数为 1.803 mm，最小 1.452 mm。两项测法和分位数在 `Gates/V31-shape.json`。动态结果见第 7 节。

## 3　重建后肩到袖窿的连续过渡

先从 V3 肩部专项修权以前的权重表还原左右各 109 个顶点。对缝合网格建立正确的双向邻接关系，固定开放边界，对肩后与袖窿做局部拉普拉斯和双调和曲面松弛。通过平滑的法向体积补偿，维持肩峰圆度。在侧领口增加连续支撑，最大参数为 4.6 mm 并随距离衰减。后领正中三个原始采样顶点保留原位。

重新从原装身体表面及其左右对称位置各取 96 个近邻，以 14 mm 高斯核求出渐变。对应到胸椎、同侧锁骨、上臂和原生上臂扭转骨。在侧领口减弱肩部替换权重。按原导出要求每顶点最多保留四个影响，再归一化。

修复后的后片检查区域包含 516 个四边面，朝内翻折的首三角形为 0。明确区分了从后背看见的两条黑裂口和抬臂时形成的正常腋褶。请对照 `A9-back-neck.png`、`D-contact-rear-collar-jump-plain.png`、`D-contact-rear-collar-reach-plain.png`。待机原相机保留在 `D-contact-idle-armpit-plain.png`，另附一张把两侧肩峰都收入画面的 `D-idle-shoulders-plain.png`。

## 4　让胸桥从胸椎取得稳定支撑

在 EVE 制版坐标下，沿高度读取左右各 70 mm 的胸前支点，使中线与两侧形成连续浅弧。保留原版裁片边缘和肩线。原生骨架内对应负责这段胸廓的骨名为 `Bip001-Spine2`。中线支撑目标为 94% 胸椎和左右各 3% 胸部软骨。在靠近两侧乳房的位置，让软骨的总权重逐渐增加，最高目标为 18%，再渐变到侧身原生权重。使用首版过渡宽度时，在斜侧光下看到约距中线 45 mm 的折痕。定稿把过渡延续到侧胸，并在原步行第 10 帧用同一相机和阴影方向复查。还试过加宽几何支撑的形状样片，出现额外的侧胸鼓量，成品采用较小的浅弧和较宽的权重过渡。

胸桥专项检查固定在胸椎局部坐标。分别在 1.300、1.330、1.358 m 高度沿前片追踪五个位置，在原生 A-pose、37 个步行、21 个待机及 21 个坐姿样本上量中线相对左右弦的内凹。左右各 20 mm 的口径抓窄竖坑，各 66 mm 的口径记录整片弧度。三个动态片段的局部最深内凹都为 0.334 mm。另用原生 A-pose、左右各 70 mm 的更宽截面记录整体支撑，V3 为 6.540 mm，V3.1 为 3.081 mm。逐帧数值在 `Gates/D-chest-bridge.json`。步行 PBR 材质特写和三段无标注近景都在 Gates 中。

## 5　把真实布样的细碎位移收为成组横褶

源包 `ClothWorkflow/Build` 内的腰身、袖管、袖口三组位移场来自 V3 的 Blender Cloth 样筒，网格大小分别为 83×80、61×52、52×50。直接读取原有解算缓存，保留样布受压、缝线约束和不等距的褶峰。

- 在腰围/臂围方向循环取样，腰身的高斯核标准差取整圈采样数的 9.5%，袖和腕口取 11%。轴向标准差保持约一个样格，保住沿高度交替出现的褶谷与褶峰。
- 在实测场的各峰值带内跟踪不同角度的褶脊中心和振幅，环向平滑中心线，再把平滑后的高低起伏插回裁片。腰背与侧腰、上臂与肘弯、腕口与袖身分别渐入渐出。腰部入口/出口的软衰减范围为 30/64 mm，跨区不切成水平边。
- 宽褶进入低模轮廓，较细的差值在二级细分高模上解析。同机位查看 `A3-back-folds.png`、`A7-sleeve-folds.png`、`C-studio-waist.png`、`C-studio-sleeve.png`。布样用于制版，紧身长袖在游戏侧由骨架驱动。

## 6　正立袖片、重烘上衣、重做微距棉纱

1. 保留前片、后片、左右袖的四片结构。以前片中线锁定 V 轴。对每只袖，取袖口侧和袖山侧各 42 个构造面，求均值向量，始终用正 V 作袖口至袖山的方向。排版对袖片只作平移与等比缩放。两袖的实测有向角均为 0°，2K 图集实测岛间最窄约 25 px，上衣占用 61.20%，短裤占用 55.34%。`B-top-patterns.png` 箭头表示真实裁片方向。
2. 用 Cycles 的 Selected to Active 分别烘上衣主法线和 AO。低模为活动物体，穿着参照隐藏，18 个烘焙样本，笼外扩 6.5 mm、最大投射 16 mm、边缘扩展 16 px。主法线 2048×2048、16 位 DirectX。AO 为单独 2K 烘焙。最终上衣低模 19,456 三角面，高模 176,626 面。
3. 继续使用 Poly Haven Cotton Jersey 的实扫 Diffuse、Rough、nor_dx。三通道同位置截取原始 250 px 的布样，在 1K 可平铺图内用 18 列、25 行的交织纱线路径建立线圈冠部、脚部和交叠高度。保留扫描中的纱线表面变化。在相同坐标调制底色、粗糙度和细法线。逐像素解码 16 位法线、除以切线 Z，再对两个坡度分量求 RMS，V3.1/V3 实测为 1.400。上衣金属度 0，粗糙度均值 0.885，底色亮度跨度 41.14 个 sRGB 色阶。
4. 原 UE 材质仍以 34× 平铺上衣细节，30× 平铺短裤细节。用成衣的最终材质拍 35 mm 视野的 `C-knit-macro.png` 看线圈，另拍原 V3 同机位、同光的 83 mm 图 `C-knit-83mm.png` 对比布面。棚拍和侧光均输出原尺寸 PNG，不对预览加锐、涂影或缩放。
5. 短裤五张贴图逐字节相同。短裤高低模的坐标、面、UV、骨组、权重与 V3 对照一致，回读 FBX 的顶点、三角形、索引、权重四组数组均一致。原裤脚、两道后袋唇和总计 132 针实际针脚保留在高模中。完整比对见 `Gates/V31-comparison.json`。[Cotton Jersey](https://polyhaven.com/a/cotton_jersey) · [Denim Fabric](https://polyhaven.com/a/denim_fabric)

## 7　从最终 FBX 回读完成动作检查

在空场景分别导入原版和本次 FBX，逐根比对 201 根骨骼名称、父子关系和绑定变换。以最终 FBX 自身的网格、三角面与权重绑定原动作播放。按同一算法、同一身体遮挡和同一时间采样逐帧检查。201 骨中最大关节偏差 0.000466 mm、最大旋转偏差 0.000406°。两件各顶点 2–4 个有效权重。对 FBX UV0 的全部 116,256 个三角角点重新比对，单分量最大绝对误差小于 0.00000003。

| 动作 | 样本 | 腰头相交对数峰值 | 同侧可见皮肤穿出顶点峰值 | 超出原版跨肢体接触见证范围的样本 |
| --- | ---: | ---: | ---: | --- |
| 原生 A-pose | 1 | 0 | 0 | 0 |
| 原版步行 | 37 | 0 | 0 | 3 帧，3、21、23 |
| 原版待机 | 21 | 0 | 0 | 0 |
| 原版坐姿抱臂 | 21 | 0 | 0 | 6 帧，12、36、48、60、72、84 |
| 跑跳压力动作 | 45 | 0 | 0 | 0 |
| 抬臂扭转压力动作 | 35 | 0 | 0 | 0 |

分级 D 保留各部位相交、自折、同侧露肤、已能对应原版的跨肢体接触和待逐点归因的跨肢体接触。原版见证半径沿用 18 mm。步行和抱臂的待归因样本由 V3 的 3+7 降为 3+6。短裤不变，坐姿单帧待归因点峰值由 31 降为 25。原版手划过髋侧、搭在对侧前臂时，部分交点超出这一口径。原图与标注、逐帧交点和可追溯的原装表面距离都随包保存，供 Windows 重看。

`D-motion.mp4` 按固定顺序将这 160 个样本以 14 fps 编为 480×550 的几何检查视频。待机/坐姿为原动画取样，跑跳/扭身为项目压力动作。逐项看影片开头到 1 秒的步行、约 2 秒的背腰、约 3 秒的张臂、约 5 秒的坐姿及约 7–8 秒的跑跳，再查无标注图与穿着材质。Windows 还需检查游戏实际材质编译、LOD、贴图流送和运行时动作。

## 8　文件重建次序与可复验输入

直接编译可使用交付的 Blender、FBX、贴图和导入器。下面是从已验收 V3 复建本次修改的顺序。路径相对同一个可写工作目录。命令中的 `blender` 用 Blender 4.3.2，`python` 有 NumPy、SciPy、OpenCV 和 Pillow。

1. 将本质检包的 `Workflow` 解到工作根。在 `Build` 中合并源包的 `RebuildData/Build`、`ClothWorkflow/Build`。创建 `Maps`、`Gates`、`Source`、`UE426`。从固定的历史提交取得 V3 的源包和质检包，复制原 V3 的十张贴图到 `Maps`，复制原统计 `B-pixel-statistics.json` 到 `Gates`。将 V3 的可编辑文件放为 `Inputs/AcceptedV3.blend`。原版适配包中的 Blender 和 FBX 分别命名为工作根的 `NativeEVE.blend`、`Original.fbx`。运行 `blender -b NativeEVE.blend -P restore_inputs.py -- . Inputs/AcceptedV3.blend` 还原 LOD0 与测试动作。依 `Inputs/Scans/sources.json` 提供的直链和 MD5 放好原始扫描。[固定版本源包](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/9018a7565c95ae1f3c5bf43442cde854cabdbeee/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-Source.zip) · [原版适配包目录](https://github.com/chengqina1995-bot/3d_mod/tree/main/references/stellar-blade/eve)
2. 曲面与布样依序执行 `blender -b -P Build/fit31_shape.py`、`python Build/cloth_surface.py`。随后执行 `python Build/unwrap.py`、`python Build/pack31_sleeves.py --apply`、`python Build/uvstats.py`。排版脚本从刚展开的裁片起算。重复重建时从 unwrap 重新开始。
3. 执行 `blender -b -P Build/model.py` 生成工作高低模。`blender -b Build/Model.blend -P Build/apply_uv.py` 生成烘焙用 Draft。用 `blender -b Build/Draft.blend -P Build/bake.py -- --top-only` 重烘上衣，`python Build/materials.py` 输出五张米白上衣贴图。
4. `blender -b Inputs/AcceptedV3.blend -P Build/fit31_bind.py` 装回修改的上衣、生成可编辑工程并导出 FBX。运行 `blender -b -P Build/exchange.py` 和 `blender -b -P Build/check_exchange_uv.py`，读出 FBX 数组、骨架差异及 UV 误差。
5. 以 `Source/EVE09-IvoryJersey.blend` 为输入运行 `Build/native_contacts.py`、`Build/reimport_motion.py`、`Build/audit_cross_range.py`、`Build/contact_views.py`。再执行 `python Build/annotate_contacts.py`。用 `--only-cross --all-cross` 补拍各个待归因的实际姿势。相同源文件运行 `Build/fit31_review.py` 和 `Build/posed_fabric.py` 输出胸桥原图与逐帧尺寸。把同一个 fit31_review 脚本对 V3 的可编辑源以 `--baseline` 运行可得到对照数值。
6. `Build/gate_a.py` 拍灰模。`Build/gate_bc.py -- --checker` 拍棋盘，`Build/gate_bc.py` 拍成品光照和特写。`Build/film.py -- --only-video` 写出 0000–0159 的逐帧 PNG。按下面指令编码并用 ffprobe 回读 160 帧。ffmpeg 仅处理动作 MP4。质检所收录的 PNG 均以原文件字节存入。
7. 在单独目录用 `Audit/release_source.py` 整理相对路径、打源包，再解压到新的目录，用另一 Blender 进程重新加载全部十张图和两个高模。`Audit/sewing_audit.py` 核对 132 针与两件面数。`shorts_signature.py` 在两版上分别输出指纹，`fit31_shape_audit.py`、`verify_v3.py`、`fit31_summary.py` 汇总几何、材质、回读动作数据与哈希。每张质检图和视频在 `MANIFEST.json` 中都有 SHA-256，解包可逐项核对。

```sh
ffmpeg -framerate 14 -start_number 0 -i Build/frames/%04d.png -frames:v 160 -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -movflags +faststart Gates/D-motion.mp4
ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=width,height,nb_read_frames,duration -of json Gates/D-motion.mp4
```

## 9　交给本机 Windows Codex

源包内 `UE426/Windows编译交接.md` 给出本机交接文案、UE4Editor-Cmd 命令、骨架路径覆写和材质槽要求。使用既有《剑星》工程把两件衣物接入目标游戏槽位，核对 LOD0 遮挡索引和可见身体，再 cook 初始套装。云端交付状态为通过上述 Blender/FBX 检查的可编译源工程，游戏安装包由 Windows 编译和实测后生成。
