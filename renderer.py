"""Convert Markdown to a standalone reading page, without importing GTK."""

import re
from functools import cache
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt

from math_plugin import math_plugin

ROOT = Path(__file__).resolve().parent
ASSETS = (ROOT / 'assets').as_uri()
STYLE_CSS = (ROOT / 'style.css').read_text(encoding='utf-8')
PAGE_JS = (ROOT / 'page.js').read_text(encoding='utf-8')
SLUG_RE = re.compile(r'[^\w\- ]')
TASK_RE = re.compile(r'(<li>(?:<p>)?)\[([ xX])\] ')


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


md = (
    MarkdownIt('commonmark', {'html': False, 'highlight': _code})
    .enable(['table', 'strikethrough'])
    .use(math_plugin)
)


def _table_of_contents(tokens):
    """Assign unique heading IDs and build links to those same IDs."""
    links = []
    ids = set()
    next_suffix = {}
    for i, token in enumerate(tokens):
        if token.type != 'heading_open':
            continue
        label = tokens[i + 1].content
        slug = SLUG_RE.sub('', label.lower()).replace(' ', '-') or 'section'
        key = slug
        n = next_suffix.get(slug, 1)
        while key in ids:
            key = f'{slug}-{n}'
            n += 1
        next_suffix[slug] = n
        ids.add(key)
        token.attrSet('id', key)
        indent = 12 * int(token.tag[1])
        links.append(f'<a style="padding-left:{indent}px" href="#{key}">{escape(label)}</a>')
    return ''.join(links)


def _extras(body):
    tags = []
    if 'class="math-' in body:
        tags.append(f'<link rel="stylesheet" href="{ASSETS}/katex.min.css">')
        tags.append(f'<script src="{ASSETS}/katex.min.js"></script>')
    diagram = f' data-mermaid-src="{ASSETS}/mermaid.min.js"' if 'class="mermaid"' in body else ''
    tags.append(f'<script{diagram}>{PAGE_JS}</script>')
    return ''.join(tags)


def render(text, theme, sidebar):
    tokens = md.parse(text)
    toc = _table_of_contents(tokens)
    body = md.renderer.render(tokens, md.options, {})
    body = TASK_RE.sub(lambda m: m[1] + ('☐ ' if m[2] == ' ' else '☑ '), body)
    colors = _highlight_css() if 'class="highlight"' in body and '<span class="' in body else ''
    return f'''<!doctype html><html class="{theme}"><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src file: 'unsafe-inline'; style-src file: 'unsafe-inline'; img-src file: data:; font-src file: data:">
    <style>{colors}
    {STYLE_CSS}</style>
    <body class="{'sidebar' if sidebar and toc else ''}"><nav><strong>目录</strong>{toc}</nav>
    <main><article>{body}</article></main>{_extras(body)}</body></html>'''
