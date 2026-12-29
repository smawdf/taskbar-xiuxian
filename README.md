# 任务栏修仙录

一个直接显示在 Windows 任务栏上的武侠修仙放置点击游戏。

任务栏里会持续显示境界、修为、灵气和运功按钮。点击运功可以叠加连击，自动修炼会持续增长修为。点击“详情”可以进入完整养成面板，处理功法、炼体、洞府、兵器、门派和江湖探索。

## 游戏内容

- 手动运功与连击奖励
- 自动修炼和最长 8 小时离线收益
- 九个境界和突破系统
- 青云宗、百草谷、天机阁三条门派路线
- 功法、炼体、洞府、兵器四类养成
- 丹药和灵石资源
- 江湖探索和随机奖励
- 本地存档，关闭程序后保留进度
- Windows 任务栏常驻显示，详情面板按需打开

## 运行

下载 Release 中的 `TaskbarXiuxian-windows-x64.zip`，解压后运行 `TaskbarXiuxian.exe`。

程序会显示在真实 Windows 任务栏中。右键任务栏区域可以打开修炼面板或退出游戏。存档位于 `%APPDATA%\TaskbarXiuxian\save.json`。

## 从源码运行

```powershell
python -m pip install -r requirements.txt
python main.py
```

## 打包

```powershell
./build.ps1
```

当前版本优先支持 Windows 10 和 Windows 11 的底部任务栏，后续会补充侧边任务栏和多显示器定位。
