# EVE 米白棉针织长袖与炭黑高腰短裤

适配《剑星》PC 版 EVE 初始套装 CH_P_EVE_09。当前下载为 V3 云端质检通过的可编辑源工程。Windows UE 4.26 烹饪、游戏内材质和动作仍待实测。

| 下载 | 内容 |
| --- | --- |
| [可编辑源工程 ZIP](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-Source.zip) | Blender 高低模、原始骨架、UE 骨骼网格 FBX、10 张 PBR 贴图、原始 LOD0 遮挡索引、Cloth 材质导入脚本与布料压缩样片 |
| [完整质检 ZIP](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/ivory-jersey-shorts/EVE09-IvoryJersey-V3-QC.zip) | 49 张原始 PNG、动作视频、逐帧 JSON、完整制作流程、实际执行脚本与返工日志摘录 |

包内根目录的 `V3-完整制作流程.md` 按实际顺序记录了裁片、布料解算、扫描材质、烘焙、修权、FBX 回读与 160 个姿势的检查方法。脚本和参数随质检包保存在 `Workflow/`。[在线阅读完整制作流程](Workflow.md)

想先看外观，可以打开三点棚光下的正面和背面，或在原尺寸下看棉纱与袋口针脚。[正面](C-studio-front.png) · [背面](C-studio-back.png) · [长袖针织微距](C-knit-macro.png) · [炭黑短裤袋口微距](C-twill-macro.png)

低模上衣 19,456 三角面、短裤 19,296 三角面。原版 201 根骨骼名称、层级和绑定姿势均回读通过。测试覆盖步行、抱臂、待机、跑跳和抬臂扭转。全部 160 个采样中，腰头互穿与同侧皮肤穿出均为零。步行三帧、抱臂七帧另有跨肢体接触无法逐点匹配原版碰撞位置，质检包附未标注原图、投影标注和具体帧号。[动作回放](D-motion.mp4) · [数值与制作记录](Review.md)

同一目录更新两件衣物的源工程和预览。解压后保持 Source、Maps、UE426 的相对位置。工程按实测扫描纹理制作。[Cotton Jersey](https://polyhaven.com/a/cotton_jersey) · [Denim Fabric](https://polyhaven.com/a/denim_fabric)
