"""Check first display and theme changes in the actual WebKit view."""

import json
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

from mdview.desktop import GLib, Gtk, Viewer, W

v = Viewer()
initially_visible = v.view.get_visible()
samples = []


def check(view, result):
    styles = json.loads(view.evaluate_javascript_finish(result).to_string())
    styles['backing'] = view.get_background_color().to_string()
    samples.append(styles)
    if len(samples) == 5:
        Gtk.main_quit()
        return
    v.cycle()
    measure()


def measure():
    v.view.evaluate_javascript(
        """JSON.stringify({
        paper: getComputedStyle(document.body).backgroundColor,
        diagram: getComputedStyle(document.querySelector('.mermaid')).backgroundColor,
        keyword: getComputedStyle(document.querySelector('.highlight .k')).color,
        filter: getComputedStyle(document.querySelector('.highlight .k')).filter
    })""",
        -1,
        None,
        None,
        None,
        check,
    )


v.view.connect(
    'load-changed', lambda _, event: measure() if event == W.LoadEvent.FINISHED else None
)
with TemporaryDirectory() as tmp:
    path = Path(tmp) / 'theme.md'
    path.write_text('```python\nreturn 1\n```\n\n```mermaid\ngraph LR\nA-->B\n```\n')
    v.open(path)
    timeout = GLib.timeout_add_seconds(5, Gtk.main_quit)
    Gtk.main()
    if GLib.MainContext.default().find_source_by_id(timeout):
        GLib.source_remove(timeout)

assert len(samples) == 5, samples
for sample in samples:
    assert sample['backing'] == sample['paper'].replace(' ', ''), sample
    assert sample['filter'] == 'none', sample
for a, b in pairwise(samples):
    assert all(a[k] != b[k] for k in ('paper', 'diagram', 'keyword')), (a, b)
assert samples[0] == samples[2] == samples[4]
assert any(s['paper'] == 'rgb(15, 15, 15)' and s['diagram'] == 'rgb(26, 26, 26)' for s in samples)
assert not initially_visible and v.view.get_mapped()
print('PASS: first display, WebView background and filter-free syntax themes')
