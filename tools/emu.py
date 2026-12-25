"""Project emulator control for Ymir (portable copy in work/emulator/ymir).

Ymir has no remote debugger, so this tool talks to the running process directly:
  * start/stop the project's own Ymir (matched by full exe path, never the user's copy)
  * locate Saturn work RAM inside the process (signature search) and read/write it
  * press pad buttons by posting key messages to the window (no focus needed)
  * grab screenshots of the window client area with PrintWindow

CLI:
  python tools/emu.py start [disc.cue]     start (default: original disc)
  python tools/emu.py stop
  python tools/emu.py shot <out.png>
  python tools/emu.py press <button> [frames]   buttons: A B C X Y Z L R START UP DOWN LEFT RIGHT
  python tools/emu.py peek <addr> <len>
  python tools/emu.py loadstate <slot> / savestate <slot>
"""
import ctypes
import ctypes.wintypes as wt
import os
import struct
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EMU_DIR = os.path.join(ROOT, 'work', 'emulator', 'ymir')
EXE = os.path.join(EMU_DIR, 'ymir-sdl3.exe')
PROFILE = os.path.join(EMU_DIR, 'profile')
ORIG_CUE = os.path.join(ROOT, 'Sotsugyou Crossworld (Japan).cue')

# Keyboard binds from the project profile (Ymir.toml, Input.Port1.ControlPad)
KEYS = {'A': 'J', 'B': 'K', 'C': 'L', 'X': 'U', 'Y': 'I', 'Z': 'O', 'L': 'Q', 'R': 'E',
        'START': 'F', 'UP': 'W', 'DOWN': 'S', 'LEFT': 'A', 'RIGHT': 'D'}

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
u32 = ctypes.WinDLL('user32', use_last_error=True)
g32 = ctypes.WinDLL('gdi32', use_last_error=True)
PROCESS_ALL = 0x1F0FFF
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t,
                                   ctypes.POINTER(ctypes.c_size_t)]
u32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
u32.GetDC.restype = wt.HDC
u32.GetDC.argtypes = [wt.HWND]
u32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
u32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
u32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
g32.CreateCompatibleDC.restype = wt.HDC
g32.CreateCompatibleDC.argtypes = [wt.HDC]
g32.CreateCompatibleBitmap.restype = wt.HBITMAP
g32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
g32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
g32.DeleteObject.argtypes = [wt.HGDIOBJ]
g32.DeleteDC.argtypes = [wt.HDC]
g32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_char_p, wt.UINT]


class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p),
                ('AllocationProtect', wt.DWORD), ('PartitionId', wt.WORD),
                ('RegionSize', ctypes.c_size_t), ('State', wt.DWORD), ('Protect', wt.DWORD),
                ('Type', wt.DWORD)]


