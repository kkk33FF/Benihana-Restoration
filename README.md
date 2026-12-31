# Benihana-Restoration

《越えざるは紅い花 ～対の月～》Steam 版的非官方剧情补全工具。仅限成年 明确了解自己做了什么的人使用。

**[下载 BenihanaRestorer.exe](https://github.com/kkk33FF/Benihana-Restoration/releases/latest)** · [许可](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.txt)

该项目从玩家自己的 PC 版封包读取剧本、语音和画面，在本机为 Steam 版的越えざるは紅い花 ～対の月～生成补全补丁。仓库和发行程序均不附带游戏资源。请勿上传封包、存档或生成后的补丁。违者后果自负。

## 使用

1. 退出游戏，备份游戏目录下的 `Benihana_Data/Temp`。建议使用 Windows 10/11 x64，安装 .NET Framework 4.8，游戏所在盘预留 3 GiB。
2. 运行 `BenihanaRestorer.exe`，确认 Steam 目录含有 `Benihana.exe`。
3. 点击封包栏，选择下表中的剧本文件。语音和画面封包需要放在同一目录。
4. 选择是否扩展回想，确认年龄后点击「安装补丁」。完成后从 Steam 启动。

| 来源 | 选择的剧本 | 同目录需要 | 新增片段 |
|---|---|---|---:|
| 初代简体中文汉化版 | `ysbin.ypf` | `ysbin.ypf.org`、`voice.ypf`、`cg.ypf` | 24 |
| 初代日版 | `ysbin.ypf` 或汉化目录的 `ysbin.ypf.org` | `voice.ypf`、`cg.ypf` | 24 |
| 五周年版 | `ysbin.ypf` | `voice.ypf`、`cg.ypf` | 12 |

初代两种版本任选其一。五周年版可以单独安装，也可以和初代合装。日版和五周年的新增正文均为日文。请自行购买正版游戏。

中国大陆地区的简体中文汉化版按游戏语言显示中文或日文。仅验证过与汉化版保留的原始日文剧本一致的封包。

注意！译文游戏相关版权仍归原作者所有。请尊重汉化组心血，禁止魔改二传修改等行为

## 卸载与存档

退出游戏，选择相同的 Steam 目录，点击「卸载补丁」并再次确认。工具会恢复原版资源索引，移除由工具管理的补丁资源。保留旧版工具的备份文件名，便于识别已有安装。

- 请保留一份进入补全片段前的存档。卸载后，片段中途的存档可能无法读取。
- Steam 更新、其他补丁、不同发行版本可能导致文件校验失败。请勿跳过校验。
- 局部路线通过实机测试。反馈问题时请说明来源版本、路线、操作步骤和错误信息，隐去本机路径等个人信息。

## 从源码构建

使用 Windows x64、Python 3.12、PowerShell 和 .NET Framework 4.8。请在单独的虚拟环境中构建。需要 [VNTranslationTools](https://github.com/arcusmaximus/VNTranslationTools) 的 VNTextPatch.Shared.dll，构建脚本会校验版本。当前使用的文件来自 GalTransl_DumpInjector 所附的 VNTextPatch 目录，文件版本号相同也可能存在差异。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest -v test_patch
.\package.ps1 -SharedDll 'C:\Dependencies\VNTextPatch.Shared.dll'
```

输出文件为 `dist/BenihanaRestorer.exe`。构建过程不需要游戏文件。单元测试使用临时目录与合成数据。

- `sources.py`、`extract.py`、`reader.cs` 负责封包识别与剧本读取。
- `build.py`、`insert.py`、`replays.py` 负责剧情分支和回想。
- `assets.py`、`bundles.py`、`dual_catalog.py` 负责转换和资源注册。
- `verify.py`、`stage.py`、`installer.py` 负责校验、安装与回滚。

本项目只适配上述作品。脚本编号、资源标识和文件指纹用于定位玩家本机的内容。

## 授权

按 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans) 公开。允许非商业使用、修改和分享。请注明作者和来源，提供许可链接，并标明所做修改。分享改编版本时请使用相同许可或该协议允许的兼容许可。

第三方组件遵循各自的许可，详见 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)。该许可不涵盖游戏本体、原作素材或汉化组译文。本项目与游戏开发商、发行商及汉化组无隶属关系。
