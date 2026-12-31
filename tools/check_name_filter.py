"""Check the AAA prefix edit using the New Game validator in overlay 1."""

import argparse
from pathlib import Path

import name_filter as bw
import pac
from check_display_cells import ARGS, SOURCE, Machine, expect
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP


class Validator(Machine):
    def __init__(self, link, rom):
        super().__init__(link, duel=False, hooks=["File_Load", "File_Free"])
        start, size = overlays(rom)["ov001"][1:3]
        code = (link / "build/arm9_ov001.bin").read_bytes()
        expect("keyboard code size", len(code), size)
        self.cpu.mem_write(start, code)
        files = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/bin.pac"]))
        self.members = {"/bin/" + name: files[name] for name in bw.MEMBERS}
        self.loaded = {}

    def hook(self, cpu, pc, size, name):
        arg = cpu.reg_read(ARGS[0])
        if name == "File_Load":
            path = bytes(cpu.mem_read(arg, 64)).split(b"\0")[0].decode("ascii").lower()
            data = self.members[path]
            arg = 0x023B0000 if "_text_" in path else 0x023C0000
            if len(data) > 0x10000:
                raise SystemExit("filter resource exceeds the test buffer")
            expect("unused filter slot", arg not in self.loaded, True)
            if path == "/bin/bw_text_e.bin" and self.language:
                # The Western path has finished folding the name before loading E.
                start = cpu.reg_read(UC_ARM_REG_SP) + 0x24
                self.folded = bytes(cpu.mem_read(start, 32)).split(b"\0", 1)[0]
            self.loaded[arg] = path
            cpu.mem_write(arg, data)
        else:
            self.events.append(self.loaded.pop(arg))
            arg = 0
        cpu.reg_write(ARGS[0], arg)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def accepts(self, sample, language):
        self.language = language
        self.folded = None
        self.events.clear()
        if not 0 < len(sample) < 32 or b"\0" in sample:
            raise ValueError("invalid name probe")
        self.cpu.mem_write(self.addr["gSaveProfile"] + 0x2438, (language << 8).to_bytes(4, "little"))
        self.cpu.mem_write(SOURCE, sample + b"\0")
        result = self.call("func_ov001_0214919c", self.addr["data_ov001_0214c3d4"], SOURCE, thumb=False)
        expect("released filter files", self.loaded, {})
        if language:
            expect("Western fold", self.folded == sample.translate(bw.FOLD), True)
            expect("released Western pair", self.events, ["/bin/bw_text_e.bin", "/bin/bw_indx_e.bin"])
        return result


def check(link, edited):
    rom = (link / "yugioh2011_eur.nds").read_bytes()
    base = Validator(link, rom)
    changed = Validator(link, edited.read_bytes())
    for name in bw.MEMBERS:
        path = "/bin/" + name
        expect(f"changed {name}", base.members[path] != changed.members[path], name.endswith("_e.bin"))

    def rows(machine):
        return bw.unpack("e", *(machine.members["/bin/" + name] for name in bw.filenames("e")))

    original = rows(base)
    expect("distinct Western records", set(rows(changed)) == set(original) | {"aaa"}, True)
    for start in range(1, 256, 20):
        base.accepts(bytes(range(start, min(start + 20, 256))), 1)

    rejected = ("aaa", "AAA", "AaAb", "b aaa", "b  AAA", "ＡＡＡ")
    for sample in (*rejected, "aa", "aab", "baaa", "b-aaa", "ＡＡＢ"):
        language = 1 if sample.isascii() else 0
        data = sample.encode("shift_jis")
        expect(f"original {sample}", base.accepts(data, language), 1)
        expect(f"edited {sample}", changed.accepts(data, language), int(sample not in rejected))

    # Moving rows changes the path of the binary search. Recheck every original E sample.
    for index, value in enumerate(original):
        data = value.encode("latin-1").upper()
        before = base.accepts(data, 1)
        expect(f"original E[{index}]", before, int(index == 145))
        expect(f"edited E[{index}]", changed.accepts(data, 1), before)
    print("New Game filter OK: 255 nonzero bytes, 11 name probes and all original Western samples")


def keyboard(emulator, rom, edited):
    """Compare the real keyboard paths on fresh English cartridges."""
    import shutil
    import tempfile
    import time
    import zlib

    from check_melonds_new_game import BUTTONS, SETUP, press
    from check_melonds_shop import tap_screen
    from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window

    name_box = SETUP[5][1]
    steps = [
        *SETUP[:5],
        ("first a", name_box, 0xD750CBCE, "A"),
        ("second a", name_box, 0xDC622458, "A"),
        ("third a", name_box, 0x8F45FC2C, "Start"),
        SETUP[6],
    ]
    if edited:
        steps.extend([
            ("rejection", (16, 258, 222, 283), 0xBEB21BF1, "A"),
            ("back at keyboard", (16, 258, 222, 283), 0x05E65075, "DEL"),
            ("corrected name", name_box, 0xDC622458, "Start"),
            SETUP[6],
        ])
    steps.append(SETUP[7])
    steps.append(("appearance", *SETUP[8][1:3], None))
    index = 0

    def inspect(user, hwnd, image):
        nonlocal index
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")
        label, rect, checksum, key = steps[index]
        if zlib.crc32(screen.crop(rect).tobytes()) == checksum:
            if key is None:
                return True
            # The keyboard prompt can appear before it accepts the first letter.
            time.sleep(1.2 if label == "keyboard" else 0.6)
            if key == "DEL":
                tap_screen(user, hwnd, 114, 149)
            else:
                press(user, hwnd, key, 0.12, keys=BUTTONS)
            index += 1

    with tempfile.TemporaryDirectory(prefix="byyp-name-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(rom, root / "test.nds")
        mapping = "".join(f"{button} = {key}\n" for button, (key, _) in BUTTONS.items())
        (root / "melonDS.toml").write_text(
            f"LimitFPS = false\n[Instance0]\n[Instance0.Keyboard]\n{mapping}"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        if not run_window(root, 90, inspect):
            raise SystemExit(f"{rom}: timeout waiting for {steps[index][0]}")
        print(f"{rom} OK: {'aaa rejected, aa accepted' if edited else 'aaa accepted'}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="original build providing the code and baseline ROM")
    parser.add_argument("edited", type=Path, help="ROM rebuilt with the AAA prefix")
    parser.add_argument("--melonds", type=Path, help="also check both keyboards in Windows melonDS 1.1")
    args = parser.parse_args()
    check(args.link, args.edited)
    if args.melonds:
        keyboard(args.melonds, args.link / "yugioh2011_eur.nds", False)
        keyboard(args.melonds, args.edited, True)
