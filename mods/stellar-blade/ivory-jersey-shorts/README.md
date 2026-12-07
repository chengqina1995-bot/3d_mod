# EVE 米白棉针织长袖与炭黑高腰短裤

V3.1 适配《剑星》PC 初始套装 `CH_P_EVE_09`。本次修整上衣下摆、肩袖、动态胸桥和棉针织褶皱。云端已完成 FBX 与动作质检，下一步由本机 Windows Codex 在 UE 4.26 工程中编译和实测。

| 下载 | 内容 |
| --- | --- |
| [Windows 编译源包 · 76.45 MB](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-Source.zip) | 可编辑 Blender 高低模、原装 201 骨、FBX、十张 PBR 贴图、遮挡面清单、导入器及 `UE426/Windows编译交接.md` |
| [V3.1 完整质检包 · 18.60 MB](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-V3.1-QC.zip) | 53 张原尺寸 PNG、160 帧动作视频、逐帧数据、完整制作流程、实际脚本、日志摘要及 SHA-256 清单 |

**先看成衣。** 正背面和腰口为棚灯下的最终材质，针织特写拍摄 35 mm 宽度量级的实际布面。[正面](C-studio-front.png) · [背面](C-studio-back.png) · [腰口](C-studio-waist.png) · [针织线圈](C-knit-macro.png) · [短裤袋口](C-twill-macro.png)

**看动作修复。** 上衣下摆与裤腰同高度的径向间距为 1.81–1.86 mm。步行、待机和坐姿的胸桥局部最深内凹从最高 4.48 mm 降至 0.34 mm 以内。160 个样本腰头相交和同侧露肤均为零。另有 3 个步行与 6 个坐姿样本出现手与服装的跨肢体接触，质检包给出了帧号与近景。[动作视频](D-motion.mp4) · [步行胸桥材质近景](D-chest-walk-fabric.png) · [抬臂后肩原图](D-contact-rear-collar-reach-plain.png)

源包解压后保持 `Source`、`Maps`、`UE426` 的相对位置。Windows 实际使用的 Skeleton 路径、游戏版本和目标槽位以本机工程为准。[质检记录](Review.md) · [完整操作流程](Workflow.md)
