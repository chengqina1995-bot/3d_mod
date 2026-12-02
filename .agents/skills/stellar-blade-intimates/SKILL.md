---
name: stellar-blade-intimates
description: 为游戏角色设计和生成可编辑的文胸、内裤与成套内衣。适用于从商品正背视图识别裁片、原创蕾丝与刺绣排花、透网拼缎、花边、镂空、蝴蝶结和系带，建立 Blender 样衣、PBR 贴图和《剑星》UE4.26 的材质交接。
---

# 游戏角色内衣生成

从一张主参考确定裁片，再确定网底、花纱、衬布及边饰的关系。用户指定的款式、配色与视角优先。没有明确款式时，从乳白波纹腰封开始，或按配置权重抽取。针织素底和小印花用作低密度选项。

## 选择参考

- 在[款式参考册](references/款式参考册.md)查形制、视角、待核对项和 5×5 设计矩阵。两批 17 张图的编号与原消息内顺序对应。第二批是当前风格的主参考。
- [逐图档案](config/photo-references.json)记录可见特征、制作推定和对应预设。[款式预设](config/styles.json)定义 16 种参数组合、9 组色板、各类抽样权重和缺省款。A03 与 B01 共享黑色花腰基础版型。随机选样时，素底图案的类别权重为 4%。同类里 B 批的每张图使用 A 批两倍的抽样权重。
- [版型与面料搭配](config/design-matrix.json)有 25 格设计提案。[品牌商品库](config/retail-library.json)作为可选参考，保留 60 种款料组合与 50 个品牌商品链接。通过记录中的 `evidence` 区分实物对应与设计推演，查商品标签确认成分。
- 对只有一面的款式，将未见面的形状标为设计推定。需要上下装成套时，根据下围、杯口与花位设计配套文胸。袜口、腿圈、腰链分别视为配件，按需要另做。

## 生成

在本技能目录运行。列出款式和检索品牌只需 Python 3。生成使用 Python 3、NumPy、Pillow 和 Blender 4.x，命令在 Blender 4.3.2 下试跑。Windows 可通过 `--blender` 指定 blender.exe，输出目录使用新路径。

```bash
python scripts/generate.py --list
python scripts/generate.py --list-cells
python scripts/generate.py --retail-search 网
python scripts/generate.py --reference B05 --pieces brief --retail negative --design-cell window-dot --size 1024 --preview --out build/b05-brief
python scripts/generate.py --preset ivory-wave --pieces set --hip-mm 960 --bust-mm 880 --out build/ivory-set
python scripts/generate.py --random --seed 42 --pieces bra --size 512 --out build/bra-study
```

`--reference` 按图选样，`--preset` 按版型选样，`--random` 按六类的权重选样。固定种子可重现花型。`--pieces` 选择下装、文胸或整套，尺寸输入单位为毫米，用于缩放通用基形的水平围度。`--retail` 和 `--design-cell` 把所选商品与追加设计说明写进配方，供进一步排花、拼料和精修使用。照片与预设决定脚本实际生成的网格。

## 使用源工程

1. 打开 `intimates.blend`。裁片、带条、孔边与系结可独立编辑。文胸和下装使用通用尺寸。输出目录内的 `recipe.json` 保存款式、尺寸、色板、参考和种子，`mesh-report.json` 记录物件与真实开窗。
2. `textures/` 中有花纱、网纱、缎面、素片、带条、印花六组纹理。每组有基础色 BC、粗糙度 Rough、切线法线 N_GL、覆盖 Coverage。工程使用的图像已内嵌。ClothUV 将 64 mm 的纹样按物理尺度重复。图案分布、布边肌理及上色按[生成流程与材质规范](references/生成流程与材质规范.md)复核。
3. 使用 `--preview` 生成同光正视、背视和细节图。渲染时中性试布背板隔开两片透网。背板在保存的工程里位于隐藏集合 `STUDIO | Neutral backing`。需要重现照片时打开该集合的渲染可见性。交付网格只选服装。
4. 为真实角色工作时读取目标身体、骨架、原衣 UV 和材质槽。对齐静止姿态、重投影权重，检查腿口、肩带和系带锚点。原材质若需要单张 0–1 UV，把工作纹样烘焙至目标 UV0，按原材质实际输入处理遮罩和法线。按用户要求继续游戏端烹饪或实机检查。

每次交付标注参考图、哪些结构属推定、使用的尺寸、已做的检查及绑定状态。源工程可用作服装加工起点。
