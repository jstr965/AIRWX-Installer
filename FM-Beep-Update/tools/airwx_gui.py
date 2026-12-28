#!/usr/bin/env python3
"""AIR + WX memory tool: a window around tools/airwx_csv.py.

Find airports near you, check a CSV, write it to the radio, or put a backup back.
Run from PowerShell in the Open-UV5R-Mini-main folder:   py tools\\airwx_gui.py
"""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # Open-UV5R-Mini-main: where CSVs and backups are kept
TOOL = os.path.join(HERE, 'airwx_csv.py')


def ensure_pyserial():
    try:
        import serial  # noqa: F401
        import serial.tools.list_ports  # noqa: F401
        return True
    except ImportError:
        pass
    if not messagebox.askyesno('pyserial', 'This Python has no pyserial (needed for the cable).\nInstall it now?'):
        return False
    r = subprocess.run([sys.executable, '-m', 'pip', 'install', '--user', 'pyserial'], capture_output=True, text=True)
    if r.returncode != 0:
        messagebox.showerror('pyserial', 'Install failed:\n' + (r.stderr or r.stdout)[-800:])
        return False
    import importlib
    import site
    site.addsitedir(site.getusersitepackages())     # a user folder pip may have just made
    importlib.invalidate_caches()
    return True


def list_ports():
    try:
        from serial.tools import list_ports as lp
        return ['%s  %s' % (p.device, p.description) for p in lp.comports()]
    except Exception:
        return []


