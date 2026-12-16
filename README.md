# MDView

面向 Linux 桌面的本地 Markdown 阅读器。使用 GTK 3 和 WebKitGTK，默认打开阅读视图，需要修改时才创建原生 Markdown 源码编辑窗口。

支持标题目录、代码高亮与复制、表格、本地图片、Mermaid 流程图、KaTeX 公式、浅色和深色主题。文件在外部保存后，阅读视图会自动刷新。

## 运行（Ubuntu 26.04）

```bash
sudo apt install git python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 python3-markdown-it python3-pygments
git clone https://github.com/OrionLee-Biao/MDView.git
cd MDView
./mdv README.md
```

不传文件路径时显示欢迎文档。仅打开可信的本地 Markdown 文件。原始 HTML 和远程图片默认不渲染。

## 桌面入口和 Dock 图标（可选）

在项目根目录执行以下命令，为当前用户安装图标和启动器。启动器使用项目的绝对路径，移动项目后需重新执行。不会更改 Markdown 默认打开方式。

```bash
data="${XDG_DATA_HOME:-$HOME/.local/share}"
desktop-file-install --dir="$data/applications" \
  --set-key=Exec --set-value="\"$PWD/mdv\" %f" \
  --set-key=Icon --set-value="$PWD/assets/mdview.png" mdview.desktop
update-desktop-database "$data/applications"
```

启动器直接使用项目中的 PNG，避免依赖图标主题缓存。保存正在编辑的内容，退出 MDView，等几秒再重新打开。

## 快捷键

| 快捷键 | 操作 |
| --- | --- |
| Ctrl + O | 打开文档 |
| Ctrl + F / Esc | 切换查找 / 关闭查找 |
| Ctrl + E | 编辑 Markdown 源码 |
| Ctrl + S | 在编辑窗口保存并返回阅读 |
| Ctrl + 滚轮 / Ctrl + 0 | 缩放 / 恢复默认缩放 |

## 测试

在图形桌面会话中运行 `python3 test_search.py` 和 `python3 test_theme.py`。

## 离线资源

`assets/` 包含 [Mermaid](assets/mermaid-LICENSE) 和 [KaTeX](assets/katex-LICENSE) 的前端资源，随项目保留各自的许可声明。
