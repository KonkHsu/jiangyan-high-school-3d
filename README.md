# 江苏省姜堰中学 · 校园漫游

这是一份依据公开照片、航拍影像和地图资料制作的姜堰中学本部三维模型，**仅作近似还原，并非 1:1 复刻**。资料拍摄于不同年份，楼高、楼距和室内布局多为估算，实际校园可能已有变化。

![校园模型鸟瞰，近处是田径场，林荫大道另一侧是篮球场和蓝顶体育馆，远处是教学楼群](campus.jpg)

## 从南门出发

打开 [校园漫游网页](姜堰中学_校园漫游.html) 的文件页，点击右上角的下载按钮（Download raw file），再用 Chrome、Edge 或 Safari 打开下载好的 HTML 文件。只需这一个文件，即可离线参观。

从南门的校名墙左侧走进林荫大道，左手边是田径场，右手边是篮球场。沿路往前走，或按 **M** 打开地图，从 28 个地点中选一处直接到达。

- **五四堂**　到正门前看看青砖和红瓦。建模时，校园的整体比例就参考了[公开史料](https://www.sohu.com/a/286367953_733267)中五四堂的尺寸，长约 31.2 米，宽约 16 米。
- **教室门口**　面向后门，按 **E** 开门，走到窗边看看庭院。再从地图选「东向旋梯」，换个角度看教学楼的外廊。
- **体育馆二层**　按 **G**，可以在排球场和会场之间切换。想看全场，可以从地图转到「东看台」。
- **田径场**　按 **T**，看看同一片跑道在白天、黄昏和夜晚的样子。

用 **W A S D** 行走，拖动鼠标转向。按 **R** 回到南门，按 **?** 查看全部操作。使用触屏时，左手拖动摇杆，右手滑动画面，点右上角的地图切换地点。

## 校园渲染图

<p align="center">
  <a href="renders/31-courtyard.jpg"><img src="renders/31-courtyard.jpg" width="49%" alt="采光庭院旁的教学楼与圆窗" title="采光庭院" /></a>
  <a href="renders/09-staircase.jpg"><img src="renders/09-staircase.jpg" width="49%" alt="连接各层外廊的东向旋梯" title="东向旋梯" /></a>
</p>
<p align="center">
  <a href="renders/22-corridor.jpg"><img src="renders/22-corridor.jpg" width="49%" alt="阳光穿过砖红色立柱，落在教室外的走廊上" title="教学楼外廊" /></a>
  <a href="renders/19-classroom.jpg"><img src="renders/19-classroom.jpg" width="49%" alt="从教室后排望向讲台和黑板上的方圆图示" title="教室后排" /></a>
</p>
<p align="center">
  <a href="renders/40-gymnasium.jpg"><img src="renders/40-gymnasium.jpg" width="49%" alt="体育馆二层的会场、舞台与看台" title="体育馆二层" /></a>
  <a href="renders/37-north-gate.jpg"><img src="renders/37-north-gate.jpg" width="49%" alt="从广茂路望向北门的校名墙和穹顶" title="广茂路北门" /></a>
</p>

## 模型与资料

教室里的板书、课表、家具和房间用途均为示意。模型仅供参观，不能作为实地导航或测量依据。

<details>
<summary>用 Blender 查看或编辑模型</summary>

下载 [Blender 工程](江苏省姜堰中学.blend)，用 Blender 5.2 打开。初始视角在教室后排。切换到第 **1** 帧看校园鸟瞰，第 **17** 帧看总平面，第 **48** 帧看东向旋梯。时间轴上共设有 52 个机位。

工程内嵌了[建模脚本](姜堰中学.py)，查看模型无需运行脚本。想从头生成模型，可以在安装了 Blender 的电脑上运行以下命令进行试建，`--nosave` 表示不保存工程。

```sh
blender --background --factory-startup --python-exit-code 1 --python "姜堰中学.py" -- --nosave
```

</details>

<details>
<summary>查阅公开参考资料</summary>

- [北门近照](https://www.sohu.com/a/420248866_205298) · [校园航拍](https://www.douyin.com/video/7080444101090479367) · [校园近景](https://www.douyin.com/note/7326102074930875663) · [教学楼与旋梯](https://www.zhihu.com/question/28120142/answer/966640864)
- [学校频道](https://www.jycfd.cn/jyzx/) · [教室照明改造](https://www.jycfd.cn/html/album/1383/2020/10-09/092447176-19720.html) · [教室](https://www.jycfd.cn/html/album/1383/2020/12-15/091449928-21322.html) · [教研活动](https://www.jycfd.cn/html/album/1383/2023/10-25/100655362-51550.html)
- [体育馆](https://www.sohu.com/a/345335731_720413) · [场馆内部](https://www.jycfd.cn/html/album/1383/2024/01-23/103612234-124033.html) · [会场](https://www.sohu.com/a/476575867_121123864) · [看台与窗帘](https://www.jycfd.cn/html/album/1383/2023/10-23/202228346-49065.html) · [运动场](https://www.jycfd.cn/html/album/1383/2024/01-23/110822383-124040.html)
- [校界与道路](https://www.openstreetmap.org/way/448900858) © OpenStreetMap contributors，[ODbL](https://www.openstreetmap.org/copyright) · [Esri World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9)

</details>

## 使用许可

欢迎免费修改和分享，**仅限非商业用途**。模型与渲染图采用 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)，建模脚本和漫游程序适用[非商业代码许可](LICENSE.md#代码)。分享时请保留作者署名和许可说明，改过的地方请一并注明。

分享修改后的模型或图片时，可以这样署名。

> 《[江苏省姜堰中学 · 校园漫游](https://github.com/KonkHsu/jiangyan-high-school-3d)》© 2026 KonkHsu，采用 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。本版调整了光照和材质。

请按实际情况替换示例中的改动说明。第三方资料沿用各自的许可，详见[完整使用条款](LICENSE.md)。
