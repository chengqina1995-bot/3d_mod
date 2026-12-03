# 《剑星》海军领缎面四件套 v2

[下载可编辑源工程（59.5 MiB）](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2/SailorSatin-EVE09-Fabric-v2-Source.zip) · [新版布料特写](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2/Fabric-Closeup.jpg) · [整套试穿图](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2/Lookbook.jpg) · [跑跳回放](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2/Motion.mp4)

这版在初始 Planet Diving Suit (7th) 的象牙白短上衣、藏蓝海军领、回折短裙和白色吊带过膝袜上重做了织物表面。套装中还包含梅紫色蕾丝内裤。两组对照均拍自在 EVE 09 骨架上绑定的实际衣片，使用摄影棚试穿体。整套试穿图的远景使用轻度采样降噪，两组材质对照保留原始渲染细节。[缎面对照原图](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2/Satin-Comparison.jpg) · [过膝袜对照原图](https://raw.githubusercontent.com/chengqina1995-bot/3d_mod/main/mods/stellar-blade/sailor-satin/v2/Stocking-Comparison.jpg)

## 白缎与藏蓝缎

经面缎的长浮线和稀疏固结点分别调节细法线与粗糙度，亮带随衣片弧面和经向延伸。近看可辨领边车线、袖口聚褶、裙腰收量和裙脚回折的双道针脚。布纹走 UV0，接缝和小褶使用第二套 UV。FBX 附各材质槽的贴图对应和法线接法。

![衣身、藏蓝领和裙边在同机位下的 v1 与 v2 对照](Satin-Comparison.jpg)

## 珍珠白过膝袜

袜身用连贯的针圈分布纱线与空隙，侧光能带出纵行的起伏；单层覆盖平均约 45.5%。袜口用了另一组双层罗纹，节距约 1.5 毫米，平均覆盖约 84.9%。袜身在 4 × 4 像素的样片缩图中，平均覆盖仍约 45.5%。色相、透底和侧光观察取自 Filament 的项目参考记录。两版近摄使用相同的试穿面、灯光和曝光，最后一行单独比较新版两种灯位。[Filament 织物实验室](https://play.liyue.io/filament/) · [项目参考记录](https://github.com/chengqina1995-bot/3d_mod/blob/main/.agents/skills/stellar-blade-hosiery/references/filament.md)

![上缘罗纹、袜身针圈和侧光的对照](Stocking-Comparison.jpg)

## 工程与检查

解压整个 ZIP，打开 `SailorSatin-EVE09/SailorSatin.blend`。工程内含 25 张材质图、四件衣物的 FBX、五个动作缓存、布料权重和 UE4.26 接线说明。相对于 v1，44 个衣片及试穿面对象的顶点、拓扑、UV0、材质分区与蒙皮一致；逐帧比对的 201 骨姿势及五个动作缓存也一致。FBX 回读确认四件均保有两套 UV，15 个导出材质槽均已核对。

云端重查了 148 帧步行、跑步、起跳和落地。裙片对身体、内层衣物、吊袜三组的网格相交均为 0 对。跑步使用在原骨架上编排的动作，裙边最大额外摆量 5.97 厘米；起跳至落地为 3.38 厘米。Windows UE4.26 烹饪和游戏内实测仍待完成，本次按约定发布源工程。

ZIP 的 SHA-256 为 `7526ce881c60729c8e3322ad8b50807b2d95c33aa2c978bae608cf82d2116b33`。
