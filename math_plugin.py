"""Markdown-it math plugin for MDView.

Supports Pandoc/GitHub-style ``$...$`` / ``$$...$$`` and LaTeX ``\\(...\\)`` /
``\\[...\\]`` delimiters while preserving raw TeX verbatim before CommonMark
emphasis, strikethrough, and backslash-escape rules run.
"""

from html import escape as _esc

_WS = ' \t\n\r'


def _unescaped(src, idx):
    """Return True iff src[idx] is preceded by an even number of backslashes."""
    n = 0
    while idx > n and src[idx - 1 - n] == '\\':
        n += 1
    return (n & 1) == 0


def _find_unescaped(src, start, end, delim):
    while True:
        idx = src.find(delim, start, end)
        if idx == -1 or _unescaped(src, idx):
            return idx
        start = idx + 1


def _skip_code_span(src, idx, end, unmatched_ticks):
    """If src[idx:] opens a CommonMark code span before end, return index after it."""
    n = 1
    while idx + n < end and src[idx + n] == '`':
        n += 1
    if n in unmatched_ticks:
        return None
    pos = idx + n
    while pos < end:
        pos = src.find('`', pos, end)
        if pos == -1:
            break
        m = 1
        while pos + m < end and src[pos + m] == '`':
            m += 1
        if m == n:
            return pos + m
        pos += m
    unmatched_ticks.add(n)
    return None


def _find_inline_close(src, start, end, delim, unmatched_ticks):
    """Find first unescaped closing delimiter outside CommonMark inline code spans."""
    pos = start
    while pos < end:
        idx = src.find(delim, pos, end)
        if idx == -1:
            return -1
        tick = src.find('`', pos, idx)
        if tick != -1:
            if _unescaped(src, tick):
                after = _skip_code_span(src, tick, end, unmatched_ticks)
                if after is not None:
                    pos = after
                    continue
            pos = tick + 1
            while pos < idx and src[pos] == '`':
                pos += 1
            continue
        if _unescaped(src, idx):
            return idx
        pos = idx + 1
    return -1


def _math_block(state, startLine, endLine, silent):
    if state.is_code_block(startLine):
        return False
    pos = state.bMarks[startLine] + state.tShift[startLine]
    maximum = state.eMarks[startLine]
    if pos + 2 > maximum:
        return False
    opener = state.src[pos:pos + 2]
    if opener == '$$':
        closer = '$$'
    elif opener == r'\[':
        closer = r'\]'
    else:
        return False

    close_idx = _find_unescaped(state.src, pos + 2, maximum, closer)
    if close_idx != -1:
        if state.src[close_idx + 2:maximum].strip():
            return False
        content = state.src[pos + 2:close_idx].strip()
        if not content:
            return False
        if silent:
            return True
        state.line = startLine + 1
    else:
        no_close = getattr(state, '_math_no_close', None)
        cache_key = (closer, state.blkIndent, endLine)
        if no_close is not None and startLine < no_close.get(cache_key, -1):
            return False

        nextLine = startLine + 1
        end_pos = -1
        while nextLine < endLine:
            lpos = state.bMarks[nextLine] + state.tShift[nextLine]
            lmax = state.eMarks[nextLine]
            if lpos < lmax and state.sCount[nextLine] < state.blkIndent:
                break
            trimmed_len = len(state.src[lpos:lmax].rstrip(' \t'))
            if trimmed_len >= 2:
                cand = lpos + trimmed_len - 2
                if state.src[cand:cand + 2] == closer and _unescaped(state.src, cand):
                    end_pos = cand
                    break
            nextLine += 1

        if end_pos == -1:
            if no_close is None:
                no_close = state._math_no_close = {}
            if nextLine > no_close.get(cache_key, -1):
                no_close[cache_key] = nextLine
            return False

        parts = []
        first = state.src[pos + 2:maximum].strip()
        if first:
            parts.append(first)
        if nextLine > startLine + 1:
            mid = state.getLines(startLine + 1, nextLine, state.sCount[startLine], False)
            if mid:
                parts.append(mid)
        last = state.src[lpos:end_pos].strip()
        if last:
            parts.append(last)
        content = '\n'.join(parts).strip()
        if not content:
            return False
        if silent:
            return True
        state.line = nextLine + 1

    token = state.push('math_block', 'div', 0)
    token.block = True
    token.markup = opener
    token.content = content
    token.map = [startLine, state.line]
    return True


