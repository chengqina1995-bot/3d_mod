---
name: stellar-blade-garment-fabric
description: 为 Blender 与《剑星》UE4.26/CNS 制作、搭配和试穿 Mod 服装。从参考图和量体开版、换料、适配身形与蒙皮，排查腰头悬空、裙摆粘腿或上翘、短裤鼓包、叠穿穿模和布料光泽，按实际动作对照成品。
---

# Mod 服装设计与穿搭

按用户已有的材料选择入口。已经合身的衣服优先换料。仅需要面料时直接跑 Python。用户给照片时，先看正背轮廓、接缝、遮挡和布面高光，填入一份示例配方的副本，再运行成衣生成器。所有命令均从本技能目录执行。

| 需求 | 入口与产物 |
| --- | --- |
| 做整套衣服，只有参考图或量体 | `make_garment.py --mode from-template` 生成可编辑 Blender 网格、裁片 UV、分区材质、PNG 和清单；可选参考图记录、灯光预览、角色绑定、FBX |
| 给指定身形穿衣、改现成裁片、处理多层衣物 | 先标出身体支撑点、各层相遇的位置和动作所需的松量。按[角色试穿与动态适配](references/角色试穿与动态适配.md)定版，再按[目标骨架与权重转移](references/游戏交接.md)绑定 |
| 包臀裙跑成两条裤腿、后摆中间上拱、短裤门襟歪或鞋后跟露出 | 按[下装与鞋跟试穿案例](references/下装与鞋跟试穿.md)查整条缝边、左右腿归属和鞋口包覆。用[动作检查脚本](scripts/inspect_outfit_motion.py)逐帧量局部间距和后摆高差 |
| 静止能穿，抬臂、持剑或走跑就露肤、裙边外翘 | 用同一动作分别检查衣片与腿、内搭、手套的接触。可用 [Blender 动作检查脚本](scripts/inspect_outfit_motion.py)复测。改动顺序和实测对照见 [qunzi_01 百褶裙试穿案例](references/qunzi_01-百褶裙试穿.md) |
| 短袖肩头有突起或锯齿、跑动时腰线露出、短裙调平后失去波浪 | 按异常像素定位衣层，检查袖山与外领的搭接、腰头接缝的骨权和形态键，分开测裙摆的倾斜和褶浪。见 [jk_01 海军领短袖与圆裙试穿](references/jk_01-海军领短袖与圆裙.md) |
| 已有 .blend，改善色块、布纹或高光 | `make_garment.py --mode refabric --input …` 按已有 UV0 和裁片区域换料，制作前后对比网格、骨权、UV、材质槽数量及面分配 |
| 只做一块布 | `fabric_library.py` 可调八款组织；`make_fabric.py` 保留原四款斜纹和双线裙边 |
| 薄透丝袜或破损连裤袜 | 服装技能处理厚实针织袜、袜口和袜形。换纱色、破洞、透肤覆盖请调用同级 `$stellar-blade-hosiery`，按目标身体核对 UV |

## 在角色身上试穿或修衣

1. 从场景或成包确认身形、鞋跟姿态、衣物变体和实际加载的内搭。同名套装核对资源标识。保留用户认可的旧版或参考图，标清想保住的腰线、贴合处、褶量和长度。
2. **先看站姿，再看动作。** 标出哪里承重、哪里贴身、哪里跨过两腿或自由下垂。站着就鼓起时先查裁片。仅在迈步时变形，回到第一次异常的姿势查整道缝、骨权和驱动，局部修正后再看站姿。
3. 按[试穿指南](references/角色试穿与动态适配.md)在相同身形、动作和机位下对照旧版与成品，再换一段未参与调衣的动作复查。分别说明**穿着是否合身、运动是否连贯、哪些穿模实际可见**。记录新出现的问题、仍能复现的缺陷和未测条件。

## 从参考图做成衣

