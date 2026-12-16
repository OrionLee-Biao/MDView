import runpy
from pathlib import Path
m = runpy.run_path(str(Path(__file__).with_name('mdv')))
v = m['Viewer']()
Gtk, GLib = m['Gtk'], m['GLib']
colors = []

def check(view, result):
    colors.append(view.evaluate_javascript_finish(result).to_string())
    if len(colors) == 5:
        Gtk.main_quit()
        return
    v.cycle()
    measure()

def measure():
    v.view.evaluate_javascript('''[document.body, document.querySelector('.mermaid')]
        .map(el => getComputedStyle(el).backgroundColor).join('|')''', -1, None, None, None, check)

v.view.connect('load-changed', lambda _, event: measure() if event == m['W'].LoadEvent.FINISHED else None)
v.open(m['ROOT']/'欢迎.md')
GLib.timeout_add_seconds(5, Gtk.main_quit)
Gtk.main()
print(colors)
assert len(colors) == 5 and all(a != b for a,b in zip(colors,colors[1:]))
assert 'rgb(15, 15, 15)|rgb(26, 26, 26)' in colors
