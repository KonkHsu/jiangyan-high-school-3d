# 江苏省姜堰中学三维模型

[Blender 工程](江苏省姜堰中学.blend) · [建模脚本](姜堰中学.py) · [离线漫游](姜堰中学_校园漫游.html)

本部校园的可编辑三维复原，包含教学楼、五四堂、体育馆、田径场和校园景观。建筑及室内陈设由程序生成。模型以米为单位，部分尺寸和房间用途根据不同时期的资料估算，仅供展示与建模参考。

## 离线漫游

下载并用支持 WebGL 2 的新版浏览器打开 `姜堰中学_校园漫游.html`。地图、几何和通行数据已内嵌，可单独使用。

按 **M** 选择「教室门口」，靠近门扇按 **E** 开门，再按 **W** 进入。拖动鼠标转向，按 **T** 切换光线，按 **G** 切换体育馆布置。按 **?** 查看完整操作。

## Blender

用 Blender 5.2 打开 `江苏省姜堰中学.blend`，无需安装插件或运行脚本。初始视角在教室后排。时间轴的 52 帧分别对应 52 个机位，按小键盘 **0** 进出相机视图，按 **F12** 渲染。

| 帧号 | 视角 |
| --- | --- |
| 1、17 | 校园鸟瞰、总平面 |
| 19、29、48 | 教室、三层横翼、旋梯 |
| 40–45 | 体育馆会场与看台 |
| 46、47 | 排球场 |
| 51、52 | 教学区与北门上空 |

工程内嵌的 `姜堰中学.py` 与独立脚本一致。要复查当前模型，在对象模式下打开「脚本」工作区，选择 `建筑复查.py`，把鼠标移到文本编辑器中，按 **Alt + P**。复查完成后会回到原机位。

如需从空场景验证建模脚本，在仓库目录执行以下命令。将 `blender` 换成本机可执行文件路径即可。

```sh
blender --background --factory-startup --python-exit-code 1 --python "姜堰中学.py" -- --nosave
```

用 `--out` 指定空目录可生成工程，生成前请移除 `--nosave`。加上 `--render 1,19,48` 可渲染指定机位。

## 资料

外景和室内资料整理于 2026 年 12 月 24–26 日。引用影像仅作观察，未作为纹理打包。

- [北门近照](https://www.sohu.com/a/420248866_205298) · [校园航拍](https://www.douyin.com/video/7080444101090479367) · [校园近景](https://www.douyin.com/note/7326102074930875663) · [教学楼与旋梯](https://www.zhihu.com/question/28120142/answer/966640864)
- [学校频道](https://www.jycfd.cn/jyzx/) · [教室照明改造](https://www.jycfd.cn/html/album/1383/2020/10-09/092447176-19720.html) · [教室](https://www.jycfd.cn/html/album/1383/2020/12-15/091449928-21322.html) · [教研活动](https://www.jycfd.cn/html/album/1383/2023/10-25/100655362-51550.html)
- [体育馆](https://www.sohu.com/a/345335731_720413) · [场馆内部](https://www.jycfd.cn/html/album/1383/2024/01-23/103612234-124033.html) · [会场](https://www.sohu.com/a/476575867_121123864) · [看台与窗帘](https://www.jycfd.cn/html/album/1383/2023/10-23/202228346-49065.html) · [运动场](https://www.jycfd.cn/html/album/1383/2024/01-23/110822383-124040.html)
- [校界与道路](https://www.openstreetmap.org/way/448900858) © OpenStreetMap contributors，[ODbL](https://www.openstreetmap.org/copyright) · [Esri World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9)