1. 标出款式与结构。运动上衣看前领、后背绑带的交叉顺序与下围。裤装看腰线、裆弧和裤长。外套看领片、袖山、活动余量和前片叠合。把能从照片看出的特点、需要推定的背面做法分别记进 `assumptions`。
2. 复制一个接近的配方，填写毫米量体、部件色与织法。用 `--reference` 附上照片，可重复传入。生成器记录文件名和校验值；图像解读和设计取舍由阅读照片的 Codex 完成。超出模板的款式需要先改裁片。照片不会自动变成身材测量值。
3. 先在人台尺度下出初稿，再按需要传入目标身体。各部件保持可编辑。贴身柔软物优先靠几何和蒙皮跟随，百褶和宽下摆的动态沿用已有绑定与碰撞指南。选用当前目标的父材质与实际槽位。
4. 回读产物，检查全身、局部、侧光以及实际层间关系。需要 Windows 包时，将适配后的 FBX、贴图与清单交给对应 UE 工程烹饪。

```sh
python scripts/make_garment.py --recipe recipes/studio-sportswear.json --mode from-template --out build/sport --preview --diagnostics
python scripts/make_garment.py --recipe recipes/studio-sportswear.json --mode refabric --input StudioSet.blend --out build/sport-look --preview --diagnostics
python scripts/make_garment.py --recipe recipes/shirt.json --mode from-template --out build/shirt --export-fbx
```

配方有[运动三件套](recipes/studio-sportswear.json)、[百褶裙](recipes/pleated-skirt.json)、[衬衫](recipes/shirt.json)和[外套](recipes/jacket.json)。已有成衣可以用自己的对象名、材质槽、面属性和区域映射。打开或绑定用户提供的游戏源资产时，把它们留在该项目的工作目录。流程依赖与配方字段见[制作与换料](references/制作与换料.md)。

## 如何做出可以辨认的布料

先解决正常游戏镜头中可见的特征，再做近景纤维。改变剪影的衣边、领片、褶峰和叠层由几何承担。把缝线、衣片起伏和接触暗部放在正确的裁片位置；把微细法线、纱线粗细和粗糙度按毫米平铺。针织主体、下围、肩带、裤腰和袜口分别控制。避免把单方向太阳高光画死在底色里。

遇到参考图里有灰袜口、成品却看不出分色的情况，先开 `--diagnostics`，临时用输出的分区色检查目标材质槽，再看 UV 格、UV0、LOD 和材质实例实际读取的贴图。若分区正确而细纹在远景消失，查物理纹距、mipmap、裁片方向和法线幅度。用 `--preview` 在同一正面机位比较柔光与掠射光，同时检查背面、侧面和逐件特写。换料还会用相同相机和灯光拍下原材质。

```sh
python scripts/fabric_library.py --fabric rib-2x2 --color "#595660" --size 1024 --out build/rib
python scripts/fabric_library.py --fabric compact-jersey --source polyhaven.cotton_jersey --cache build/cache --download --out build/jersey
python scripts/make_fabric.py --style all --size 1024 --out build/classic
```

[面料配置](config/fabrics.json)记录颜色、平铺尺寸、针距和法线起伏。[来源配置](config/sources.json)区分可下载资产、纸样、视觉参考与引擎文档，给出实际用法和后备来源。两款 Poly Haven 布料支持按需下载和缓存校验，程序面料可离线运行。静态布样与微软的柔光对照可用于没有 WebGL 的云机。对应网站和如何选用见[制作与换料](references/制作与换料.md)。

## 原有裙料与《剑星》工作流

旧命令继续生成四款共 15 张 PNG，包括黑色双线下摆。百褶裙示例含 Blender 4.5 内嵌贴图和 108 帧演示。[经典面料、原输出规格、6759 示例与接入步骤](references/经典面料与裙摆.md) · [可编辑百褶裙](assets/pleated-skirt.blend) · [四款布样](references/fabrics.jpg) · [腰头固定、碰撞和 UE4.26 裙摆动态](references/cloth-motion.md) · [动态预览](references/skirt-motion.webp)

通用输出以米为 Blender 单位，生成模板朝 -Y。`N_DX` 按 DirectX 输出，Blender 材质转换一次绿色通道。`BC` 按 sRGB，`ORM` 为线性的环境遮蔽、粗糙度、金属度。纤维柔光有独立的分区参数。UE 中逐槽核对原衣父材质实际支持的输入，6759 与 EVE 初始服分别读取自己的区段。[目标骨架、姿态采样与 UE4.26 交接](references/游戏交接.md)