def find_pids():
    """PIDs of ymir-sdl3.exe whose image path is the project copy."""
    psapi = ctypes.WinDLL('psapi')
    arr = (wt.DWORD * 4096)()
    needed = wt.DWORD()
    psapi.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(needed))
    pids = []
    for pid in arr[:needed.value // 4]:
        h = k32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not h:
            continue
        buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(1024)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            if os.path.normcase(buf.value) == os.path.normcase(EXE):
                pids.append(pid)
        k32.CloseHandle(h)
    return pids


def stop():
    for pid in find_pids():
        subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
    for _ in range(50):
        if not find_pids():
            return
        time.sleep(0.1)


def start(disc=None):
    stop()
    disc = disc or ORIG_CUE
    subprocess.Popen([EXE, '-p', PROFILE, '-d', os.path.abspath(disc)], cwd=EMU_DIR)
    for _ in range(100):
        if find_window():
            return True
        time.sleep(0.2)
    return False


def find_window():
    pids = set(find_pids())
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        pid = wt.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and u32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    u32.EnumWindows(cb, 0)
    return found[0] if found else None


class Proc:
    """Read/write Saturn memory inside the Ymir process."""

    def __init__(self):
        pids = find_pids()
        if not pids:
            raise RuntimeError('project Ymir is not running')
        self.h = k32.OpenProcess(PROCESS_ALL, False, pids[0])
        self.wram_h = None  # host address of Saturn 0x06000000
        self.wram_l = None  # host address of Saturn 0x00200000

    def regions(self):
        a = 0
        mbi = MBI()
        while k32.VirtualQueryEx(self.h, ctypes.c_void_p(a), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            if mbi.State == 0x1000 and mbi.Protect in (0x04, 0x40):  # RW / RWX commit
                yield mbi.BaseAddress, mbi.RegionSize
            a = (mbi.BaseAddress or 0) + mbi.RegionSize
            if a >= 0x7FFFFFFFFFFF:
                break

    def rd_host(self, addr, n):
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
            return None
        return buf.raw[:got.value]

    def wr_host(self, addr, data):
        got = ctypes.c_size_t()
        return k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), data, len(data), ctypes.byref(got))

    def locate(self, kernel_path=None, font_path=None):
        """Find WRAM-H by the kernel image at 0x06010000 and WRAM-L by KANA.FON at 0x00200000."""
        kernel_path = kernel_path or os.path.join(ROOT, 'work', 'source', 'files', '0KERNEL.BIN')
        font_path = font_path or os.path.join(ROOT, 'work', 'source', 'files', 'KANJI.FON')
        # Ymir keeps WRAM-L (1 MiB) immediately followed by WRAM-H (1 MiB), big-endian.
        # The kernel's first instructions at 0x06010000 are stable across builds.
        ksig = open(kernel_path, 'rb').read()[0x100:0x120]
        for base, size in self.regions():
            if size < 0x200000:
                continue
            for off in range(0, size, 0x400000):
                chunk = self.rd_host(base + off, min(0x400000 + 0x20, size - off))
                if not chunk:
                    continue
                i = chunk.find(ksig)
                if i >= 0:
                    self.wram_h = base + off + i - 0x10100
                    self.wram_l = self.wram_h - 0x100000
                    return self.wram_h, self.wram_l
        return None, None

    def host(self, a):
        a &= 0x0FFFFFFF
        if 0x06000000 <= a < 0x06100000:
            return self.wram_h + (a - 0x06000000)
        if 0x00200000 <= a < 0x00300000:
            return self.wram_l + (a - 0x00200000)
        raise ValueError('unmapped %08x' % a)

    def read(self, a, n):
        return self.rd_host(self.host(a), n)

    def write(self, a, data):
        return self.wr_host(self.host(a), data)

    def u32(self, a):
        return struct.unpack('>I', self.read(a, 4))[0]


# --- game-side input injection -------------------------------------------------
# 0x0601086E (vblank) stores ~SMPC pad data into PAD1_RAW each frame; the main loop
# copies it to PAD_CUR (0x06041D3C) and derives held/pressed/repeat. Ymir ignores
# posted keys for the pad, so we overwrite PAD1_RAW continuously for a few frames.
PAD1_RAW = 0x06041D1C
PAD_BITS = {'RIGHT': 0x8000, 'LEFT': 0x4000, 'DOWN': 0x2000, 'UP': 0x1000, 'START': 0x0800,
            'A': 0x0400, 'C': 0x0200, 'B': 0x0100, 'R': 0x0080, 'X': 0x0040, 'Y': 0x0020,
            'Z': 0x0010, 'L': 0x0008}


# Debug-only RAM patch of the vblank pad read (0x06010898..0x060108AB): port-1 raw word
# becomes ~smpc | (MAILBOX << 8); port-2 raw is forced to 0 (single-player game).
# MAILBOX = byte +15 of the port-1 struct, unused by the game.
PAD_MAILBOX = 0x06041D2B
PAD_PATCH_ADDR = 0x06010898
PAD_PATCH_ORIG = bytes.fromhex('63f2 8531 6007 2501 63f2 7304 8531 6007 a003 2601'.replace(' ', ''))
PAD_PATCH_NEW = bytes.fromhex('845f 4018 6403 8531 6007 204b 2501 e000 a003 2601'.replace(' ', ''))


def pause_toggle():
    key('PAUSE')


def install_pad_hook(proc):
    cur = proc.read(PAD_PATCH_ADDR, len(PAD_PATCH_NEW))
    if cur == PAD_PATCH_NEW:
        return True
    if cur != PAD_PATCH_ORIG:
        raise RuntimeError('pad routine not as expected: ' + cur.hex())
    pause_toggle(); time.sleep(0.15)
    proc.write(PAD_MAILBOX, b'\0')
    proc.write(PAD_PATCH_ADDR, PAD_PATCH_NEW)
    time.sleep(0.05); pause_toggle()
    return True


def pad(proc, buttons, hold=0.12, release=0.15):
    """Hold the given pad buttons (list or '+'-joined string; high-byte buttons only)."""
    install_pad_hook(proc)
    if isinstance(buttons, str):
        buttons = buttons.split('+')
    v = 0
    for b in buttons:
        v |= PAD_BITS[b.upper()]
    if v & 0xFF:
        raise ValueError('only D-pad/Start/A/B/C can be injected')
    proc.write(PAD_MAILBOX, bytes([v >> 8]))
    time.sleep(hold)
    proc.write(PAD_MAILBOX, b'\0')
    time.sleep(release)


