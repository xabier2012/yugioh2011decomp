"""Run a story choice from the menu command to the script result store."""

import struct
from collections import deque
from contextlib import ExitStack

from check_display_cells import ARGS, expect
from check_rpg_paths import RETURN, STACK
from check_shift import check
from check_story_dialogue import message
from check_story_save import StorySave
from check_story_text import caption_bitmap, draw_caption_glyph
from message_text import LANGUAGES
from rpg_text import caption_glyph
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

TILES = 0x06000400
SIZE = 30 * 12 * 32
RESUME = "func_ov031_02162bcc"
# Distinct source entries reveal which three-row strip the menu chose for each option.
MAPS = struct.pack("<2048H", *range(2048))


class MenuSave(StorySave):
    """Use the game heap for the menu and the isolated directory buffers for saves."""

    menu_active = False

    def intercept(self, cpu, pc, size, name):
        if self.menu_active and name in ("Heap_Alloc", "Heap_Free"):
            return
        super().intercept(cpu, pc, size, name)


def choice_pixels(story, labels, language):
    # The menu centers pairs of bytes. The caption painter uses 32 columns instead of 30.
    page = bytearray(32 * 12 * 32)
    lang = {"j": 0, "k": 6}.get(language, 1)
    for row, text in enumerate(labels):
        x = 124 - len(text) // 2 * 6
        if x < 0:
            raise ValueError(f"{language} menu row {row} does not fit on one line")
        offset = 0
        while offset < len(text):
            glyph, width = caption_glyph(text, offset, lang)
            if glyph == b" ":
                # 0x02006394 skips the glyph lookup, including in the Korean reader.
                x += 6
                offset += 1
                continue
            bitmap = caption_bitmap(story.caption_fonts, language, glyph)
            draw_caption_glyph(page, bitmap, x, 2 + 16 * row, 15)
            offset += width
            x += 12 if lang == 6 or width == 2 else 6
    return b"".join(page[pos:pos + 30 * 32] for pos in range(0, len(page), 32 * 32))


