# 《剑星》海军领缎面四件套 v2.1

[下载 Blender 源工程（60.2 MiB）](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2.1/SailorSatin-EVE09-v2.1-Source.zip) · [同光前后对照原图](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2.1/Highlight-Comparison.jpg) · [整套试穿](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2.1/Lookbook.jpg) · [跑跳回放](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2.1/Motion.mp4)

真人参考里，藏蓝蝴蝶结的结翼和后领大部分呈深蓝，转折处有一层柔光。象牙白裙在宽褶上有亮面，折谷仍可辨认。v2.1 据此收低藏蓝的镜面和纤维反光，白缎只做小幅调整。领边白线、经纱与裙脚两道车线仍能在近景读出。

![同灯位下的藏蓝后领及胸前细节，左为 v2，右为 v2.1](Highlight-Preview.jpg)

## 同一套灯下的实测

在 EVE 09 试穿体上固定相机、曝光和随机种子。每对图先按对应材质槽选取同一批内部像素，再读取 Blender 场景线性镜面反射亮度的第 95 百分位。下表记录相对 v2 的变化。数值用于比较这两次渲染，照片只用于判断效果。

| 云端摄影棚灯位 | 藏蓝缎高光 | 象牙白缎高光 |
| --- | ---: | ---: |
| 正面柔光 | 降低 23.7% | 降低 13.3% |
| 侧背光 | 降低 32.1% | 降低 12.9% |

白缎的整体亮度第 95 百分位在两个灯位下的变化都小于 0.4%。织纹、缝线法线和白袜的透肤贴图沿用 v2。两种缎料各自更新了一张粗糙度图，材质槽的镜面反射参数写在 `exchange/UE4_materials.json`。对白缎和藏蓝缎，标准 UE4 非金属父材质的 `Specular` 起点分别为 0.310、0.255。

## 本地打开

解压整个 ZIP，在 Blender 4.3 或兼容版本打开 `SailorSatin-EVE09/SailorSatin.blend`。源工程包括四件衣物的 FBX、25 张材质图、五份布料缓存、厘米权重表和动作回放，目标为初始 Planet Diving Suit (7th)。

已复查云端 148 帧步行、跑步、起跳和落地，裙片对身体、内层衣物及吊袜三组三角面相交均为 0 对。已核对与 v2 的骨架姿势、蒙皮、两套布料 UV、五份缓存及 FBX 导出。Windows UE4.26 烹饪与游戏实测排在安装包发布前。

源工程 ZIP 的 SHA-256 为 `c3b1992fca73e93b5a0f0b93e024200e4fd421fa7690c849a96b4a726f3f1877`。
