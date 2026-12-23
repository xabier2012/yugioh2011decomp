"""Replay the single-page dae05 caption from the map's state switch to the next wait."""

import struct

import lcfont
import lz
import pac
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

SUB_BG = 0x06200000
PAGE_BYTES = 32 * 24 * 32
LATIN = "lc_latin12.lzbin"
JAPANESE = "lc12.lzbin"
KOREAN = "lc_kor12.bin"


def load_caption_fonts(story, files):
    """Place decoded height-12 sheets between the story heap and the replay stack."""
    members = dict(pac.parse_pac(files[lcfont.ARCHIVE]))
    base = story.addr["data_020b2590"]
    sheets = {}
    for name, offset, site in (
        (LATIN, 0x34, 0x02390000), (JAPANESE, 0x38, 0x023A0000), (KOREAN, 0x50, 0x023D0000),
    ):
        data = members[name]
        if name.endswith(".lzbin"):
            data = lz.decompress(data)
        lcfont.layout(name, data)
        story.cpu.mem_write(site, data)
        story.cpu.mem_write(base + offset, struct.pack("<I", site))
        sheets[name] = data
    return sheets


def caption_bitmap(sheets, lang, glyph):
    """Read the expected row bits from the ROM, independently of the linked renderer."""
    code = int.from_bytes(glyph, "big")
    name = LATIN if len(glyph) == 1 else KOREAN if lang == "k" else JAPANESE
    slot, _, _ = lcfont.locate(name, code, alternate=name == KOREAN)
    stride = lcfont.FONTS[name].row_bytes * 12
    data = sheets[name][slot * stride:(slot + 1) * stride]
    if name == KOREAN and code == 0xA1A4:
        # The Korean reader shifts the middle dot before blitting.
        return b"".join(((row << 4) & 0xFFFF).to_bytes(2, "big") for row, in struct.iter_unpack(">H", data))
    return data


def draw_caption_glyph(page, bitmap, x, y, color):
    """Paint the shadow first, then the foreground, in tiled 4bpp order."""
    width = len(bitmap) // 12
    for delta, palette in ((1, 8), (0, color)):
        for index, bits in enumerate(bitmap):
            row, lane = divmod(index, width)
            py = y + row + delta
            # The blitter multiplies a packed row by the full color value.
            # Nonzero nibbles replace pixels. Zero leaves the shadow visible.
            mask = sum(1 << (4 * bit) for bit in range(8) if bits & (0x80 >> bit))
            packed = mask * palette
            for bit in range(8):
                ink = (packed >> (bit * 4)) & 15
                if not ink:
                    continue
                px = x + lane * 8 + bit + delta
                tile = py // 8 * 32 + px // 8
                offset = tile * 32 + py % 8 * 4 + px % 8 // 2
                shift = (px & 1) * 4
                page[offset] = (page[offset] & ~(15 << shift)) | (ink << shift)


