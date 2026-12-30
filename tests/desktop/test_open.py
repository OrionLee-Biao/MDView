"""Exercise small-document opens in a private application, not the desktop instance."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mdview.desktop import Gdk, Gio, GLib, Reader, W


class OpenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Gio.Application(flags=Gio.ApplicationFlags.HANDLES_OPEN)
        cls.reader = Reader(cls.app)
        cls.app.register(None)

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / '一 份.md'
        self.path.write_text('# First\n\nhello')
        self.app.set_inactivity_timeout(1000)
        self.addCleanup(self.close_all)

    def close_all(self):
        self.app.set_inactivity_timeout(0)
        for viewer in list(self.reader.viewers):
            viewer.win.destroy()

    def open(self, path, *, wait_for_diagram=False, viewer=None, y=0):
        if viewer is None:
            self.app.open([Gio.File.new_for_path(str(path))], '')
            viewer = self.reader.viewers[-1]
        else:
            viewer.open(path, y)
        loop = GLib.MainLoop()
        results = []

        def done(view, result):
            results.append(view.call_async_javascript_function_finish(result).to_string())
            loop.quit()

        def loaded(view, event):
            if event != W.LoadEvent.FINISHED:
                return
            script = 'return document.querySelector("article h1").innerText;'
            if wait_for_diagram:
                script = '''
                    while (!document.querySelector('pre.mermaid svg')) {
                        await new Promise(requestAnimationFrame);
                    }
                ''' + script
            view.call_async_javascript_function(script, -1, None, None, None, None, done)

        connection = viewer.view.connect('load-changed', loaded)
        timeout = GLib.timeout_add_seconds(5, loop.quit)
        loop.run()
        viewer.view.disconnect(connection)
        self.assertTrue(results, 'document did not load')
        GLib.source_remove(timeout)
        return viewer, results[0]

    def test_separate_windows_and_reopen(self):
        first, title = self.open(self.path)
        self.assertEqual(title, 'First')
        first.search()
        first.zoom(0.3)
        second, title = self.open(Path(__file__).resolve().parents[2] / 'README.md')
        self.assertEqual(title, 'MDView')
        self.assertEqual(first.path, self.path)
        self.assertNotEqual(
            first.view.get_user_content_manager(), second.view.get_user_content_manager()
        )
        self.assertNotEqual(first.view.get_settings(), second.view.get_settings())
        self.assertFalse(second.entry.get_visible())
        self.assertEqual(second.view.get_zoom_level(), 1)
        first.win.destroy()
        self.assertEqual(self.reader.viewers, [second])
        second.win.destroy()
        self.assertFalse(self.reader.viewers)
        spare = self.reader.spare
        self.assertIsNone(spare.get_uri())
        self.path.write_text('# Changed')
        reopened, title = self.open(self.path)
        self.assertEqual(reopened.view, spare)
        self.assertIsNone(self.reader.spare)
        self.assertEqual(title, 'Changed')
        self.assertEqual(reopened.path, self.path)

    def test_deferred_mermaid_produces_svg(self):
        self.path.write_text('# Diagram\n\n```mermaid\ngraph LR\nA-->B\n```')
        _, title = self.open(self.path, wait_for_diagram=True)
        self.assertEqual(title, 'Diagram')

    def test_mermaid_loads_only_near_each_diagram(self):
        gap = '正文\n\n' * 60
        block = '```mermaid\ngraph LR\nA --> B\n```\n\n'
        self.path.write_text('# Top\n\n' + gap + '## First\n\n' + block + gap + '## Last\n\n' + block)
        viewer, _ = self.open(self.path)
        loop = GLib.MainLoop()
        results = []

        def done(view, result):
            results.append(result)
            loop.quit()

        script = '''
            const delay = () => new Promise(requestAnimationFrame);
            for (let i = 0; i < 8; i++) await delay();
            if (document.querySelector('script[src*="mermaid.min.js"]')) return 'early load';
            const diagrams = document.querySelectorAll('pre.mermaid');
            for (const [index, target] of [[1, 'last'], [0, 'first']]) {
                document.querySelector(`nav a[href="#${target}"]`).click();
                while (!diagrams[index].querySelector('svg .node')) await delay();
                if (index === 1 && diagrams[0].querySelector('svg')) return 'offscreen render';
            }
            return String(document.querySelectorAll('script[src*="mermaid.min.js"]').length);
        '''
        viewer.view.call_async_javascript_function(script, -1, None, None, None, None, done)
        timeout = GLib.timeout_add_seconds(8, loop.quit)
        loop.run()
        self.assertTrue(results, 'diagram did not render after navigation')
        GLib.source_remove(timeout)
        self.assertEqual(viewer.view.call_async_javascript_function_finish(results[0]).to_string(), '1')

    def test_file_monitor_survives_replacement_and_switch(self):
        viewer, _ = self.open(self.path)
        loop = GLib.MainLoop()
        loads = []

        def loaded(view, event):
            if event == W.LoadEvent.FINISHED:
                loads.append(viewer.path)
                loop.quit()

        def wait(ms):
            timer = GLib.timeout_source_new(ms)
            timer.set_callback(lambda *_: loop.quit())
            timer.attach(None)
            loop.run()
            timer.destroy()

        other = self.path.with_name('other.md')
        other.write_text('# Other')
        viewer, _ = self.open(other, viewer=viewer)
        connection = viewer.view.connect('load-changed', loaded)
        self.addCleanup(viewer.view.disconnect, connection)
        self.path.write_text('# Old')
        wait(250)
        self.assertEqual(loads, [])
        self.path.replace(other)
        wait(1500)
        self.assertEqual(loads, [other])
        other.write_text('# Updated')
        wait(1500)
        wait(250)
        self.assertEqual(loads, [other, other])

    def test_drawing_policy_follows_document(self):
        viewer, _ = self.open(self.path)
        settings = viewer.view.get_settings()
        default = W.Settings().get_hardware_acceleration_policy()
        for body, expected in [
            ('plain', W.HardwareAccelerationPolicy.NEVER),
            ('![local](test.png)', default),
            ('large\n\n' * 10_000, default),
            ('short again', W.HardwareAccelerationPolicy.NEVER),
        ]:
            self.path.write_text('# Test\n\n' + body)
            self.open(self.path, viewer=viewer)
            self.assertEqual(settings.get_hardware_acceleration_policy(), expected)

    def test_wheel_in_short_document(self):
        self.path.write_text('# Scroll\n\n' + '正文\n\n' * 60)
        viewer, _ = self.open(self.path)
        view = viewer.view

        def wheel(direction, ctrl=False):
            event = Gdk.Event.new(Gdk.EventType.SCROLL)
            event.window = view.get_window()
            event.set_device(view.get_display().get_default_seat().get_pointer())
            event.x = view.get_allocated_width() * 0.65
            event.y = view.get_allocated_height() * 0.5
            event.time = (GLib.get_monotonic_time() // 1000) % 2**32
            event.direction = direction
            if direction == Gdk.ScrollDirection.SMOOTH:
                event.delta_y = 1.0
            if ctrl:
                event.state = Gdk.ModifierType.CONTROL_MASK
            view.event(event)

        positions = [0]
        loop = GLib.MainLoop()

        def record(view, result):
            positions.append(view.evaluate_javascript_finish(result).to_double())
            loop.quit()

        def position(delay=0):
            before = len(positions)
            GLib.timeout_add(delay, viewer.js, 'window.scrollY', record)
            timeout = GLib.timeout_add_seconds(3, loop.quit)
            loop.run()
            self.assertEqual(len(positions), before + 1, 'no response from WebKit')
            GLib.source_remove(timeout)
            return positions[-1]

        for direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.SMOOTH):
            start = positions[-1]
            wheel(direction)
            moved = position(350)
            self.assertGreater(moved, start)
            # Replay a late load completion after a wheel movement, without timing an image load.
            viewer.loaded(view, W.LoadEvent.FINISHED)
            self.assertEqual(position(), moved, 'load completion undid the wheel movement')

        self.open(self.path, viewer=viewer, y=300)
        self.assertEqual(position(), 300, 'an untouched reload should restore its scroll position')
        self.assertEqual(view.get_zoom_level(), 1)
        wheel(Gdk.ScrollDirection.DOWN, ctrl=True)
        self.assertLess(view.get_zoom_level(), 1)


if __name__ == '__main__':
    unittest.main()