def play_choice(story, language, answer, *, call, entries, flags, start=None, argument=0,
                save=None, from_frame=False, sprites=None, initial=0):
    """Continue at dispatch return or enter an action with start and argument."""
    b = story.branches
    cpu, addr, word = story.cpu, story.addr, story.word
    state = story.state
    menu = state + 0x540
    check("menu address", addr["data_ov031_021bd064"], menu)
    keys = addr["data_ov028_0215b928"]
    touch = addr["gStoryTouch"]
    frame = addr["func_ov031_0216bd60"]
    lang = LANGUAGES.index(language)
    calls, sounds = deque(), []
    labels = []
    for index in (0, *entries):
        text, reads = message(story.archives, language, index)
        calls.extend(reads)
        labels.append(text)

    def boundary(uc, pc, size, name):
        if name == "File_CopyPart":
            path, blob, offset, length = calls.popleft()
            a, dest, pos, count = (uc.reg_read(reg) for reg in ARGS)
            story.expect(UC_ARM_REG_R0, uc.reg_read(UC_ARM_REG_SP), path)
            expect("menu lookup", (dest, pos, count), (addr["data_ov031_021ca054"], offset, length))
            story.requests.append(("File_Load", path, blob, a))
            return  # Keep the whole-file load and range copy.
        if name == "func_ov031_02167008" and sprites is not None:
            sprites.load()
            return
        if name == "Story_PlayCue":
            sounds.append(uc.reg_read(UC_ARM_REG_R0))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def tick(phase, cursor, *, mask=0, tap=None, closing=0, done=False):
        cpu.mem_write(keys, struct.pack("<H", mask))
        x, y = tap or (0, 0)
        cpu.mem_write(touch, struct.pack("<HH", x, y))
        cpu.mem_write(touch + 0x1C, bytes([2 if tap else 0]))
        for reg, value in ((UC_ARM_REG_R4, state), (UC_ARM_REG_R5, 0), (UC_ARM_REG_R6, 1)):
            cpu.reg_write(reg, value)
        # Run the map's state dispatch, input, and the menu draw in that order.
        story.until(frame + 0x164, frame + 0x334, limit=2000000)
        check("menu stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        if sprites is not None:
            sprites.frame(phase, cursor)
        expect("menu phase, cursor and action", (word(menu), word(state + 0x69C), word(menu + 0x20)),
               (phase, cursor, closing))
        expect("paused script", (word(b.vm + 0x14), word(b.vm + 0x48) & 0xFFFF, word(b.data)), (2, 0x1C77, 0))
        check("map state", word(state + 0xC8), 1 if done else 2)
        expect("result stores", b.results, [(b.data + 0x104, 4, answer)] if done else [])

    def highlight(cursor):
        for row in range(2):
            for base, source, dest in (
                (0x06003800, 4 if cursor == row else 8, 10 + row * 4),
                (0x06003000, 8 + row * 4, 14 + row * 4),
            ):
                pos = base - 0x06003000 + source * 64
                actual = cpu.mem_read(base + dest * 64, 3 * 64)
                expect("option map strip", actual == MAPS[pos:pos + 3 * 64], True)

    def controls():
        for _ in range(10):
            tick(3, initial, mask=1)
        for phase in (5, 6, 4):
            tick(phase, initial, mask=2)
        pixels = cpu.mem_read(TILES, SIZE)
        want = choice_pixels(story, labels[1:], language)
        if pixels != want:
            pos = next(i for i, (a, b) in enumerate(zip(pixels, want, strict=True)) if a != b)
            raise SystemExit(f"{language} menu pixels at byte {pos}: got {pixels[pos]}, expected {want[pos]}")
        if sprites is not None:
            for _ in range(sprites.period + 1):
                tick(4, initial)
        for point in ((15, 80), (241, 136), (16, 79), (240, 105), (16, 111), (240, 137)):
            tick(4, initial, tap=point)
        highlight(initial)
        expect("no sound outside options", sounds, [])
        if initial == 0:
            tick(4, 1, mask=0x40)  # Up wraps to the last row.
            highlight(1)
            tick(4, 0, mask=0x80)
            highlight(0)
            expect("wrap sounds", sounds, [0x49, 0x49])
            sounds.clear()
        elif answer == 0:
            tick(4, 0, mask=0x40)
            highlight(0)
            tick(4, 0)
        if answer == 1 and initial == 0:
            tick(4, 1, tap=(16, 112))
            highlight(1)
            tick(4, 1)
        expect("unchanged text", cpu.mem_read(TILES, SIZE) == pixels, True)
        if answer == 10:
            tick(9, 10, mask=2, closing=3)
            tick(10, 10, closing=3)
            tick(8, 10, closing=2)
            expect("cancel sound", sounds, [0x4E])
        else:
            if answer == 1 and initial == 0:
                tick(7, 1, tap=(240, 136), closing=2)
            else:
                tick(7, answer, mask=1, closing=2)
            tick(2, answer, closing=2)
            expect("confirm sound", sounds, [0x49, 0x4A] if answer != initial else [0x4A])
        tick(8, answer, closing=2, done=True)
        expect("closed menu", any(cpu.mem_read(TILES, SIZE)), False)

    with ExitStack() as hooks:
        if save is not None:
            save.menu_active = True
            hooks.callback(setattr, save, "menu_active", False)
        for site, count in ((keys, 2), (touch, 32), (addr["gTextState"], 44), (b.settings, 4)):
            hooks.callback(cpu.mem_write, site, bytes(cpu.mem_read(site, count)))
        for name in ("File_CopyPart", "func_ov031_02167008", "Story_PlayCue"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, boundary, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        # Use the same inactive actor as the caption replay. Only the cursor replay runs the sprite loader.
        cpu.mem_write(state + 0x18, struct.pack("<I", story.HEAP + story.HEAP_SIZE))
        cpu.mem_write(b.settings, struct.pack("<I", (word(b.settings) & ~0x700) | lang << 8))
        b.expect(call, 0x886, 0, *entries, *([0xFFFFFFFF] * 3), flags, start=start, argument=argument)
        # Menu setup uses the same stack as the interpreter suspended inside 0x886.
        context = cpu.context_save()
        sp = cpu.reg_read(UC_ARM_REG_SP)
        stack = bytes(cpu.mem_read(sp, STACK - sp))
        story.call("Font_SetLanguage", lang, thumb=True)
        cpu.mem_write(0x06003000, MAPS)
        story.call("func_ov031_02176250", menu, limit=500000)
        baseline = story.maps.heap_blocks()
        cpu.mem_write(sp, stack)
        cpu.context_restore(context)
        cpu.mem_write(b.data + 0x104, bytes([0xFF]) * 4)
        b.finish(limit=4000000)
        # After a caption, return to the field loop join at 0x0216C078.
        story.until(b.returned, frame + 0x318 if from_frame else RETURN)
        check("menu entry stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        story.maps.check_heap(baseline)
        if calls or story.requests or story.pending_lookup:
            raise SystemExit("unfinished menu reads")
        for i, label in enumerate([*labels, b"", b"", b""]):
            address = word(menu + 4 + 4 * i)
            expect("localized menu text", cpu.mem_read(address, len(label) + 1), label + b"\0")
        # The two observed script flags select different values at 0x02177030 and 0x02177044.
        mode = {16: 1, 32: 2}[flags]
        expect("menu layout", (word(state + 0x698), word(state + 0x6A0), word(menu + 0x24)), (2, 80, mode))
        controls()
        check("menu result", word(b.data + 0x104), answer)
    cpu.reg_write(UC_ARM_REG_LR, RETURN)