WM_KEYDOWN, WM_KEYUP = 0x100, 0x101


def _vk(key):
    return ord(key.upper()) if len(key) == 1 else {'RETURN': 0x0D, 'F2': 0x71, 'F3': 0x72, 'F12': 0x7B,
                                                   'PAUSE': 0x13}[key]


def key(k, hold=0.08):
    hwnd = find_window()
    vk = _vk(k)
    sc = u32.MapVirtualKeyW(vk, 0)
    u32.PostMessageW(hwnd, WM_KEYDOWN, vk, 1 | (sc << 16))
    time.sleep(hold)
    u32.PostMessageW(hwnd, WM_KEYUP, vk, 1 | (sc << 16) | (0xC0 << 24))
    time.sleep(0.05)


def press(btn, hold=0.1):
    key(KEYS[btn.upper()], hold)


def snap(path):
    """Native-resolution screenshot through Ymir's own capture (F12), moved to path."""
    sdir = os.path.join(PROFILE, 'screenshots')
    os.makedirs(sdir, exist_ok=True)
    before = set(os.listdir(sdir))
    key('F12')
    for _ in range(40):
        new = set(os.listdir(sdir)) - before
        if new:
            src = os.path.join(sdir, sorted(new)[-1])
            time.sleep(0.2)
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            for _ in range(40):              # Ymir may still be writing the file
                try:
                    os.replace(src, path)
                    break
                except PermissionError:
                    time.sleep(0.05)
            return path
        time.sleep(0.1)
    raise RuntimeError('screenshot not produced')


def shot(path):
    from PIL import Image
    hwnd = find_window()
    r = wt.RECT()
    u32.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right, r.bottom
    hdc = u32.GetDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    g32.SelectObject(mdc, bmp)
    u32.PrintWindow(hwnd, mdc, 3)  # PW_CLIENTONLY | PW_RENDERFULLCONTENT
    bi = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    g32.GetDIBits(mdc, bmp, 0, h, buf, bi, 0)
    g32.DeleteObject(bmp); g32.DeleteDC(mdc); u32.ReleaseDC(hwnd, hdc)
    img = Image.frombuffer('RGBA', (w, h), buf.raw, 'raw', 'BGRA', 0, 1).convert('RGB')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    img.save(path)
    return img


def screen_kind(path):
    """Rough classifier for navigation: 'menu_bg' (yellow-green flower wallpaper used by the
    title menu, quiz and scene screens), 'black', or 'other'."""
    from PIL import Image
    im = Image.open(path).convert('RGB').resize((32, 22))
    px = list(im.getdata())
    r = sum(p[0] for p in px) / len(px); g = sum(p[1] for p in px) / len(px); b = sum(p[2] for p in px) / len(px)
    if r + g + b < 30:
        return 'black'
    tl = [im.getpixel((x, y)) for x in range(6) for y in range(6)]
    tr, tg, tb = (sum(p[i] for p in tl) / len(tl) for i in range(3))
    if tg > tb + 30 and tr > tb + 20:
        return 'menu_bg'
    return 'other'


def to_title_menu(proc, tmp=None, tries=15, gap=3.0):  # gap: shorter when the emulator runs fast
    """From boot / attract / title: press START until the title menu (New Game ...) shows."""
    tmp = tmp or os.path.join(ROOT, 'work', 'emulator', 'nav_tmp.png')
    for _ in range(tries):
        snap(tmp)
        if screen_kind(tmp) == 'menu_bg':
            time.sleep(gap / 2)
            snap(tmp)                       # an opening frame can look like the wallpaper: check twice
            if screen_kind(tmp) == 'menu_bg':
                return True
        pad(proc, 'START')
        time.sleep(gap)
    return False


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'start':
        print(start(sys.argv[2] if len(sys.argv) > 2 else None))
    elif cmd == 'stop':
        stop()
    elif cmd == 'shot':
        shot(sys.argv[2])
    elif cmd == 'press':
        for b in sys.argv[2:]:
            press(b)
    elif cmd == 'peek':
        p = Proc(); p.locate()
        print(p.read(int(sys.argv[2], 16), int(sys.argv[3], 0)).hex(' '))
    elif cmd == 'savestate':
        key('F2')
    elif cmd == 'menu':
        p = Proc(); p.locate()
        print(to_title_menu(p))
    elif cmd == 'loadstate':
        key('F3')
