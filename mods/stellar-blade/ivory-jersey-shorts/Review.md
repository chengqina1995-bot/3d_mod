# EVE 米白针织长袖 · V3.1 质检记录

目标为 EVE 初始套装 `CH_P_EVE_09`。本次修复上衣，交付的短裤与 V3 已验收版本相同。本包附完整操作流程、实际脚本、单项测量和成衣原图。Windows 编译入口随可编辑源包提供。

| 复核位置 | 本次结果 | 优先查看的包内原图 |
| --- | --- | --- |
| 下摆与裤腰 | 92 个开口顶点同高径向净空 1.811–1.862 mm，中位 1.861 mm。160 个姿势腰头相交对数均为零。 | `C-studio-waist.png`、`C-studio-front.png`、`C-studio-back.png` |
| 后肩与袖窿 | 还原左右各 109 个顶点的旧修权，再平顺缝合曲面与肩臂权重。后肩反向三角形由 4 降为 0。待机肩峰、跳跃后领和抬臂后腋均有无标注近景。 | `A9-back-neck.png`、`D-contact-idle-armpit-plain.png`、`D-idle-shoulders-plain.png`、`D-contact-rear-collar-jump-plain.png`、`D-contact-rear-collar-reach-plain.png` |
| 动态胸桥 | 同一胸椎局部坐标、左右各 20 mm、三个高度。步行、待机张臂、坐姿的局部最深内凹从 4.352、4.389、4.481 mm 分别降至 0.334 mm。 | `D-chest-walk-fabric.png`、`D-chest-walk-plain.png`、`D-chest-idle-plain.png`、`D-chest-seated-plain.png`、`D-motion.mp4` |
| 腰背、袖管与线圈 | 真实布样位移做环向滤波和软过渡。腰背与袖管出现连贯横褶。微法线的实际坡度 RMS 为 V3 的 1.400 倍。两只袖片袖口至袖山均为正 V 0°。 | `A3-back-folds.png`、`A7-sleeve-folds.png`、`C-studio-sleeve.png`、`B-top-patterns.png`、`C-knit-macro.png`、`C-knit-83mm.png` |

全部文件在 `Gates/`。35 mm 针织特写看纱线走向，83 mm 对照看较远处纱线如何融入棉布。另附同灯光下的正、侧、背面和 160 个实际取样的动作视频。

## 原有工程指标

| 检查 | 上衣 | 短裤 |
| --- | ---: | ---: |
| 游戏三角面 | 19,456 | 19,296 |
| 可编辑高模面数 | 176,626 | 194,728 |
| UV0 面积占用 | 61.20% | 55.34% |
| 全部三角面 UV 长宽比 P90 | 1.035 | 1.050 |
| 三维或 UV 退化三角形 | 0 | 0 |
| 每顶点有效骨骼权重数 | 2–4 | 2–4 |

201 根骨骼的名称、父子关系一致。FBX 回读相对原版的最大关节位置偏差为 0.000466 mm，最大旋转偏差为 0.000406°。短裤的低模、高模、132 针、权重、UV 和五张贴图均核实一致，UE 4.26 材质导入器和原版 LOD0 遮挡索引也按文件哈希对照。`V31-comparison.json` 和 `D-asset-verification.json` 保留证据。

## 动作与适用范围

160 个取样涵盖静止、原版步行、原版待机、原版坐姿，以及项目的跑跳、抬臂扭转。每一个样本的腰头相交对数和同侧露肤顶点数均为 0。另有 3 个步行和 6 个坐姿样本留有手与衣物的跨肢体接触，超出原版同帧 18 mm 见证半径。坐姿由 V3 的 7 帧降为 6 帧，这部分已保留可见原图、代表性标注及逐点计数，交给本机对照。全身试穿图沿用原版适配素材所含的局部身体组件。

`V3.1-完整制作流程.md` 记录修改、返工原因及重建命令。`Workflow/历史/` 保存此前的原始制版记录。为满足 20 MB 上限，质检包省去了已验收短裤的亮度拆图和粗糙度拆图。原始底色与 ORM 仍随源工程提供，与 V3 逐字节一致。收录的所有预览保留渲染时的原始尺寸和 PNG 字节。[历史 V3 原始质检包](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/9018a7565c95ae1f3c5bf43442cde854cabdbeee/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-V3-QC.zip)

已从新目录重开源工程并读取全部十张贴图。游戏内编译、材质流送、LOD 和实机换装验证由本机 Windows Codex 接手。命令和蒙皮资产路径位于源包 `UE426/Windows编译交接.md`。