def check_page(cpu, expected, lang, pos):
    actual = cpu.mem_read(SUB_BG, len(expected))
    if actual != expected:
        offset = next(i for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
        check(f"caption {lang} at byte {pos}, sub BG offset {offset:#x}", actual[offset], expected[offset])


def caption_steps(lang, text):
    """Predict bytes consumed, cursor and glyph per update for system message 451."""
    pos = column = line = 0
    color = 15
    while True:
        while text.startswith(b"\\co", pos) and pos + 5 <= len(text) and text[pos + 3:pos + 5].isdigit():
            color = int(text[pos + 3:pos + 5])
            pos += 5
        if pos == len(text):
            yield pos + 1, column, line, color, None
            return
        byte = text[pos]
        if text.startswith(b"\\n", pos) or byte == 10:
            pos += 1 if byte == 10 else 2
            column = 40
            glyph = None
        elif byte in b"\\@\r":
            raise ValueError(f"unsupported dae05 caption control at {pos:#x} in {lang}")
        else:
            width = 2 if lang in ("j", "k") and byte >= 128 else 1
            glyph = text[pos:pos + width]
            if len(glyph) != width:
                raise ValueError(f"truncated dae05 caption glyph at {pos:#x} in {lang}")
            pos += width
            if lang == "k" and width == 1 and (glyph.isalnum() or glyph == b"-"):
                # The Korean path uses the Shift-JIS full-width Latin repertoire.
                glyph = chr(byte + 0xFEE0).encode("cp932")
            elif lang not in ("j", "k"):
                glyph = {0xB7: b"\x95", 0xBC: b"\x8c", 0xBD: b"\x9c"}.get(byte, glyph)
            column += len(glyph)
        if column >= 40:
            column = 0
            line += 1
            if line > 2:
                raise ValueError("dae05 caption replay requires a single page")
        yield pos, column, line, color, glyph


def play_caption(branch, lang, text):
    """Execute states 14 and 1, skipping the unrelated world update and frame tail."""
    story, cpu = branch.story, branch.cpu
    addr, word = story.addr, story.word
    state = story.state
    box = state + 0x3DC
    body = addr["data_ov031_021c9cac"]
    frame = addr["func_ov031_0216bd60"]
    keys = addr["data_ov028_0215b928"]
    font = addr["data_020b2474"]
    scratch = addr["data_ov031_021874bc"]
    game = addr["gGameState"]
    profile = addr["gSaveProfile"] + 4
    actor = story.HEAP + story.HEAP_SIZE
    # The outer case already saves the heap, overlay BSS and game state.
    saved = [(site, bytes(cpu.mem_read(site, count))) for site, count in (
        (keys, 2), (profile, 4), (actor + 0x5B, 1), (font - 8, 0x28),
        (scratch + 8, 3), (addr["data_ov031_021868b0"] + 0x10, 8),
        (0x04001000, 4), (0x04001050, 4), (SUB_BG, PAGE_BYTES + 4),
    )]
    draws, events, commands, hooks = [], [], [], []
    glyph_buffer = word(scratch + 4)
    check("caption glyph buffer", glyph_buffer, scratch + 8)
    button = 1 if branch.waits % 2 else 2
    ticks, elapsed = word(game + 0x38), word(profile)
    ips, results = branch.ips, branch.results
    branch.ips, branch.results = [], []

    def dispatch(uc, pc, size, user):
        command, ip = story.command(branch.label, branch.script.code, branch.vm, branch.data)
        commands.append((command, ip, word(branch.data + 4)))

    def boundary(uc, pc, size, name):
        if name == "func_02006274":
            check("caption font", uc.reg_read(UC_ARM_REG_R0), box + 0xA4)
            check("caption string", uc.reg_read(UC_ARM_REG_R1), glyph_buffer)
            check("caption destination", uc.reg_read(UC_ARM_REG_R2), SUB_BG)
            check("caption font mode", word(font), 1)
            y, height, lookup = struct.unpack("<III", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 12))
            check("caption height", height, 12)
            check("caption glyph lookup", lookup, addr["func_02003fc0"] | 1)
            glyph = bytes(uc.mem_read(glyph_buffer, 3)).partition(b"\0")[0]
            draws.append((glyph, uc.reg_read(UC_ARM_REG_R3), y, word(font - 8), word(box + 0xE4)))
            return
        else:
            if name == "func_ov031_0217796c":
                check("caption confirmation sound", uc.reg_read(UC_ARM_REG_R0), 0x105)
            events.append(name)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def update(mask, mode, next_state=14):
        cpu.mem_write(keys, struct.pack("<H", mask))
        for reg, value in ((UC_ARM_REG_R4, state), (UC_ARM_REG_R5, 0), (UC_ARM_REG_R6, 1)):
            cpu.reg_write(reg, value)
        story.until(frame + 0x164, frame + 0x318)
        check("caption stack", cpu.reg_read(UC_ARM_REG_SP), branch.maps.stack)
        check("caption mode", word(box), mode)
        check("caption map state", word(state + 0xC8), next_state)
        check("caption VM", word(branch.vm + 0x14), 2)
        check("caption command", word(branch.data), 0)
        if next_state != 5:
            check("caption paused IP", word(branch.vm + 0x48) & 0xFFFF, 0x1AF0)
            if branch.ips or branch.results:
                raise SystemExit("VM advanced before the caption returned")
        if next_state == 14 and events:
            raise SystemExit(f"premature caption events {events}")

    try:
        hooks.append(cpu.hook_add(UC_HOOK_CODE, dispatch, begin=branch.dispatch, end=branch.dispatch))
        confirm = ["func_ov031_0217796c", "Sound_Update", "OS_WaitVBlankIntr"]
        for name in ["func_02006274", *confirm]:
            pc = addr[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, boundary, name, begin=pc, end=pc))
        cpu.mem_write(state + 0x18, struct.pack("<I", actor))
        story.call("TextPage_Init", box + 0xA4, 32, 24, thumb=True)
        check("caption width in tiles", word(box + 0xA4), 32)
        check("caption height in tiles", word(box + 0xAC), 24)
        page = bytearray(PAGE_BYTES) + b"\xA5" * 4
        cpu.mem_write(SUB_BG, bytes(page))
        cpu.mem_write(game + 0x28, struct.pack("<I", 3))
        check("caption language", word(box + 0xFC), {"j": 0, "k": 6}.get(lang, 1))
        x, y = 8, 137
        for pos, column, line, color, glyph in caption_steps(lang, text):
            update(0, 2 if pos > len(text) else 3)
            check("caption pointer", word(box + 0x14), body + pos)
            check("caption column", word(box + 0x18), column)
            check("caption line", word(box + 0x1C), line)
            check("caption color", word(box + 0x20), color)
            expected = [(glyph, x + d, y + d, d, 0x80000 | color) for d in (1, 0)] if glyph else []
            if draws != expected:
                raise SystemExit(f"caption {lang} at byte {pos}: draws {draws}, expected {expected}")
            if glyph and glyph != b" ":
                bitmap = caption_bitmap(story.caption_fonts, lang, glyph)
                draw_caption_glyph(page, bitmap, x, y, color)
            check_page(cpu, page, lang, pos)
            draws.clear()
            x, y = 8 + 6 * column, 137 + 16 * line
        update(0, 2)
        check_page(cpu, page, lang, pos)
        update(4, 2)
        check("caption sub BG1", word(0x04001000) & 0x200, 0x200)
        check("caption blend", word(0x04001050), 0x031F1846)
        check_page(cpu, page, lang, pos)
        # Make every byte observable in the confirmation clear, including blank tiles.
        cpu.mem_write(SUB_BG, b"\xA5" * PAGE_BYTES)
        update(button, 6, 1)
        if events != confirm or draws:
            raise SystemExit(f"unexpected caption confirmation {events}, {draws}")
        if cpu.mem_read(SUB_BG, len(page)) != bytes(PAGE_BYTES) + b"\xA5" * 4:
            raise SystemExit("caption clear range mismatch")
        check("caption callback", word(game + 0x38), ticks + 1)
        check("caption elapsed time", word(profile), elapsed + 3)
        check("caption frame delta", word(game + 0x2C), 2)
        check("caption pending frames", word(game + 0x28), 0)
        update(0, 6, 5)
        if commands != [(0x888, 0x1D36, 0), (0xA01, 0x1F48, 90)] or branch.results:
            raise SystemExit(f"unexpected caption continuation {commands}, results {branch.results}")
        calls = set(zip(branch.ips, branch.ips[1:]))
        if 0x9A42 not in branch.ips or not {(0x9A47, 0x1D27), (0x9A4D, 0x1F39)} <= calls:
            raise SystemExit("caption did not return to dae05 and call the second wait")
        check("second wait IP", word(branch.vm + 0x48) & 0xFFFF, 0x1F48)
        branch.maps.check_wait(branch.vm, 90)
        if story.trace:
            pixels = sum(bool(b & 15) + bool(b >> 4) for b in page[:PAGE_BYTES])
            print(f"{branch.label} caption {lang}: {pixels} nonzero pixels, button {button}, "
                  f"resumed at 0x9a42, waited 90 ticks")
    finally:
        branch.ips, branch.results = ips, results
        for hook in hooks:
            cpu.hook_del(hook)
        for site, data in saved:
            cpu.mem_write(site, data)
