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