def _inline_find(state, start, closer):
    no_close = getattr(state, '_math_no_close', None)
    if no_close is not None and start >= no_close.get(closer, state.posMax + 1):
        return -1
    ticks = getattr(state, '_math_unmatched_ticks', None)
    if ticks is None:
        ticks = state._math_unmatched_ticks = set()
    idx = _find_inline_close(state.src, start, state.posMax, closer, ticks)
    if idx == -1:
        if no_close is None:
            no_close = state._math_no_close = {}
        if start < no_close.get(closer, state.posMax + 1):
            no_close[closer] = start
    return idx


def _math_inline(state, silent):
    src = state.src
    pos = state.pos
    posMax = state.posMax
    ch = src[pos]

    if ch == '$':
        if pos + 1 < posMax and src[pos + 1] == '$':
            close_idx = _inline_find(state, pos + 2, '$$')
            if close_idx == -1:
                if not silent:
                    state.pending += '$$'
                state.pos += 2
                return True
            content = src[pos + 2:close_idx].strip()
            if not content:
                if not silent:
                    state.pending += '$$'
                state.pos += 2
                return True
            if not silent:
                token = state.push('math_inline_display', 'span', 0)
                token.markup = '$$'
                token.content = content
            state.pos = close_idx + 2
            return True

        # Pandoc / GitHub flanking rules for single-$ inline math
        if pos > 0 and src[pos - 1].isdigit():
            return False
        if pos + 1 >= posMax or src[pos + 1] in _WS:
            return False
        close_idx = _inline_find(state, pos + 1, '$')
        if close_idx == -1 or close_idx == pos + 1:
            return False
        if src[close_idx - 1] in _WS:
            return False
        if close_idx + 1 < posMax and src[close_idx + 1].isdigit():
            return False
        if not silent:
            token = state.push('math_inline', 'span', 0)
            token.markup = '$'
            token.content = src[pos + 1:close_idx]
        state.pos = close_idx + 1
        return True

    if ch == '\\' and pos + 1 < posMax and src[pos + 1] in ('(', '['):
        is_display = src[pos + 1] == '['
        closer = r'\]' if is_display else r'\)'
        close_idx = _inline_find(state, pos + 2, closer)
        if close_idx == -1:
            return False
        content = src[pos + 2:close_idx].strip()
        if not content:
            return False
        if not silent:
            token = state.push('math_inline_display' if is_display else 'math_inline', 'span', 0)
            token.markup = src[pos:pos + 2]
            token.content = content
        state.pos = close_idx + 2
        return True

    return False


def math_plugin(md):
    """Register block, inline, and fenced TeX math rules on a MarkdownIt instance."""
    md.block.ruler.before(
        'fence',
        'math_block',
        _math_block,
        {'alt': ['paragraph', 'reference', 'blockquote', 'list']},
    )
    md.inline.ruler.before('escape', 'math_inline', _math_inline)
    md.add_render_rule(
        'math_block',
        lambda self, tokens, idx, options, env: f'<div class="math-display">{_esc(tokens[idx].content)}</div>\n',
    )
    md.add_render_rule(
        'math_inline_display',
        lambda self, tokens, idx, options, env: f'<span class="math-display">{_esc(tokens[idx].content)}</span>',
    )
    md.add_render_rule(
        'math_inline',
        lambda self, tokens, idx, options, env: f'<span class="math-inline">{_esc(tokens[idx].content)}</span>',
    )

    # Support GitHub-flavored ```math fenced blocks without a <pre> wrapper.
    default_fence = md.renderer.rules.get('fence') or md.renderer.fence

    def render_fence(self, tokens, idx, options, env):
        token = tokens[idx]
        info = token.info.strip().split(maxsplit=1)
        if info and info[0] == 'math' and token.content.strip():
            return f'<div class="math-display">{_esc(token.content.strip())}</div>\n'
        return default_fence(tokens, idx, options, env)

    md.add_render_rule('fence', render_fence)
