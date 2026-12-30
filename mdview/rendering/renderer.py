"""Convert Markdown to a standalone reading page, without importing GTK."""

import re
from functools import cache
from html import escape

from markdown_it import MarkdownIt

from .. import ASSETS, PAGE
from .math_plugin import math_plugin
from .navigation import table_of_contents

ASSET_URI = ASSETS.as_uri()
STYLE_CSS = (PAGE / 'style.css').read_text(encoding='utf-8')
PAGE_JS = (PAGE / 'page.js').read_text(encoding='utf-8')
MERMAID_JS = (PAGE / 'mermaid.js').read_text(encoding='utf-8')
TASK_RE = re.compile(r'^\[([ xX])\][ \t]+')


@cache
def _formatter(style='default'):
    from pygments.formatters import HtmlFormatter

    return HtmlFormatter(style=style, nowrap=True)


def _palette(theme, style):
    # Direct token colors avoid a separate CSS filter on every highlighted span.
    formatter = _formatter(style)
    explicit = formatter.get_token_style_defs(f'.{theme} .highlight')
    automatic = formatter.get_token_style_defs('.auto .highlight')
    return '\n'.join(
        [
            *explicit,
            f'@media (prefers-color-scheme: {theme}) {{',
            *automatic,
            '}',
        ]
    )


@cache
def _highlight_css():
    return _palette('light', 'friendly') + '\n' + _palette('dark', 'github-dark')


def _highlight(src, lang):
    from pygments import highlight
    from pygments.lexers import get_lexer_by_name
    from pygments.util import ClassNotFound

    try:
        return highlight(src, get_lexer_by_name(lang), _formatter())
    except ClassNotFound:
        return escape(src)


def _code(src, lang, attrs):
    if lang == 'mermaid':
        return f'<pre class="mermaid">{escape(src)}</pre>'
    body = _highlight(src, lang) if lang else escape(src)
    return f'<pre class="highlight"><button>复制</button><code>{body}</code></pre>'


def _task_markers(state):
    # Only the first paragraph can start a task. Before inline parsing we can
    # still distinguish a literal marker from an escaped one in the source.
    tokens = state.tokens
    for i, token in enumerate(tokens):
        if (token.type == 'inline' and i >= 2 and tokens[i - 1].type == 'paragraph_open'
                and tokens[i - 2].type == 'list_item_open'):
            token.content = TASK_RE.sub(lambda m: '☐ ' if m[1] == ' ' else '☑ ', token.content)


md = (
    MarkdownIt('commonmark', {'html': False, 'highlight': _code})
    .enable(['table', 'strikethrough'])
    .use(math_plugin)
)
md.core.ruler.before('inline', 'task_markers', _task_markers)


def _extras(body):
    tags = []
    if 'class="math-' in body:
        tags.append(f'<link rel="stylesheet" href="{ASSET_URI}/katex.min.css">')
        tags.append(f'<script src="{ASSET_URI}/katex.min.js"></script>')
    tags.append(f'<script>{PAGE_JS}</script>')
    if 'class="mermaid"' in body:
        tags.append(f'<script data-mermaid-src="{ASSET_URI}/mermaid.min.js">{MERMAID_JS}</script>')
    return ''.join(tags)


def render(text, theme, sidebar):
    tokens = md.parse(text)
    toc = table_of_contents(tokens)
    body = md.renderer.render(tokens, md.options, {})
    colors = _highlight_css() if 'class="highlight"' in body and '<span class="' in body else ''
    return f'''<!doctype html><html class="{theme}"><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src file: 'unsafe-inline'; style-src file: 'unsafe-inline'; img-src file: data:; font-src file: data:">
    <style>{colors}
    {STYLE_CSS}</style>
    <body class="{'sidebar' if sidebar and toc else ''}"><nav><strong>目录</strong>{toc}</nav>
    <main><article>{body}</article></main>{_extras(body)}</body></html>'''
