"""Open generated local files in MDView and inspect the resulting WebKit DOM."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mdview.desktop import GLib, Viewer, W
from tests.corpus import SAMPLES, generate


PROBE = '''
const all = selector => [...document.querySelectorAll(selector)];
for (const diagram of all('article pre.mermaid')) {
    diagram.scrollIntoView({block: 'nearest'});
    while (!diagram.querySelector('svg, details')) await new Promise(requestAnimationFrame);
}
await document.fonts.ready;
// GTK can deliver a requested resize after WebKit's load-finished signal.
for (let i = 0; i < 30 && innerWidth > maxWidth; i++) {
    await new Promise(requestAnimationFrame);
}
const failures = [];
for (const [selector, expected] of Object.entries(checks)) {
    const matches = all(selector);
    const actual = typeof expected === 'number' ? matches.length :
        matches.length === 1 ? matches[0].textContent : matches.length + ' matches';
    if (actual !== expected) failures.push({selector, expected, actual});
}
for (const link of all('nav a')) {
    if (!document.getElementById(decodeURIComponent(link.hash.slice(1)))) failures.push(link.hash);
}
const links = all('nav a');
if (links.length > 1 && document.documentElement.scrollHeight > innerHeight * 2) {
    for (const link of [links.at(-1), links[0]]) {
        const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
        if (!target) continue;
        link.click();
        const visible = () => target.getBoundingClientRect().bottom > 0 &&
            target.getBoundingClientRect().top < innerHeight;
        for (let i = 0; i < 30 && !visible(); i++) await new Promise(requestAnimationFrame);
        if (!visible()) failures.push(`navigation failed: ${link.hash}`);
    }
}
for (const image of document.images) {
    if (!image.complete || !image.naturalWidth) failures.push(image.src);
}
for (const svg of all('pre.mermaid > svg')) {
    if (!svg.getBoundingClientRect().height || !svg.querySelector('path,rect,circle')) {
        failures.push('empty SVG');
    }
}
if (window.innerWidth > maxWidth) failures.push(`expected viewport <= ${maxWidth}, got ${innerWidth}`);
for (const el of [document.body, document.querySelector('nav')]) {
    if (el.scrollWidth > el.clientWidth + 1) {
        failures.push(`${el.tagName} overflow: ${el.scrollWidth} > ${el.clientWidth}`);
    }
}
return JSON.stringify(failures);
'''


def inspect(viewer, path, checks, max_width):
    loop = GLib.MainLoop()
    results = []

    def done(view, task):
        results.append(task)
        loop.quit()

    def loaded(view, event):
        if event == W.LoadEvent.FINISHED:
            script = f'const checks = {json.dumps(checks)}, maxWidth = {max_width};\n' + PROBE
            view.call_async_javascript_function(script, -1, None, None, None, None, done)

    connection = viewer.view.connect('load-changed', loaded)
    timeout = GLib.timeout_source_new_seconds(10)
    timeout.set_callback(lambda *_: loop.quit())
    timeout.attach(None)
    try:
        viewer.open(path)
        loop.run()
        if not results:
            raise AssertionError(f'Timed out: {path.name}')
        return json.loads(viewer.view.call_async_javascript_function_finish(results[0]).to_string())
    finally:
        timeout.destroy()
        viewer.view.disconnect(connection)


class CorpusTests(unittest.TestCase):
    def test_generated_documents(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            generate(folder)
            viewer = Viewer()
            self.addCleanup(viewer.win.destroy)
            for theme, width in [('auto', 1080), ('light', 1080), ('dark', 1080), ('auto', 560)]:
                viewer.theme = theme
                viewer.win.resize(width, 720)
                for name, (source, checks) in SAMPLES.items():
                    path = folder / f'{name}.md'
                    with self.subTest(document=path.name, theme=theme, width=width):
                        expected = {**checks, f'html.{theme}': 1}
                        self.assertEqual(inspect(viewer, path, expected, width), [])
                        self.assertEqual(path.read_bytes(), source.encode('utf-8'))
