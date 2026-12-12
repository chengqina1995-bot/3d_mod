# 给伊芙的裙摆设置运动

## 先按版型确定活动范围

| 版型 | 跟随身体的部位 | 应该能看见的运动 |
| --- | --- | --- |
| 贴身直筒、包臀裙 | 腰、臀部紧贴区由原衣蒙皮控制 | 抬腿时前片局部让位，两腿之间的布仍连成一片。若两边被腿分别拖走，沿[整条后摆](下装与鞋跟试穿.md)检查两侧与中央的相对运动。 |
| 外扩、百褶短裙 | 腰头固定，褶子在上臀逐渐打开 | 转身开始时下摆落后于腰头，急停后回摆并收稳。布样的活动范围从腰头 0 平滑增加到下摆 4.8 厘米。 |

以上数值是本布样的调试起点，按裙长、褶深和动作幅度调整。已有兼容的裙骨与动态驱动时，先沿用原有骨链、权重和动画，再按裙长重新分配下摆权重。6759 当前两个身形的 LOD0 裙片 `CorrespondClothAssetIndex=-1`，网格未带 Clothing Asset，现款依赖骨骼蒙皮。单换布料贴图会改变反光与织纹，独立摆动需要新增或复用可工作的变形驱动。

## 从 Blender 布样到 UE4.26

1. 布样的腰部驱动带着裙腰和碰撞体一起转动。髋部和左右大腿各有碰撞体。腰头顶点的 `WaistPin` 权重为 1，下摆逐渐放开。另有 `MaxDistance_cm` 点属性，用来记录随高度变化的目标活动范围。动态解算在细分和加厚之前，只计算一层连续裙片。
2. 到目标人物上，先把静态腰线、臀围和褶面贴合在对应 EVE 身形，再转移权重。用真实人物的骨架与兼容 Physics Asset。腰头应跟骨盆同步运动；膝、腿活动时避免左右大腿跨侧拉扯裙面。已有布料的目标优先复用它的区段与碰撞配置。
3. 使用 UE4.26 的 NvCloth 流程时，在 Skeletal Mesh 编辑器的 LOD0 选中裙片区段，使用 **Create Clothing Data from Section** 创建数据并指定 Physics Asset，再将 Clothing Data 应用到对应区段。检查激活的布料遮罩目标为 **Max Distance**，在腰头绘制 0，往下平滑放开。Blender 的 `WaistPin` 和 `MaxDistance_cm` 仅作参照，普通 FBX 导入后应在 UE 中确认或重建实际布料数据。跨槽下摆、重导后的 section 和各目标 LOD 也要逐一核对。[Epic 布料工具](https://dev.epicgames.com/documentation/en-us/unreal-engine/clothing-tool?application_version=4.27)
4. 用骨盆、左右大腿的简化胶囊做首轮碰撞。先贴合站姿并留出布厚，再看跨步和转体。腰线漂移先检查固定区和骨权重，急停后久久晃动再加阻尼，褶子易塌再调弯曲刚度，裙摆粘腿则查活动范围与碰撞体外扩。需要限制布面向内穿入时再调 Backstop 距离与半径。一次只改一组参数并重播同一动作。[Epic 布料参数](https://dev.epicgames.com/documentation/en-us/unreal-engine/clothing-tool-properties-reference?application_version=4.27)

## 看得见的验收条件

- 贴图在正面柔光、掠射侧光下分别查看。黑裙褶谷还能读出层次，白裙褶峰保留起伏，格纹沿同一片布折入褶谷。近景能看到经纬细节，拉回正常游玩距离后阴影和格边稳定。
- 连续播放静立、走跑起停、转身和深屈膝。腰头应跟住骨盆。下摆摆动应有方向且逐步收稳。逐一看臀后、大腿内外侧与裙边，尤其是跨步、转身和切换 LOD 时。
- 分开记录布料纹理是否编译、区段是否绑定、离线动作是否稳定、实机尝试了哪些动作。示例的 15 张贴图、1 个母材质和 5 个面料实例已在本机 UE 4.26.2 烘焙到 Windows。演示布样在 Blender 实际播放 108 帧，转身时测得裙摆相对纯骨骼跟随约 10 毫米的额外位移，腰头紧跟驱动。该数值仅针对示例动作。CNS 成品的动作表现以对应游戏套装为准。

Epic 公共文档使用 4.27 页面。本机的烘焙记录对应实际 UE 4.26.2。贴图色彩空间与遮罩设置另见 [Epic 材质输入](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs?application_version=4.27)和 [Epic 纹理遮罩](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-texture-masks?application_version=4.27)。
