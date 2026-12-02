# 《剑星》EVE · 海军领缎面四件套 v1

[下载 Blender 源工程 ZIP（33.4 MiB）](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v1/SailorSatin-EVE09-Source.zip) · [查看云端跑跳回放](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v1/Motion.mp4) · [查看服装细节大图](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v1/Lookbook.jpg)

象牙白缎面短上衣配藏蓝方领和蝴蝶结，短裙的中心前长度约 25 厘米。白色过膝薄袜通过四根吊带连接内腰带。梅紫色内裤沿用参考图中的蕾丝后片、独立细带和长尾结，前片采用同色内衬。下载包面向初始 Planet Diving Suit (7th)，目标网格为 `CH_P_EVE_09`。

![四件服装在 Blender 试穿体上的正反面、布料和梅紫内裤背面](Lookbook.jpg)

## 云端动作检查

在 EVE 初始套装的 201 骨绑定上以 24 fps 计算 148 帧。步行取自原版 `Proto_Walk`，跑步、起跳与落地使用在同副骨架上制作的测试动作。视频以 12 fps 抽取隔帧画面，保持原速。

| 检查部位 | 云端结果 |
| --- | --- |
| 裙片与躯干、双腿、吊袜及蕾丝内层 | 每帧对烘焙后的网格进行三角面相交检查，三组均为 0 对相交。额外检查每帧 4,752 个裙片顶点和 4,608 个面中心。 |
| 腰头、袜口和吊带 | 腰头相对骨盆的最大漂移为 0.00 毫米，吊带端点间距变化最大 0.10 毫米，袜口取样点间距变化最大 0.12 毫米。 |
| 自由裙边 | 相对仅骨骼绑定的位置，跑步时最大额外位移 5.97 厘米，起跳至落地 3.38 厘米，收势末帧余量 0.10 毫米。 |
| 系带与跳跃 | 胸前和后腰系带自由段对下层布料及身体的三角面相交数为 0，跳跃时袜底最高离地约 22.44 厘米，落地帧回到基准地面。 |
| FBX | 单独重新导入后，4 个衣物网格和 201 骨层级一致，未绑定顶点数为 0。逐顶点色布料遮罩经回读校验。 |

解压整个 ZIP，打开 `SailorSatin-EVE09/SailorSatin.blend`。工程附带材质贴图、FBX、布料顶点色和厘米权重表、五个动作缓存，以及供 Windows 接续的说明。Windows UE4.26 合成、烹饪和游戏内跑跳实测是安装包发布前的下一阶段。

源工程 ZIP 的 SHA-256 为 `fcdd1f7e731afe135b6e85b6c092f08531a6ba501477803f28475a151a026b2f`。
