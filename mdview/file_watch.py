"""Watch one document across in-place writes and atomic editor saves."""

from gi.repository import Gio, GLib


def revision(info):
    # Atomic saves may preserve both size and mtime but replace the inode.
    return info.st_ino, info.st_mtime_ns, info.st_size, info.st_ctime_ns


class FileWatch:
    def __init__(self, path, changed):
        self.changed = changed
        self.pending = None
        self.fallback = None
        self.monitor = None
        try:
            file = Gio.File.new_for_path(str(path))
            self.monitor = file.monitor_file(Gio.FileMonitorFlags.NONE, None)
            self.monitor.connect('changed', self._schedule)
        except GLib.Error:
            # Only filesystems without monitor support need periodic checks.
            self.fallback = GLib.timeout_add_seconds(2, self._poll)

    def _schedule(self, *_):
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(100, self._notify)

    def _notify(self):
        self.pending = None
        self.changed()
        return GLib.SOURCE_REMOVE

    def _poll(self):
        self.changed()
        return GLib.SOURCE_CONTINUE

    def close(self):
        if self.monitor:
            self.monitor.disconnect_by_func(self._schedule)
            self.monitor.cancel()
        for timer in (self.pending, self.fallback):
            if timer:
                GLib.source_remove(timer)
