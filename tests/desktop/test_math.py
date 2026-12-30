import json
import time
from pathlib import Path

from mdview.desktop import GLib, Gtk, W, WELCOME
from mdview.rendering.renderer import render

win = Gtk.OffscreenWindow()
win.set_default_size(1080, 800)
view = W.WebView()
view.set_size_request(1080, 800)
view.get_settings().set_allow_file_access_from_file_urls(True)
win.add(view)
win.show_all()


def eval_cases(cases):
    results = {}
    idx = 0

    def load_next():
        if idx >= len(cases):
            Gtk.main_quit()
            return
        _, src = cases[idx]
        html = render(src, 'dark', False)
        view.load_html(html, Path('/tmp').as_uri() + '/')

    def on_js(v, res):
        nonlocal idx
        name, src = cases[idx]
        data = json.loads(v.evaluate_javascript_finish(res).to_string())
        data['has_katex_script'] = 'katex.min.js' in render(src, 'dark', False)
        results[name] = data
        idx += 1
        load_next()

    def on_load(v, ev):
        if ev == W.LoadEvent.FINISHED:
            v.evaluate_javascript(r'''JSON.stringify({
                katex: document.querySelectorAll('article .katex').length,
                disp: document.querySelectorAll('article .katex-display').length,
                errors: [...document.querySelectorAll('article .katex-error')].map(e => e.textContent),
                annotations: [...document.querySelectorAll('article annotation[encoding="application/x-tex"]')].map(e => e.textContent),
                em: document.querySelectorAll('article em').length,
                strong: document.querySelectorAll('article strong').length,
                del: document.querySelectorAll('article s').length,
                blockquoteKatex: document.querySelectorAll('article blockquote .katex').length,
                listKatex: document.querySelectorAll('article li .katex').length,
                tableKatex: document.querySelectorAll('article td .katex').length,
                headingKatex: document.querySelectorAll('article h2 .katex').length,
                codeCount: document.querySelectorAll('article code').length,
                preCount: document.querySelectorAll('article pre').length,
                tocLinks: document.querySelectorAll('nav a').length,
                imgCount: document.querySelectorAll('article img').length,
                xss: !!window.__xss,
                text: document.querySelector('article').textContent,
                html: document.querySelector('article').innerHTML,
                bodyClientW: document.body.clientWidth,
                bodyScrollW: document.body.scrollWidth,
            })''', -1, None, None, None, on_js)

    handler = view.connect('load-changed', on_load)
    load_next()
    timeout = GLib.timeout_add_seconds(15, Gtk.main_quit)
    Gtk.main()
    if GLib.MainContext.default().find_source_by_id(timeout):
        GLib.source_remove(timeout)
    view.disconnect(handler)
    return results


USER_FORMULA = (
    r'$$\text{高危事故公式} = \underbrace{\text{48小时缺觉与长途疲劳}}_{\text{反应迟钝}} + '
    r'\underbrace{\text{陌生特斯拉 + 胎压监测故障灯}}_{\text{车况与操作生疏}} + '
    r'\underbrace{\text{急着还车省 81 元延长费}}_{\text{时间催促}} + '
    r'\underbrace{\text{周五刚转出 1 万现金见底}}_{\text{心理容错率为零}}$$'
)

