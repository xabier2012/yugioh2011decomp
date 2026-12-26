"""Follow the last pit01 scene through staff roll, story commit and the title request.

Run with Unicorn 2.1.4, for example
    python tools/check_story_credits.py build/eur build/eur/shift-ov031 --all-languages
"""

import argparse
from contextlib import ExitStack
from pathlib import Path

import lz
import ncgr
import nclr
import nscr
import pac
from check_display_cells import ARGS, expect
from check_shift import overlays
from check_story_exit import DISPATCH, NONE, Exit
from check_story_milestones import GATE
from check_story_save import LOCK, STORY_SIZE, StorySave
from check_story_scenes import Scenes, edit_pit01
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R5

CREDITS = "func_ov031_0217e474"
PULSE = "func_ov031_0217d8c8"
TITLE = "Overlay31_RunThreeStages"
PANEL = 9628
COMMIT = PANEL + 30
CLEANUP = COMMIT + 119 + 30
DESTINATION = b"data/dae05.ws\0"


class Ending(Scenes, Exit):
    """Use one field and one in-memory cartridge per language and script version."""

    frame = None

    def replay_ending(self, root, table, language, edited):
        self.root, self.table = root, table
        self.languages, self.edited = (language,), edited
        self.cases = self.pages = self.ticks = 0
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.cpu.mem_map(0x02FFF000, 0x1000)
        self.prepare()
        self.prepare_events()
        self.store(self.branches.region, 2)  # BYYP, including with Japanese and Korean text.
        self.story_requests("pit01", False)
        expect("last scene", (self.cases, self.pages, self.ticks), (1, 3, 371 if edited else 430))

    def check_entries(self, stem, script, rows):
        self.layers = stem, script, rows
        self.check_scenes(stem, script, rows, [6])

    def post_duel(self):
        # Keep the VM's selector and signal. The field dispatcher will use both.
        self.suspend()

    def play_scene(self, index, lang, flags, tests, requests, resumes):
        layer = self.load_layers(*self.layers, (0x709C, 0x70A4, 0x70C7), 24)
        self.call("func_ov031_02166b24")
        self.prepare_scene()
        storage = {self.word(self.scene + 4), self.step}
        self.maps.baseline.update((*self.managers, *storage))
        self.maps.script_count += 3  # Two managers and the step use the overlay allocator.
        self.maps.check_live([layer])
        before = self.maps.baseline.copy()
        super().play_scene(index, lang, flags, tests, requests, resumes)
        fonts = self.maps.baseline - before
        expect("caption sheets", len(fonts), 0 if self.edited or lang == "k" else 2)
        self.observe_exit()
        self.retained = (self.maps.blocks - self.survivors) | storage | fonts
        scripts = list(self.words(self.state, 0x6B4, 0x6B0))
        expect("pit01 message table", self.word(self.state + 0x6B8), 0)
        self.finish_field(11, layer, 0x929E, scripts)
        expect("mode 11 caller", self.request_calls, [self.addr[DISPATCH] + 0x188])
        expect("transition group frees", self.transition(11, menu=False, fonts=fonts), 7 + len(fonts))

        # The outer script reader still checks the original pair after its isolated scene.
        old = self.HEAP
        self.HEAP = self.word(self.overlay + 0x2C)
        try:
            self.credits(lang)
        finally:
            self.frame = None
            self.HEAP = old
            for site in (self.local, self.overlay + 0x2C, self.addr["gOverlayContext"]):
                self.store(site, old)

    def observe_exit(self):
        super().observe_exit()
        self.request_calls = []

        def observe(cpu, pc, size, name):
            self.request_calls.append(cpu.reg_read(UC_ARM_REG_LR))

        self.hook("Overlay_RequestTransition", observe)

    def boundary(self, cpu, pc, size, name):
        if name == "func_02036d28":
            module = f"ov{cpu.reg_read(ARGS[0]):03}"
            start, length, bss = self.table[module][1:4]
            image = (self.root / f"build/arm9_{module}.bin").read_bytes()
            expect(module + " length", len(image), length)
            cpu.mem_write(start, image + bytes(bss))
            cpu.ctl_remove_cache(start, start + length + bss)
        super().boundary(cpu, pc, size, name)

    def intercept(self, cpu, pc, size, name):
        # The card and text loaders also use File_ReadPart. Check the resolved
        # paths at their common lookup and keep the PAC index and File_Load live.
        if self.frame is not None:
            if name.startswith("File_"):
                return
            if name == "RomFile_Lookup":
                path = cpu.reg_read(ARGS[0])
                self.path = bytes(cpu.mem_read(path, 96)).split(b"\0")[0].decode("ascii")
                self.paths.append((self.frame, self.path))
                folder, entry = self.path.lstrip("/").split("/")
                self.blob = self.archives.members[self.folders[folder.lower()]][entry.lower()]
                return
        super().intercept(cpu, pc, size, name)

    def driver(self, cpu, pc, size, name):
        if name == "func_02034df4":
            expect("credits music request", tuple(cpu.reg_read(reg) for reg in ARGS), (42, 1, 0, NONE))
        self.init.append((self.frame, name))
        cpu.reg_write(ARGS[0], 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def check_graphics(self, name, page=None):
        """Check both BG3 uploads and the alternating sub BG2 pages during the scroll."""
        main = page is None
        bg2 = not main and page >= 9 and page % 2 == 1
        tiles = 0x06010000 if main else (0x06200000 if bg2 else 0x06210000)
        screen = 0x06004000 if main else (0x0620D000 if bg2 else 0x0620F000)
        colors = 0x06886000 if main else (0x0689C000 if bg2 else 0x0689E000)
        members = self.archives.members["RPG2D"]
        palette, graphics, raw = (lz.decompress(members[f"{name.lower()}.lz{ext}"])
                                  for ext in ("nclr", "ncgr", "nscr"))
        pixels = graphics[ncgr.DATA_START:ncgr.DATA_START + ncgr.layout(graphics).byte_count]
        cells = raw[nscr.START:]
        start = nclr.color_offsets(palette)[0, 0]
        expect(name + " palette", self.cpu.mem_read(colors, 512) == palette[start:start + 512], True)
        expect(name + " tiles", self.cpu.mem_read(tiles, len(pixels)) == pixels, True)
        expect(name + " map", self.cpu.mem_read(screen, len(cells)) == cells, True)

    def check_pulse(self, tick):
        expect("notice VBlank", self.word(self.addr["gGameState"] + 4), self.addr[PULSE])
        self.call(PULSE)
        phase = tick % 64
        weight = min(phase, 64 - phase)
        rgb = (0, 6, 10)  # 0x28C0
        color = sum((v + ((31 - v) // 2) * weight // 32) << (5 * i) for i, v in enumerate(rgb))
        expect("pulsing text color", self.word(0x05000424) & 0xFFFF, color)
        expect("VBlank counter", self.word(self.addr["data_ov031_021cb9e0"] + 0x11C), tick)

    def credits(self, lang):
        cpu, addr = self.cpu, self.addr
        self.folders = {name.lower(): name for name in self.archives.members}
        self.init, self.paths = [], []
        self.info = addr["data_ov031_021cb80c"]
        cpu.mem_map(0x06800000, 0xA0000)
        cpu.mem_map(0x027E0000, 0x4000)
        cpu.mem_write(0x04000130, b"\xff\x03")
        cpu.mem_write(0x02FFFFA8, b"\x00\x2c")
        drivers = ("NNS_G3dInit", "func_ov031_0215f3b8", "func_02034df4")
        for name in drivers:
            self.hook(name, self.driver)
        self.commits, self.messages = [], []

        def observe(cpu, pc, size, name):
            if name == "Save_CommitStory":
                self.commits.append((self.frame, cpu.reg_read(UC_ARM_REG_LR)))
            elif self.frame == PANEL:
                self.messages.append(cpu.reg_read(ARGS[0]))

        self.hook("Save_CommitStory", observe)
        self.hook("GameText_Get", observe)
        expect("profile language", self.word(self.branches.settings) >> 8 & 7, LANGUAGES.index(lang))
        with ExitStack() as hooks:
            save = StorySave(self, hooks, cartridge_only=True)
            self.store(addr["gSaveLockId"], LOCK)
            self.call("Save_ResetDirectory", thumb=True)
            before = save.backup.copy()
            self.run_frames(save)
            expect("initialization and sound", self.init, [(0, name) for name in drivers])
            expect("stop requests", self.audio, [("stop", 0x08F00001, 368), ("stop", 0x08F00000, 368)])
            expect("saving message", self.messages, [46])
            expect("single story commit", self.commits, [(COMMIT, addr["func_ov031_0217dd48"] + 0x5D0)])
            expect("title request site", self.request_calls[1:], [addr[CREDITS] + 0xA0])
            expect("title request", self.words(self.overlay, 0, 4, 0x20, 0x24), (31, 28, 1, addr[TITLE]))
            save.check_io("ending")
            save.check_commit(0, 0, before)
            story = bytes(cpu.mem_read(save.story, STORY_SIZE))
            cpu.mem_write(save.story, bytes(STORY_SIZE))
            save.load_copy(1, 0, False, language=LANGUAGES.index(lang))
            expect("restored story", bytes(cpu.mem_read(save.story, STORY_SIZE)) == story, True)
            expect("next script", story[4:36], DESTINATION.ljust(32, b"\xa5"))
            self.variables({0x2960: 1, GATE: 1, 13: 51, 0x2711: 0, 0x2730: 0})
            self.events((296, 318))
            self.check_paths(lang)

    def run_frames(self, save):
        # The first eight pages fade individually. The remaining pages scroll
        # on alternating layers at one pixel per three updates.
        self.uploads = {0: [("end_title_logo_EN", None)], 9260: [("end_KDE_logo_EN", None)]}
        for page in range(19):
            tick = page * 328 if page <= 8 else 2688 + (page - 8) * 576
            self.uploads.setdefault(tick, []).append((f"staffroll_bg{page:02}_EN", page))
        # Just after loading a page, R5 points at its three file buffers.
        retained = set()

        def page_buffers(cpu, pc, size, data):
            if self.word(self.info + 0x1C) in (9, 11, 13, 15, 17):
                retained.update(self.words(cpu.reg_read(UC_ARM_REG_R5), 0, 4, 8))

        loaded = self.addr["func_ov031_021684fc"] + 0x148
        self.cpu.hook_add(UC_HOOK_CODE, page_buffers, begin=loaded, end=loaded)
        for frame in range(CLEANUP + 2):
            self.frame = frame
            expect("installed callback", self.word(self.addr["gGameState"]), self.addr[CREDITS])
            expect("credits tick", self.call(CREDITS, limit=12000000), 0)
            expect("credits stage", self.word(self.stage), 1 if frame < CLEANUP else 2 + frame - CLEANUP)
            expect("title pending", self.word(self.overlay + 0x20), int(frame > CLEANUP))
            if frame == 0:
                step = self.word(self.info + 0x14)
                managers = self.words(self.addr["data_ov031_021982f0"], 4, 0)
                expect("credits allocations", [self.word(p - 12) for p in (*managers, step)], [1600, 1600, 12])
                self.maps.check_heap({*managers, step})
                expect("initial timings", self.words(self.info, 8, 12), (205, 4))
                expect("initial offsets", self.words(self.info, 0, 0x18), (-192 & NONE,) * 2)
                expect("blank screens", self.words(0x0400006C, 0, 0x1000), (0x8010, 0x8010))
            for name, number in self.uploads.get(frame, ()):
                self.check_graphics(name, number)
            page = 18
            if frame < 2688:
                page, elapsed = divmod(frame, 328)
                state = (elapsed, 2) if elapsed < 64 else (elapsed - 64, 3)
            elif frame < 9024:
                page = min(18, 8 + (frame - 2688) // 576)
                state = (frame - 2688, 4)
            elif frame < 9260:
                state = (frame - 9024, 5)
            elif frame < 9564:
                state = (frame - 9260, 6)
            elif frame < PANEL:
                state = (frame - 9564, 9)
            else:
                self.check_pulse(frame - PANEL + 1)
                state = (min(120, max(0, frame - COMMIT + 1)) if frame < CLEANUP else 0, 8)
                offset = max(0, 120 - (frame - PANEL) * 4, (min(CLEANUP, frame) - COMMIT - 119) * 4)
                expect("save panel", self.word(self.info + 0x10), offset)
            expect("credits page", self.word(self.info + 0x1C), page)
            expect("credits timer and step", self.words(step, 0, 4), state)
            if frame in (PANEL - 1, PANEL, COMMIT - 1, COMMIT):
                path = b"data/pit01.ws\0" if frame < PANEL else DESTINATION
                expect("script at save", self.cpu.mem_read(save.story + 4, 32), path.ljust(32, b"\xa5"))
                expect("commit timing", len(save.transfers), 4 if frame == COMMIT else 0)
        expect("manager releases", self.releases[-2:], list(managers))
        expect("odd page buffers", len(retained), 15)
        self.maps.check_heap({step, *retained})

    def check_paths(self, lang):
        expected = [(frame, f"/RPG2D/{name}.LZ{ext}") for frame in sorted(self.uploads)
                    for name, _ in self.uploads[frame] for ext in ("NCLR", "NCGR", "NSCR") for _ in range(2)]
        cards = ["bin2/CARD_Prop.bin", "bin2/CARD_IntID.bin", "card/CARD_5bg24x32_idx.bin"]
        cards += [f"bin2/{name}_{lang}.bin" for name in (
            "CARD_Indx", "CARD_Name", "CARD_Sort", "DLG_Indx", "DLG_Text", "GAME_Indx", "GAME_Text",
        )]
        expected.append((PANEL, "/common/MojiWaku.LZ5bg"))
        expected.extend((PANEL, name) for name in cards)
        expected.extend((COMMIT, name) for name in cards)
        expected.extend((CLEANUP + 1, name) for name in cards[:2])
        font = {"j": "font/fw_r1212a.bin", "k": "lcfont/LC_KOR12.bin"}.get(lang, "font/fw_r1212l.bin")
        font_reads = [(i, p) for i, p in self.paths if p.startswith(("lcfont/", "font/"))]
        expect("notice font", set(font_reads), {(PANEL, font)})
        expect("resolved files", [row for row in self.paths if row[1] != font], expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--all-languages", action="store_true", help="run all seven languages instead of English")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    changed = edit_pit01(files)
    languages = LANGUAGES if args.all_languages else ("e",)
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        for lang in languages:
            for edited, source in ((False, files), (True, changed)):
                replay = Ending(root, source, extra_archives=("Common", "font"))
                replay.replay_ending(root, table, lang, edited)
        print(f"{root} OK ({''.join(languages)}): original and edited pit01, 430/371 waits, "
              f"{2 * len(languages)} exits, 19 pages and 2 logos each, dae05 save, reload and title request")


if __name__ == "__main__":
    main()
