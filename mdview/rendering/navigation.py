"""Resolve explicit anchors and heading links in one document-wide ID space."""

import re
from html import escape

SLUG_RE = re.compile(r'[^\w\- ]')
ANCHOR_RE = re.compile(r'''<a[ \t]+id=(['"])([\w.:-]+)\1[ \t]*>[ \t]*</a>''', re.I)


def _explicit_anchors(tokens):
    ids = set()
    for i, opening in enumerate(tokens):
        if opening.type != 'paragraph_open':
            continue
        # Match the original paragraph, not decoded text or rendered HTML.
        text, closing = tokens[i + 1], tokens[i + 2]
        match = ANCHOR_RE.fullmatch(text.content)
        if not match:
            continue
        key = match[2]
        text.children = []
        if key in ids:
            opening.hidden = closing.hidden = True
            continue
        ids.add(key)
        opening.hidden = closing.hidden = False
        opening.tag = closing.tag = 'div'
        opening.attrSet('id', key)
    return ids


def table_of_contents(tokens):
    """Assign unique heading IDs and build links to those same IDs."""
    links = []
    ids = _explicit_anchors(tokens)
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
