"""Exercise the bundled Mermaid in WebKit, including deferred script loading."""

import json
import unittest

from mdview.desktop import GLib, Gtk, W
from mdview.rendering.renderer import render


def inspect_diagrams(markdown):
    window = Gtk.OffscreenWindow()
    view = W.WebView()
    view.get_settings().set_allow_file_access_from_file_urls(True)
    window.add(view)
    window.show_all()
    loop = GLib.MainLoop()
    result = []

    def inspect():
        view.evaluate_javascript('''JSON.stringify([...document.querySelectorAll('article pre.mermaid')].map(el => ({
            nodes: el.querySelectorAll('svg .node').length,
            edges: [...el.querySelectorAll('svg path[id]')].map(e => [e.id, e.hasAttribute('marker-start'), e.hasAttribute('marker-end')]),
            error: el.querySelector('.error-text')?.textContent || el.querySelector('summary')?.textContent,
            source: el.querySelector('code')?.textContent,
        })))''', -1, None, None, None, on_result)

    def on_result(v, task):
        data = json.loads(v.evaluate_javascript_finish(task).to_string())
        if data and all(d['nodes'] or d.get('error') for d in data):
            result.extend(data)
            loop.quit()
        else:
            GLib.timeout_add(50, inspect)

    view.connect('load-changed', lambda v, event: inspect() if event == W.LoadEvent.FINISHED else None)
    view.load_html(render(markdown, 'dark', False), 'file:///tmp/')
    timeout = GLib.timeout_add_seconds(10, loop.quit)
    loop.run()
    window.destroy()
    if not result:
        raise AssertionError('Timed out waiting for Mermaid')
    GLib.source_remove(timeout)
    return result


class MermaidTests(unittest.TestCase):
    def test_reverse_link_with_quoted_label(self):
        diagram, = inspect_diagrams('''```mermaid
flowchart TB
    DRV <--|"USB 3.0 UVC<br/>1080p"| CAM["摄像头"]
```''')
        self.assertEqual(diagram['nodes'], 2, diagram)
        edge, = diagram['edges']
        self.assertIn('CAM_DRV', edge[0])
        self.assertEqual(edge[1:], [False, True])

    def test_error_keeps_source_and_does_not_break_next_diagram(self):
        source = 'flowchart TB\nA --> B["unfinished"\n'
        failed, valid = inspect_diagrams(
            f'```mermaid\n{source}```\n\n```mermaid\ngraph LR\nA <-->|"双向"| B\n```'
        )
        self.assertIn('第 2 行', failed['error'])
        self.assertEqual(failed['source'], source)
        self.assertEqual(valid['nodes'], 2)
        self.assertEqual(valid['edges'][0][1:], [True, True])