class App:
    def __init__(self, root):
        self.root = root
        root.title('AIR + WX memories')
        root.geometry('760x600')
        self.q = queue.Queue()
        self.busy = False
        pad = dict(padx=6, pady=4)

        # --- 1. airports near a place
        f1 = ttk.LabelFrame(root, text='1. Airports near you (no radio needed)')
        f1.pack(fill='x', **pad)
        ttk.Label(f1, text='Airport code or lat,lon:').grid(row=0, column=0, sticky='w', **pad)
        self.place = tk.StringVar(value='KPHX')
        ttk.Entry(f1, textvariable=self.place, width=18).grid(row=0, column=1, sticky='w', **pad)
        ttk.Label(f1, text='Radius (nautical miles):').grid(row=0, column=2, sticky='w', **pad)
        self.radius = tk.StringVar(value='30')
        ttk.Spinbox(f1, from_=5, to=200, increment=5, textvariable=self.radius, width=6).grid(row=0, column=3, **pad)
        self.b_near = ttk.Button(f1, text='Make list', command=self.do_near)
        self.b_near.grid(row=0, column=4, **pad)

        # --- 2. CSV files
        f2 = ttk.LabelFrame(root, text='2. CSV files to put in the radio (airband only; several files are fine)')
        f2.pack(fill='x', **pad)
        self.files = tk.Listbox(f2, height=4)
        self.files.grid(row=0, column=0, rowspan=3, sticky='nsew', **pad)
        f2.columnconfigure(0, weight=1)
        ttk.Button(f2, text='Add...', command=self.add_files).grid(row=0, column=1, sticky='ew', **pad)
        ttk.Button(f2, text='Remove', command=self.remove_file).grid(row=1, column=1, sticky='ew', **pad)
        self.b_check = ttk.Button(f2, text='Check', command=self.do_check)
        self.b_check.grid(row=2, column=1, sticky='ew', **pad)

        # --- 3. the radio
        f3 = ttk.LabelFrame(root, text='3. The radio (switched on normally, cable pushed in; close the flasher first)')
        f3.pack(fill='x', **pad)
        ttk.Label(f3, text='Port:').grid(row=0, column=0, sticky='w', **pad)
        self.port = tk.StringVar()
        self.cb_port = ttk.Combobox(f3, textvariable=self.port, width=48, state='readonly')
        self.cb_port.grid(row=0, column=1, sticky='w', **pad)
        ttk.Button(f3, text='Refresh', command=self.refresh_ports).grid(row=0, column=2, **pad)
        self.clear = tk.BooleanVar(value=False)
        ttk.Checkbutton(f3, text='Also remove memories of other bands', variable=self.clear).grid(row=1, column=1, sticky='w', **pad)
        self.b_write = ttk.Button(f3, text='Write to radio', command=self.do_write)
        self.b_write.grid(row=0, column=3, **pad)
        self.b_restore = ttk.Button(f3, text='Restore backup...', command=self.do_restore)
        self.b_restore.grid(row=1, column=3, **pad)

        # --- output
        self.out = tk.Text(root, height=14, wrap='word', font=('Consolas', 9))
        self.out.pack(fill='both', expand=True, **pad)
        self.status = tk.StringVar(value='Ready. Files are kept in ' + ROOT)
        ttk.Label(root, textvariable=self.status).pack(fill='x', padx=6, pady=(0, 6))

        self.refresh_ports()
        for n in sorted(os.listdir(ROOT)):
            if n.lower().startswith('near-') and n.lower().endswith('.csv'):
                self.files.insert('end', os.path.join(ROOT, n))
        root.after(100, self.pump)

    # ------------------------------------------------------------------ helpers
    def say(self, s):
        self.out.insert('end', s)
        self.out.see('end')

    def refresh_ports(self):
        ports = list_ports()
        self.cb_port['values'] = ports
        if ports and not any(self.port.get().split(' ')[0] == p.split(' ')[0] for p in ports):
            cp = [p for p in ports if 'CP210' in p or 'USB' in p.upper()]
            self.port.set((cp or ports)[0])
        if not ports:
            self.port.set('')

    def port_name(self):
        p = self.port.get().split(' ')[0]
        if not p:
            messagebox.showwarning('Port', 'No port chosen. Plug in the cable and press Refresh.')
        return p

    def csvs(self):
        f = list(self.files.get(0, 'end'))
        if not f:
            messagebox.showwarning('CSV', 'Add a CSV file first (or make one in step 1).')
        return f

    def add_files(self):
        for p in filedialog.askopenfilenames(initialdir=ROOT, title='CSV files',
                                             filetypes=[('CSV files', '*.csv'), ('All files', '*.*')]):
            if p not in self.files.get(0, 'end'):
                self.files.insert('end', p)

    def remove_file(self):
        for i in reversed(self.files.curselection()):
            self.files.delete(i)

    def run(self, args, title, on_done=None):
        if self.busy:
            return
        self.busy = True
        for b in (self.b_near, self.b_check, self.b_write, self.b_restore):
            b.state(['disabled'])
        self.status.set(title + '...')
        self.say('\n> airwx_csv.py %s\n' % ' '.join(args))

        def work():
            try:
                p = subprocess.Popen([sys.executable, '-u', TOOL] + args, cwd=ROOT, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, bufsize=1,
                                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                for line in p.stdout:
                    self.q.put(('out', line))
                self.q.put(('done', p.wait(), title, on_done))
            except Exception as e:
                self.q.put(('out', 'Could not start: %s\n' % e))
                self.q.put(('done', 1, title, None))
        threading.Thread(target=work, daemon=True).start()

    def pump(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == 'out':
                    self.say(m[1])
                else:
                    _, rc, title, cb = m
                    self.busy = False
                    for b in (self.b_near, self.b_check, self.b_write, self.b_restore):
                        b.state(['!disabled'])
                    self.status.set('%s: %s' % (title, 'done' if rc == 0 else 'FAILED (see above)'))
                    if rc == 0 and cb:
                        cb()
        except queue.Empty:
            pass
        self.root.after(100, self.pump)

    # ------------------------------------------------------------------ actions
    def do_near(self):
        place = self.place.get().strip()
        if not place:
            return
        out = os.path.join(ROOT, 'near-%s.csv' % ''.join(c if c.isalnum() or c in '.-' else '_' for c in place))

        def add():
            if out not in self.files.get(0, 'end'):
                self.files.insert('end', out)
        self.run(['near', place, '--radius', self.radius.get() or '40', '-o', out], 'Make list', add)

    def do_check(self):
        f = self.csvs()
        if f:
            self.run(['check'] + f, 'Check')

    def do_write(self):
        f, port = self.csvs(), None
        if f:
            port = self.port_name()
        if not (f and port):
            return
        if not messagebox.askyesno('Write to radio',
                                   'Replace the airband memories and all zones in the radio on %s with:\n\n%s\n\n'
                                   'What the radio has now is saved to a backup file first.' % (
                                       port, '\n'.join(os.path.basename(x) for x in f))):
            return
        self.run(['write', '--port', port] + (['--clear'] if self.clear.get() else []) + f, 'Write')

    def do_restore(self):
        port = self.port_name()
        if not port:
            return
        b = filedialog.askopenfilename(initialdir=ROOT, title='Backup to put back',
                                       filetypes=[('AIR + WX backups', '*.awx'), ('All files', '*.*')])
        if b and messagebox.askyesno('Restore', 'Put %s back into the radio on %s?' % (os.path.basename(b), port)):
            self.run(['restore', b, '--port', port], 'Restore')


def main():
    root = tk.Tk()
    if not os.path.exists(TOOL):
        messagebox.showerror('AIR + WX', 'airwx_csv.py was not found next to this script:\n' + TOOL)
        return
    root.withdraw()
    ensure_pyserial()
    root.deiconify()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