CASES = [
    ('user_formula', USER_FORMULA),
    ('min_underscore', r'$$a{x}_{b} + c{y}_{d}$$'),
    ('inline_underscore', r'$a{x}_{b} + c{y}_{d}$'),
    ('inline_stars', r'$a*b*c$ and $a**b**c$'),
    ('inline_tilde', r'$a ~~b~~ c$'),
    ('inline_escapes', r'$\{a, b\} + a\_b + 100\% \& 50\%$'),
    ('inline_lt_gt', r'$a < b > c$'),
    ('inline_cjk_adjacent', r'当$x=1$时，$y=2$'),
    ('inline_adjacent_pair', r'$a$$b$'),
    ('inline_escaped_dollar_inside', r'$\text{price } \$5$'),
    ('block_matrix', '$$\n\\begin{pmatrix} a & b \\\\\nc & d \\end{pmatrix}\n$$'),
    ('block_after_para_no_blank', '公式如下：\n$$\na + b\n$$'),
    ('block_same_line_delim', '$$\\begin{aligned}\na &= 1 \\\\\nb &= 2\n\\end{aligned}$$'),
    ('block_crlf', '$$\r\na = 1 \\\\\r\nb = 2\r\n$$'),
    ('block_escaped_dollar_before_close', r'$$\text{cost } \$$$'),
    ('inline_two_display', r'$$a_1$$ 和 $$b_2$$'),
    ('unclosed_double_dollar', r'Use $$ for math, and $x$ inline'),
    ('latex_paren', r'\(a{x}_{b} + c{y}_{d}\)'),
    ('latex_bracket_single', r'\[a{x}_{b} + c{y}_{d}\]'),
    ('latex_bracket_multi', '\\[\n\\begin{cases} 1 & x > 0 \\\\\n0 & x \\le 0 \\end{cases}\n\\]'),
    ('escaped_latex_paren', r'\\(not math\)'),
    ('unclosed_latex_paren', r'\(not math)'),
    ('blockquote_single', r'> $$a{x}_{b} + c{y}_{d}$$'),
    ('blockquote_multi', '> $$\n> a = 1 \\\\\n> b = 2\n> $$'),
    ('list_item', r'- $$a{x}_{b} + c{y}_{d}$$'),
    ('table_cell', '| col |\n| --- |\n| $a{x}_{b} + c{y}_{d}$ |'),
    ('heading_math', '## 公式 $a_1 + a_2$'),
    ('escaped_currency', r'Price is \$5 and \$10'),
    ('plain_currency_and_math', r'It costs $5 and $10, where $x = 1$.'),
    ('tight_currency', r'($5/$10) and $50+$60=$110'),
    ('spaced_currency', r'Spend $ 100 or $ 200'),
    ('shell_vars', r'echo $HOME and $PATH'),
    ('inline_code', r'`$a + b$`'),
    ('fenced_code', '```\n$$a + b$$\n```'),
    ('code_span_collision', r'The variable $foo is in `bar$`'),
    ('code_span_then_math', r'The variable $foo is in `bar$` and $x = 1$'),
    ('latex_quotes_in_math', r"$\text{``hello''}$"),
    ('latex_graves_in_math', r'$\`a + \`b$'),
    ('leading_digit_no_space', r'100$x$ and 50$ + 60$'),
    ('start_of_para_math_ending_digit', r'$x$ = 5'),
    ('fenced_math', '```math\na_{1} + b_{2}\n```'),
    ('list_multiline_math', '- $$\n  a = 1 \\\\\n  b = 2\n  $$'),
    ('xss_in_math', r'$<img src=x onerror="window.__xss=1">$'),
    ('welcome_doc', WELCOME.read_text(encoding='utf-8')),
]

R = eval_cases(CASES)

failures = []
def check(cond, msg):
    if not cond:
        failures.append(msg)

# 1. Exact user formula + no page overflow
r = R['user_formula']
check(r['katex'] == 1 and r['disp'] == 1, f"user_formula katex={r['katex']} disp={r['disp']}")
check(r['em'] == 0 and r['errors'] == [], f"user_formula em={r['em']} errors={r['errors']}")
check('$$' not in r['text'], f"user_formula leaked $$: {r['text'][:80]}")
check(r['bodyScrollW'] <= r['bodyClientW'], f"user_formula page overflow: {r['bodyScrollW']} > {r['bodyClientW']}")

# 2. Minimized & inline markdown collisions
for name in ('min_underscore', 'inline_underscore', 'inline_tilde', 'inline_lt_gt'):
    r = R[name]
    check(r['katex'] == 1 and r['em'] == 0 and r['del'] == 0 and not r['errors'], f"{name}: {r}")

r = R['inline_stars']
check(r['katex'] == 2 and r['em'] == 0 and r['strong'] == 0 and not r['errors'], f"inline_stars: {r}")

r = R['inline_escapes']
check(r['katex'] == 1 and not r['errors'], f"inline_escapes katex/err: {r}")
check(r['annotations'] == [r'\{a, b\} + a\_b + 100\% \& 50\%'], f"inline_escapes annotation={r['annotations']}")

r = R['inline_lt_gt']
check(r['annotations'] == ['a < b > c'], f"inline_lt_gt annotation={r['annotations']}")

r = R['inline_cjk_adjacent']
check(r['katex'] == 2 and r['disp'] == 0 and not r['errors'], f"inline_cjk_adjacent: {r}")

r = R['inline_adjacent_pair']
check(r['katex'] == 2 and r['disp'] == 0 and not r['errors'], f"inline_adjacent_pair: {r}")

r = R['inline_escaped_dollar_inside']
check(r['katex'] == 1 and not r['errors'] and r['annotations'] == [r'\text{price } \$5'], f"inline_escaped_dollar_inside: {r}")

# 3. Display blocks & line breaks
for name in ('block_matrix', 'block_same_line_delim', 'block_crlf', 'latex_bracket_multi'):
    r = R[name]
    check(r['katex'] == 1 and r['disp'] == 1 and not r['errors'], f"{name} katex/disp/err: {r}")
    check(r['annotations'] and r'\\' in r['annotations'][0], f"{name} lost \\\\: {r['annotations']}")

r = R['block_after_para_no_blank']
check(r['katex'] == 1 and r['disp'] == 1 and '公式如下：' in r['text'], f"block_after_para_no_blank: {r}")

