"""Deterministic Markdown samples. Run python3 -m tests.corpus to keep a copy."""

from pathlib import Path
from tempfile import mkdtemp


# Each sample pairs source with expected CSS counts or exact text (one match).
SAMPLES = {
    '标题与锚点': ('''# 中文标题
## 重复
## 重复
### 第三级
#### 第四级
##### 第五级
###### 第六级

下划线标题
=========

<a id="career-roadmap"></a>

[前往路线](#career-roadmap)

## Career Roadmap
''', {'nav a': 9, 'h1': 2, 'h6': '第六级', 'h2#重复-1': '重复',
      '#career-roadmap': '', 'h2#career-roadmap-1': 'Career Roadmap',
      'article a[href="#career-roadmap"]': '前往路线'}),
    '行内语法': (r'''**粗体** *斜体* ***组合*** ~~删除~~ `a < b` &amp; \*字面星号\*
下一行\
强制换行

---

<https://example.org> 和 [参考][ref]

[ref]: https://example.org/docs "文档"
''', {'article strong': 2, 'em': 2, 'em strong': '组合', 's': '删除', 'code': 'a < b',
      'br': 1, 'hr': 1, 'article a': 2, 'a[title="文档"]': '参考'}),
    '嵌套列表': ('''3. 第三项
4. 第四项
   - [X] 完成
   - [ ] 待办

> 第一层
>
> > 第二层 **引用**

- [x] 独立任务

  补充说明
''', {'ol[start="3"] > li': 2, 'ol ul li:first-child': '☑ 完成',
      'ol ul li:last-child': '☐ 待办', 'blockquote blockquote strong': '引用',
      'article > ul li p:first-child': '☑ 独立任务'}),
    '表格与公式': (r'''| 名称 | 说明 | 公式 |
| :--- | :---: | ---: |
| **距离** | A\|B | $x^2$ |
| `v` | 速度 | $\frac{d}{t}$ |

> 行内 \(a+b\)

$$
\sum_{i=1}^n i = \frac{n(n+1)}2
$$

```math
x^2+y^2=z^2
```
''', {'th': 3, 'tbody tr': 2, 'td strong': '距离', 'tr:first-child td:nth-child(2)': 'A|B',
      'td .katex': 2, 'blockquote .katex': 1, '.katex-display': 2, '.katex-error': 0}),
    '代码隔离': ('''```python
print("$x$ <tag>")
```

~~~unknown-lang
<a id="example"></a>
~~~

    indented code

````markdown
```mermaid
A --> B
```
````

`$not_math$`
''', {'pre': 4, 'pre button': 3, 'pre.highlight:first-child code span.nb': 'print',
      'pre:nth-of-type(2) code': '<a id="example"></a>\n', 'p code': '$not_math$',
      'pre.mermaid': 0, '.katex': 0, '#example': 0}),
    '本地图片 空格': ('''![本地图](<图 标.svg> "本地文件")

[另一个文件](标题与锚点.md)
''', {'img[alt="本地图"][title="本地文件"]': 1, 'article a': '另一个文件'}),
    '原始文本': ('''<b>不是粗体</b>

<a id="custom" title="额外属性"></a>

&amp; &lt;保留&gt; &#x1F600;
''', {'article b': 0, '#custom': 0, 'p:first-child': '<b>不是粗体</b>',
      'p:last-child': '& <保留> 😀'}),
    '混排与反向箭头': ('''# 采集过程

- [x] 计算 $x+1$

```mermaid
flowchart TB
    DRV <--|"USB<br/>数据"| CAM["摄像头"]
    DRV <-->|"串口"| MCU
```

```python
print(42)
```
''', {'li .katex': 1, 'pre.highlight button': '复制', 'pre.mermaid svg .node': 3,
      'path[id*="CAM_DRV"][marker-end]': 1, 'path[marker-start][marker-end]': 1}),
    '图表错误隔离': ('''```mermaid
flowchart TB
A --> B["未闭合"
```

```mermaid
flowchart LR
    A --> B
```
''', {'pre.mermaid summary': 1, 'details code': 'flowchart TB\nA --> B["未闭合"\n',
      'pre.mermaid svg .node': 2, '.error-icon': 0}),
    '长文档': (''.join(f'## 章节 {i}\n\n' + '中文段落。' * 50 + '\n\n' for i in range(120)),
               {'nav a': 120, 'article p': 120, 'h2:last-of-type': '章节 119'}),
    '宽内容': ('```text\n' + '0123456789' * 80 + '\n```\n\n'
              + '| 字段 | 值 |\n| --- | --- |\n| ID | ' + 'abc' * 120 + ' |\n',
              {'table td': 2, 'pre.highlight code': '0123456789' * 80 + '\n'}),
    '文件编码': ('\ufeff# 中文与 emoji 🌱\r\n\r\n**正文**\r\n',
                 {'h1': '中文与 emoji 🌱', 'article strong': '正文'}),
    '未闭合代码块': ('# 草稿\n\n```text\n## 不是标题\n$x$\n',
                    {'nav a': 1, 'pre code': '## 不是标题\n$x$\n', '.katex': 0}),
    '长链接与路径': ('# 参考文档\n\n<https://example.org/' + 'abc123' * 65 + '>\n\n'
                  + '`/home/user/' + 'deep_folder/' * 30 + '文件.txt`\n\n'
                  + '`' + 'ABC123_' * 60 + '`\n',
                  {'article a': 1, 'p code': 2, 'nav a': 1}),
    '超长标题': ('# ' + 'LongHeading' * 35 + '\n\n###### ' + '深层标题' * 50 + '\n',
               {'h1': 'LongHeading' * 35, 'h6': '深层标题' * 50, 'nav a': 2}),
    '长行内公式': ('# 行内公式\n\n结果：$' + '+'.join(f'a_{{{i}}}' for i in range(50)) + '$。',
                 {'p .katex': 1, '.katex-error': 0}),
    '宽矩阵': ('# 矩阵\n\n$$\n\\begin{bmatrix}' + ' & '.join(['12345'] * 18)
              + '\\end{bmatrix}\n$$\n', {'.katex-display': 1, '.katex-error': 0}),
    '空文档': ('', {'article': '', 'nav a': 0, 'body.sidebar': 0}),
}

for name, diagram in {
    '时序图': 'sequenceDiagram\n    Alice->>Bob: 你好\n    Bob-->>Alice: 收到',
    '类图': 'classDiagram\n    Vehicle <|-- Car',
    '状态图': 'stateDiagram-v2\n    [*] --> Idle\n    Idle --> Ready',
    '实体关系图': 'erDiagram\n    CUSTOMER ||--o{ ORDER : places',
    '饼图': 'pie title 占比\n    "已完成" : 60\n    "待办" : 40',
    '甘特图': 'gantt\n    dateFormat YYYY-MM-DD\n    开发 :a1, 2025-01-01, 3d',
}.items():
    SAMPLES[name] = (f'```mermaid\n{diagram}\n```\n', {'pre.mermaid > svg': 1, 'details': 0})


def generate(directory):
    (directory / '图 标.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24">'
        '<circle cx="12" cy="12" r="10" fill="green"/></svg>', encoding='utf-8')
    for name, (source, _) in SAMPLES.items():
        (directory / f'{name}.md').write_bytes(source.encode('utf-8'))


if __name__ == '__main__':
    folder = Path(mkdtemp(prefix='mdview-samples-'))
    generate(folder)
    print(folder)
