import runpy
from pathlib import Path

module = runpy.run_path(str(Path(__file__).with_name('mdv')))
v = module['Viewer']()
Gdk = module['Gdk']

def key(name, ctrl=False):
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.keyval = Gdk.keyval_from_name(name)
    event.window = v.win.get_window()
    event.state = Gdk.ModifierType.CONTROL_MASK if ctrl else Gdk.ModifierType(0)
    event.set_device(Gdk.Display.get_default().get_default_seat().get_keyboard())
    v.win.event(event)

for close in [lambda: key('Escape'), lambda: key('f', True), lambda: v.close_button.clicked()]:
    key('f', True)
    assert v.entry.get_visible(), 'Ctrl+F did not open search'
    v.entry.set_text('test')
    close()
    assert not v.entry.get_visible(), 'Search still visible'
print('PASS: Escape, Ctrl+F, close button')