r = R['block_escaped_dollar_before_close']
check(r['katex'] == 1 and r['disp'] == 1 and r['annotations'] == [r'\text{cost } \$'], f"block_escaped_dollar_before_close: {r}")

r = R['inline_two_display']
check(r['katex'] == 2 and r['disp'] == 2 and not r['errors'], f"inline_two_display: {r}")

r = R['unclosed_double_dollar']
check(r['katex'] == 1 and r['disp'] == 0 and '$$' in r['text'], f"unclosed_double_dollar: {r}")

# 4. LaTeX \(...\) and \[...\]
r = R['latex_paren']
check(r['katex'] == 1 and r['disp'] == 0 and r['em'] == 0 and not r['errors'], f"latex_paren: {r}")

r = R['latex_bracket_single']
check(r['katex'] == 1 and r['disp'] == 1 and r['em'] == 0 and not r['errors'], f"latex_bracket_single: {r}")

for name in ('escaped_latex_paren', 'unclosed_latex_paren'):
    r = R[name]
    check(r['katex'] == 0, f"{name} unexpectedly rendered math: {r}")

# 5. Containers
r = R['blockquote_single']
check(r['blockquoteKatex'] == 1 and r['disp'] == 1 and r['em'] == 0, f"blockquote_single: {r}")

r = R['blockquote_multi']
check(r['blockquoteKatex'] == 1 and r['disp'] == 1 and r['annotations'] and r'\\' in r['annotations'][0], f"blockquote_multi: {r}")

r = R['list_item']
check(r['listKatex'] == 1 and r['disp'] == 1 and r['em'] == 0, f"list_item: {r}")

r = R['table_cell']
check(r['tableKatex'] == 1 and r['disp'] == 0 and r['em'] == 0, f"table_cell: {r}")

r = R['heading_math']
check(r['headingKatex'] == 1 and r['tocLinks'] == 1, f"heading_math: {r}")

# 6. Non-math preservation & no unnecessary KaTeX load
for name in ('escaped_currency', 'tight_currency', 'spaced_currency', 'shell_vars', 'inline_code', 'fenced_code', 'code_span_collision', 'leading_digit_no_space'):
    r = R[name]
    check(r['katex'] == 0, f"{name} false positive math: {r}")
    check(not r['has_katex_script'], f"{name} unnecessarily loaded katex.min.js")

r = R['code_span_collision']
check(r['codeCount'] == 1, f"code_span_collision broke inline code: {r}")

r = R['code_span_then_math']
check(r['katex'] == 1 and r['codeCount'] == 1 and r['annotations'] == ['x = 1'], f"code_span_then_math: {r}")

r = R['latex_quotes_in_math']
check(r['katex'] == 1 and not r['errors'], f"latex_quotes_in_math: {r}")

r = R['latex_graves_in_math']
check(r['katex'] == 1 and not r['errors'], f"latex_graves_in_math: {r}")

r = R['start_of_para_math_ending_digit']
check(r['katex'] == 1 and r['annotations'] == ['x'], f"start_of_para_math_ending_digit: {r}")

r = R['fenced_math']
check(r['katex'] == 1 and r['disp'] == 1 and r['preCount'] == 0 and not r['errors'], f"fenced_math: {r}")

r = R['list_multiline_math']
check(r['listKatex'] == 1 and r['disp'] == 1 and r['annotations'] and r'\\' in r['annotations'][0], f"list_multiline_math: {r}")

r = R['escaped_currency']
check('Price is $5 and $10' in r['text'], f"escaped_currency text={r['text']}")

r = R['plain_currency_and_math']
check(r['katex'] == 1 and '$5 and $10' in r['text'] and r['annotations'] == ['x = 1'], f"plain_currency_and_math: {r}")

# 7. Security, welcome doc & O(N) pathological performance
r = R['xss_in_math']
check(not r['xss'] and r['imgCount'] == 0, f"xss_in_math: {r}")

r = R['welcome_doc']
check(r['katex'] == 1 and not r['errors'], f"welcome_doc: {r}")

t0 = time.perf_counter()
render('$$ unclosed\n' * 1000, 'dark', False)
t1 = time.perf_counter()
render('\\( unclosed ' * 1000, 'dark', False)
t2 = time.perf_counter()
check((t1 - t0) < 0.05, f"unclosed $$ block too slow (possible O(N^2)): {(t1 - t0)*1000:.1f}ms")
check((t2 - t1) < 0.05, f"unclosed \\( inline too slow (possible O(N^2)): {(t2 - t1)*1000:.1f}ms")

if failures:
    print(f'FAIL ({len(failures)} failures):')
    for f in failures:
        print(' -', f)
    raise SystemExit(1)

print(f'PASS: all {len(CASES)} math rendering cases')
