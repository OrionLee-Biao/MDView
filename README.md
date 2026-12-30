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

不传文件路径时显示欢迎文档。仅打开可信的本地 Markdown 文件。支持用独立段落 `<a id="career-roadmap"></a>` 设置页内锚点，再用 `[跳转](#career-roadmap)` 链接。其他原始 HTML 和远程图片默认不渲染。

在同一桌面会话中连续打开文件，每份文档仍有独立窗口，但可复用 WebKit 进程。从桌面启动时，关闭最后一个窗口后会保留一个空白阅读视图 15 秒，方便快速打开下一份文档。每次打开都重新读取文件。从交互式终端首次启动时，关掉最后一个窗口即退出。

## 桌面入口和 Dock 图标（可选）

在项目根目录执行以下命令，为当前用户安装启动器。启动器使用项目的绝对路径，移动项目后需重新执行。不会更改 Markdown 默认打开方式。

```bash
data="${XDG_DATA_HOME:-$HOME/.local/share}"
desktop-file-install --dir="$data/applications" \
  --set-key=Exec --set-value="\"$PWD/mdv\" %f" mdview.desktop
update-desktop-database "$data/applications"
```

Dock 和窗口均使用系统主题的文本编辑器图标（`accessories-text-editor`）。保存正在编辑的内容，退出 MDView，等几秒再重新打开。

## 快捷键

| 快捷键 | 操作 |
| --- | --- |
| Ctrl + O | 打开文档 |
| Ctrl + F / Esc | 切换查找 / 关闭查找 |
| Ctrl + E | 编辑 Markdown 源码 |
| Ctrl + S | 在编辑窗口保存并返回阅读 |
| Ctrl + 滚轮 / Ctrl + 0 | 缩放 / 恢复默认缩放 |

## 开发与测试

- `mdv` 负责进程注册和启动；`mdview/desktop.py` 管理 GTK 窗口、文件操作和 WebKit 生命周期。首次导航到达 `COMMITTED` 后才显示阅读区，避免 WebKit 进程启动时同步绘制空页面。
- `mdview/file_watch.py` 使用 GIO 监视当前文件，合并 100 毫秒内的连续保存通知。只有创建监视器失败时才每 2 秒检查一次。切换文档或关闭窗口会取消原监听及待处理的刷新。
- 不超过 64 KiB 且没有图片的文档使用软件绘制，其他文档使用 WebKit 默认的硬件加速策略。普通滚轮和触控板由 WebKit 处理，Ctrl + 滚轮用于缩放。加载完成时不会强制回到页首。
- `mdview/rendering/`：`renderer.py` 负责 Markdown、页面拼装和代码高亮，`navigation.py` 负责锚点与标题目录，`math_plugin.py` 负责公式语法。按需加载 Pygments 生成浅色和深色高亮，避免滚动时对每个代码片段应用 CSS 滤镜。
- `mdview/page/`：`欢迎.md` 是默认文档。`page.js` 处理页面交互和 KaTeX。`mermaid.js` 用 IntersectionObserver 观察图表。首张图进入视口或距视口上下边缘 320 像素以内时才加载本地 Mermaid 库，后续图表也仅在接近视口时渲染。若原图失败，会尝试将独立的反向连线 `A <--|"标签"| B` 改写为 `B -->|"标签"| A` 重试，不修改文件。仍失败时可展开查看错误与原始源码。`style.css` 定义布局与主题。修改背景色时应确保 WebView 底色继续跟随页面。

```bash
# 项目根目录，无需图形桌面
python3 -m unittest discover -s tests/rendering

# 图形桌面会话：全部测试（含 tests/desktop 下的 WebKit 检查）
python3 -m unittest discover
```

### Markdown 兼容性回归

`tests/corpus.py` 把 Markdown 源文与预期结果放在一起。新增语法或修复兼容性问题时，添加一个能复现问题的样例。`tests/desktop/test_corpus.py` 用真实阅读窗口逐个打开临时文件，在常规窗口下分别测试自动、浅色、深色主题，并在自动主题下加测 560 像素窄窗口。检查正文结构、目录目标、图片加载、图表、页面和侧栏溢出、原文件字节，还会在长文档中点击末尾和开头的目录项验证跳转。该测试已包含在全量测试中，不做像素级比对。

```bash
python3 -m unittest tests.desktop.test_corpus

# 生成一份保留在临时目录的样例，便于人工检查排版
samples=$(python3 -m tests.corpus)
./mdv "$samples/混排与反向箭头.md"
```

## 离线资源

`assets/` 包含 [Mermaid](assets/mermaid-LICENSE) 和 [KaTeX](assets/katex-LICENSE) 的前端资源，随项目保留各自的许可声明。
