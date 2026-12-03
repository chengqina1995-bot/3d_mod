# 《剑星》海军领缎面四件套

初始 Planet Diving Suit (7th) 的可编辑 Blender 源工程。后续修复沿用本页和同一 ZIP 地址。[下载源工程（70.1 MiB）](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/SailorSatin-EVE09-Source.zip)

## 方形后领

藏蓝后领是盖在白色短上衣上的一块独立翻领。领面与里布在侧边和底边合拢，名义厚度 1.5 毫米，宽约 21.6 厘米的方形下摆可离开背部，白色嵌条随领角转弯。两肩接缝共用顶点，举手时左右领角各自向领口收，让袖山从外侧经过。[后领近景与单件视图](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/Collar-Detail.jpg) · [后领动作回放](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/Collar-Motion.mp4)

![藏蓝后领静立、折边、单件和抬臂效果](Collar-Detail.jpg)

## 动作检查

云端在 EVE 09 骨架和试穿体上逐帧检查了后领两面、折边及两肩接缝。对照白色上衣、左右袖子、躯干和左右手臂，以下动作里测得的三角面相交数均为 0，领布自相交也是 0。

| 动作 | 逐帧检查 |
| --- | ---: |
| 原版步行及编制的跑步、急停、起跳、落地 | 148 帧 |
| 双臂上举、单侧伸手、交叉前伸、左右转体与前屈 | 138 帧 |
| 原版坐姿抱臂 | 241 帧 |
| 原版待机 | 241 帧 |

步行跑跳和肩部压力动作之间另查了 284 个半帧。逐帧数据、布料权重和 FBX 回读报告均在 ZIP 内。全身视图保留了象牙白短上衣、圆裙与珍珠白吊带过膝袜。裙内是梅紫色蕾丝内裤。[整套试穿](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/Lookbook.jpg) · [全身跑跳回放](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/Motion.mp4)

## 打开工程与 Windows 接续

解压整个 ZIP，用 Blender 4.3 或兼容版本打开 `SailorSatin-EVE09/SailorSatin.blend`。包内包括四件衣物的 FBX、25 张材质贴图、五份回放缓存，以及后领的单层物理网格。UE4.26 接入时，导入左右肩修形，按 `exchange/CollarPhysics.json` 设置肩部驱动、碰撞体和布料权重。游戏安装包在 Windows 烹饪和游戏内验证后发布。

上次缎面调材的正面和侧背同光对照保留了当时的版型，用于比较藏蓝和象牙白的反光。[缎面高光对照](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/Highlight-Comparison.jpg)

源工程 ZIP 的 SHA-256 为 `43bbb18848bb559e3db9893fa9952d4ebb8acab5b5d9f9b1594048e0d674248e`。
