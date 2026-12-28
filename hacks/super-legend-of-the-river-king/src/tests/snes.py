"""Small, silent libretro frontend for the Snes9x input tests. One core per process."""
import ctypes as C
from pathlib import Path
import tempfile

from PIL import Image


class GameInfo(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p),
                ('size', C.c_size_t), ('meta', C.c_char_p)]


class SystemInfo(C.Structure):
    _fields_ = [('name', C.c_char_p), ('version', C.c_char_p), ('types', C.c_char_p),
                ('full_path', C.c_bool), ('block_extract', C.c_bool)]


U = C.c_uint
S = C.c_int16
N = C.c_size_t
PTR = C.c_void_p
ENV = C.CFUNCTYPE(C.c_bool, U, PTR)
VIDEO = C.CFUNCTYPE(None, PTR, U, U, N)
AUDIO = C.CFUNCTYPE(None, S, S)
BATCH = C.CFUNCTYPE(N, PTR, N)
POLL = C.CFUNCTYPE(None)
PAD = C.CFUNCTYPE(S, U, U, U, U)
KEYS = 'B Y SELECT START UP DOWN LEFT RIGHT A X L R'.split()


class Core:
    def __init__(self, library, image):
        self.directory = tempfile.TemporaryDirectory()
        self.path = C.c_char_p(self.directory.name.encode())
        self.keys = self.frames = self.fmt = 0
        self.video = None
        self.rom = image
        self.lib = lib = C.CDLL(str(Path(library).resolve(strict=True)))
        self.callbacks = [
            ENV(self.environment), VIDEO(self.display), AUDIO(lambda *_: None),
            BATCH(lambda _, length: length), POLL(lambda: None), PAD(self.controller)
        ]
        for name, callback in zip(('environment', 'video_refresh', 'audio_sample',
                                   'audio_sample_batch', 'input_poll', 'input_state'), self.callbacks):
            getattr(lib, 'retro_set_' + name)(callback)
        info = SystemInfo()
        lib.retro_get_system_info(C.byref(info))
        print(info.name.decode(), info.version.decode(), flush=True)
        if info.name != b'Snes9x' or info.full_path:
            raise RuntimeError('The tests target the mainline, in-memory Snes9x libretro core')
        lib.retro_init()
        lib.retro_get_memory_data.restype = PTR
        lib.retro_get_memory_size.restype = lib.retro_serialize_size.restype = N
        lib.retro_load_game.restype = lib.retro_serialize.restype = lib.retro_unserialize.restype = C.c_bool
        self.image = C.create_string_buffer(image, len(image))
        game = GameInfo(b'knt2_en.sfc', C.cast(self.image, PTR), len(image), None)
        if not lib.retro_load_game(C.byref(game)):
            raise RuntimeError('Snes9x rejected the ROM')
        lib.retro_set_controller_port_device(0, 1)
        self.memory()
        self.power_on = self.save()

    def environment(self, cmd, data):
        cmd &= 0xffff
        if cmd in (9, 31):  # system and save directories, never point to real saves
            C.cast(data, C.POINTER(C.c_char_p))[0] = self.path
        elif cmd == 10:
            self.fmt = C.cast(data, C.POINTER(C.c_int))[0]
        elif cmd == 3:
            C.cast(data, C.POINTER(C.c_bool))[0] = True
        else:
            return False
        return True

    def controller(self, port, device, index, button):
        if port or index or device != 1:
            return 0
        return self.keys if button == 256 else (self.keys >> button) & 1

    def display(self, data, width, height, pitch):
        if data:
            self.video = C.string_at(data, pitch * height), width, height, pitch

    def screen(self):
        data, w, h, pitch = self.video
        if self.fmt == 1:
            return Image.frombytes('RGBA', (w, h), data, 'raw', 'BGRA', pitch, 1).convert('RGB')
        mode = 'BGR;16' if self.fmt == 2 else 'BGR;15'
        return Image.frombytes('RGB', (w, h), data, 'raw', mode, pitch, 1)

    def memory(self):
        def block(kind, expected):
            ptr = self.lib.retro_get_memory_data(kind)
            if not ptr or self.lib.retro_get_memory_size(kind) != expected:
                raise RuntimeError(f'Unexpected size for libretro memory region {kind}')
            return (C.c_ubyte * expected).from_address(ptr)
        self.sram = block(0, 8192)
        self.ram = block(2, 131072)
        self.vram = block(3, 65536)

    def read(self, address):
        return self.ram[address] | self.ram[address+1] << 8

    def save(self):
        size = self.lib.retro_serialize_size()
        buffer = C.create_string_buffer(size)
        if not self.lib.retro_serialize(buffer, N(size)):
            raise RuntimeError('Snes9x snapshot failed')
        return self.frames, buffer

    def load(self, snapshot):
        self.frames, buffer = snapshot
        if not self.lib.retro_unserialize(buffer, N(C.sizeof(buffer))):
            raise RuntimeError('Snes9x restore failed')
        self.memory()

    def restart(self, keep_sram=False):
        backup = bytes(self.sram)
        self.load(self.power_on)
        if keep_sram:
            self.sram[:] = backup

    def advance(self, duration, buttons=''):
        self.keys = sum(1 << KEYS.index(k) for k in buttons.split('+')) if buttons else 0
        for _ in range(duration):
            self.lib.retro_run()
        self.keys = 0
        self.frames += duration

    def play(self, sequence):
        """A = tap for 4 frames and wait 28. UP:10:15 = hold 10 then wait 15."""
        for step in sequence.split():
            prefix, _, action = step.rpartition('*')
            for _ in range(int(prefix or 1)):
                if action.isdigit():
                    self.advance(int(action))
                else:
                    buttons, hold, pause = (action + '::').split(':')[:3]
                    self.advance(int(hold or 4), buttons)
                    self.advance(int(pause or (0 if hold else 28)))

    def close(self):
        self.lib.retro_unload_game()
        self.lib.retro_deinit()
        self.directory.cleanup()
