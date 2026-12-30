"""Replay story captions from the map's state switch to the next script command."""

import struct

import lcfont
import lz
from check_shift import check
from message_text import LANGUAGES
from rpg_text import BUFFER_SIZE, caption_number, caption_speed, caption_updates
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
TEXT_START = 17 * 32 * 32
LATIN = "lc_latin12.lzbin"
JAPANESE = "lc12.lzbin"
KOREAN = "lc_kor12.bin"


def load_caption_fonts(story):
    """Place decoded height-12 sheets between the story heap and the replay stack."""
    members = story.archives.members["LCFont"]
    base = story.addr["gFontSheets"]
    sheets = {}
    for name, offset, site in (
        (LATIN, 0x38, 0x02390000), (JAPANESE, 0x3C, 0x023A0000), (KOREAN, 0x54, 0x023D0000),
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
    name = KOREAN if lang == "k" else LATIN if len(glyph) == 1 else JAPANESE
    if name == KOREAN and 0x20 <= code < 0x7E:
        # 0x02004870 adds 32 for ASCII punctuation in the wide sheet.
        slot = code + 32
    else:
        if name == KOREAN and code == 0x7E:
            code = 0x8160
        slot, _, _ = lcfont.locate(name, code, alternate=name == KOREAN)
    stride = lcfont.FONTS[name].row_bytes * 12
    data = sheets[name][slot * stride:(slot + 1) * stride]
    if name == KOREAN and code in (0x22, 0x2C, 0x2E, 0xA1A4):
        # 0x02002F80 supplies these shifts for 12-pixel punctuation.
        shift = 5 if code == 0x2E else 4
        return b"".join(((row << shift) & 0xFFFF).to_bytes(2, "big") for row, in struct.iter_unpack(">H", data))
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
                if not (0 <= px < 256 and 0 <= py < 192):
                    raise SystemExit(f"caption pixel outside the page at {px}, {py}")
                tile = py // 8 * 32 + px // 8
                offset = tile * 32 + py % 8 * 4 + px % 8 // 2
                shift = (px & 1) * 4
                page[offset] = (page[offset] & ~(15 << shift)) | (ink << shift)


def check_page(cpu, expected, lang, pos):
    actual = cpu.mem_read(SUB_BG, len(expected))
    if actual != expected:
        offset = next(i for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
        check(f"caption {lang} at byte {pos}, sub BG offset {offset:#x}", actual[offset], expected[offset])


def check_page_breaks(branch, lang, example, name_example):
    """Replay extra messages from the suspended 0x882 command without changing the PAC."""
    cpu = branch.cpu
    addr = branch.story.addr
    body = addr["data_ov031_021c9cac"]
    full = b"\\co03" + b"A" * (60 if lang == "k" else 120)
    samples = [
        (full, 1, 0),
        (full + b"D", 2, 0),
        (b"\\co03A\\nB\nC\\nD\\nE\nF\\n\\co07G", 3, 0),
    ]
    for bit in (0, 1):
        # The last glyph must come from the newly loaded font sheets.
        samples.append((b"@MA@FB@OC", 1, bit))
        if example is not None:
            samples.append((example, 1, bit))
        if lang == "e":
            samples.append((b"@MABCD@FWXYZ@O\\co03" + b"A" * 236, 2, bit))
            for text in (
                b"@MA\nD", b"@MA\r\nD", b"@M\nQ", b"@M@FA@OC", b"@M",
                b"@M\\co09A@FZ@O!", b"@JA@EB@0C",
            ):
                samples.append((text, 1, bit))
    saved = cpu.context_save()

    def replay(text, pages, bit, player):
        with branch.maps.saved_allocations():
            try:
                cpu.mem_write(body, text.ljust(BUFFER_SIZE, b"\0"))
                actual = play_caption(branch, lang, text, profile_bit=bit, player=player)
                check("caption page count", actual, pages)
            finally:
                cpu.context_restore(saved)

    for text, pages, bit in samples:
        replay(text, pages, bit, None)
    for bit, player in enumerate((("e", b"MAX"), ("j", b"X\x82\xa0"))):
        if name_example is not None:
            replay(name_example, 1, bit, player)
        replay(b"\\co03A\\Na0001\\Na0001Z", 1, bit, player)
        replay(b"@M\\Na0001@FX@O!", 1, bit, player)
    # A full page discards the tail of the name, including its font reset.
    replay(b"X" * (59 if lang == "k" else 118) + b"\\Na0001Y", 2, 0, ("e", b"MAX"))
    if lang == "k":
        replay(b'\\Na0001!?.:~,"', 1, 0, ("e", b"MAX"))


def request_caption_fonts(story, language, buffer):
    """Expect the existence probes and allocations for mask 0x80 in the font loader."""
    members = story.archives.members["LCFont"]
    paths = ["/LCFont/lc_latin12.LZbin", "/LCFont/LC12.LZbin"]
    if language == 6:
        paths[1] = "/LCFont/LC_KOR12.bin"
    for path in paths:
        if path.endswith("KOR12.bin"):
            # The Korean member exists only in the uncompressed form.
            story.requests.append(("RomFile_Exists", "/LCFont/LC_KOR12.LZbin", None, buffer))
        blob = members[path.rsplit("/", 1)[1].lower()]
        for name in ("RomFile_Exists", "File_Load"):
            story.requests.append((name, path, blob, buffer))


def check_caption_fonts(story, language):
    """Compare the live group 2 allocations with the independently decoded sheets."""
    if story.requests or story.pending_lookup:
        raise SystemExit("unfinished caption font requests")
    table = story.addr["gFontSheets"]
    offset, wide = (0x50, KOREAN) if language == 6 else (0x38, JAPANESE)
    for i, name in enumerate((LATIN, wide)):
        data = story.caption_fonts[name]
        ptr = story.word(table + offset + i * 4)
        if not story.HEAP <= ptr <= story.HEAP + story.HEAP_SIZE - len(data):
            raise SystemExit(f"missing caption font allocation for {name}")
        if story.cpu.mem_read(ptr, len(data)) != data:
            raise SystemExit(f"incorrect caption font pixels for {name}")


def printing_delays(interval, elapsed, speed):
    """Yield cursor delta, counter and interval for updates without a draw or page turn."""
    for counter in range(elapsed + 1, interval):
        yield 0, counter, interval
    # The speed command recurses with the old counter still live. If that
    # update cannot draw yet, the outer call resets the counter on return.
    if speed is not None and speed > max(interval, elapsed + 1) + 1:
        yield 5, 0, speed
        for counter in range(1, speed):
            yield 5, counter, speed


def play_caption(branch, lang, text, *, profile_bit, player=("e", b"MAX"), system=None, card=None,
                 number=None, continuation=None, capture=None, interval=None, expected_updates=None,
                 insert_cap=0, expected_branch=None, origin=(8, 136), b_advances=True, wait_cap=0, alias=None):
    """Execute states 14 and 1, skipping the unrelated world update and frame tail."""
    story, cpu = branch.story, branch.cpu
    addr, word = story.addr, story.word
    state = story.state
    box = state + 0x3DC
    body = addr["data_ov031_021c9cac"]
    expansion = addr["gCaptionNameText"]
    lookup = addr["gCaptionLookupText"]
    identity = addr["gSaveProfile"] + 0x0C
    frame = addr["func_ov031_0216bd60"]
    keys = addr["data_ov028_0215b928"]
    font = addr["gTextWideLatin"]
    scratch = addr["gCaptionGlyphBuffer"]
    game = addr["gGameState"]
    profile = addr["gSaveProfile"] + 4
    flag = addr["gSaveProfile"] + 0x54
    actor = story.HEAP + story.HEAP_SIZE
    # The outer case already saves the heap, overlay BSS and game state.
    saved = [(site, bytes(cpu.mem_read(site, count))) for site, count in (
        (addr["gFontSheets"], 0x60), (font - 8, 0x28),
        (keys, 2), (profile, 4), (flag, 4), (identity, 22), (actor + 0x5B, 1),
        (scratch + 8, 3), (addr["data_ov031_021868b0"] + 0x10, 8),
        (0x04001000, 4), (0x04001050, 4), (SUB_BG, PAGE_BYTES + 4),
    )]
    draws, events, commands, hooks = [], [], [], []
    controls, observed = [], []
    ticks_played = []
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
        if name == "TextPage_Render":
            check("caption font", uc.reg_read(UC_ARM_REG_R0), box + 0xA4)
            check("caption string", uc.reg_read(UC_ARM_REG_R1), glyph_buffer)
            check("caption destination", uc.reg_read(UC_ARM_REG_R2), SUB_BG)
            check("caption font mode", word(font), 1)
            y, height, lookup = struct.unpack("<III", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 12))
            check("caption height", height, 12)
            check("caption glyph lookup", lookup, addr["Font_DrawLC4bpp"] | 1)
            glyph = bytes(uc.mem_read(glyph_buffer, 3)).partition(b"\0")[0]
            draws.append((glyph, uc.reg_read(UC_ARM_REG_R3), y, word(font - 8), word(box + 0xE4)))
            return
        else:
            if name == "Story_PlayCue":
                if interval is not None and uc.reg_read(UC_ARM_REG_R0) == 0x104:
                    ticks_played.append(word(box + 0x14) - body)
                    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
                    return
                check("caption confirmation sound", uc.reg_read(UC_ARM_REG_R0), 0x105)
            events.append(name)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    returns = set()

    def tag_entry(uc, pc, size, user):
        # Both callers are ARM. Follow their BL return addresses even when a C edit moves them.
        lr = uc.reg_read(UC_ARM_REG_LR)
        if lr not in returns:
            returns.add(lr)
            name = "name tag" if uc.reg_read(UC_ARM_REG_R1) else "tag"
            hooks.append(uc.hook_add(UC_HOOK_CODE, control, name, begin=lr, end=lr))

    def control(uc, pc, size, name):
        language = word(box + 0xFC)
        if name == "loader":
            check("caption font mask", uc.reg_read(UC_ARM_REG_R0), 0x80)
            check("caption selected language", word(addr["gTextState"] + 0x24), language)
            request_caption_fonts(story, language, uc.reg_read(UC_ARM_REG_SP) - 0x38)
            return
        if name == "name tag":
            pos = word(box + 0x48) - expansion
            source = wrapped
        else:
            pos = word(box + 0x14) - body
            source = text
        if not 3 <= pos <= len(source) + 1 or source[pos - 3] != ord("@"):
            raise SystemExit(f"unexpected {name} return at byte {pos}")
        tag = source[pos - 2]
        byte = uc.reg_read(UC_ARM_REG_R0)
        observed.append((pos, tag, byte, word(box + 0x100), language))
        if tag in b"O0JE":
            check_caption_fonts(story, language)

    def cursor(pos, column, line, color):
        check("caption pointer", word(box + 0x14), body + pos)
        check("caption column", word(box + 0x18), column)
        check("caption line", word(box + 0x1C), line)
        check("caption color", word(box + 0x20), color)

    def run_frame(mask, stop):
        cpu.mem_write(keys, struct.pack("<H", mask))
        for reg, value in ((UC_ARM_REG_R4, state), (UC_ARM_REG_R5, 0), (UC_ARM_REG_R6, 1)):
            cpu.reg_write(reg, value)
        story.until(frame + 0x164, stop, limit=8000000 if controls else 500000)

    def update(mask, mode, next_state=14):
        run_frame(mask, frame + 0x318)
        check("caption stack", cpu.reg_read(UC_ARM_REG_SP), branch.maps.stack)
        check("caption mode", word(box), mode)
        check("caption map state", word(state + 0xC8), next_state)
        check("caption VM", word(branch.vm + 0x14), 2)
        check("caption command", word(branch.data), 0)
        if next_state != 5:
            check("caption paused IP", word(branch.vm + 0x48) & 0xFFFF, 0x1AF0)
            if branch.ips or branch.results or commands:
                raise SystemExit("VM advanced before the caption returned")
        if events and not (mask == 1 or (b_advances and mask == 2)):
            raise SystemExit(f"premature caption events {events}")

    try:
        appearance = (word(flag) & ~(1 << 20)) | profile_bit << 20
        cpu.mem_write(flag, struct.pack("<I", appearance))
        wrapped = b""
        if player is not None:
            name_lang, name = player
            check("test profile name length", len(name), 3)
            cpu.mem_write(identity, bytes([LANGUAGES.index(name_lang)]) + name + b"\0")
            if alias is not None:
                expansion = addr["sCaptionPlayerAlias"]
                player = ("e", alias)
                name_lang, name = player
            wrapped = (b"@J" if name_lang == "j" else b"@E") + name + b"@O"
        saved_identity = bytes(cpu.mem_read(identity, 22))
        hooks.append(cpu.hook_add(UC_HOOK_CODE, dispatch, begin=branch.dispatch, end=branch.dispatch))
        pc = addr["StoryCaption_ReadTag"]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, tag_entry, begin=pc, end=pc))
        pc = addr["Font_LoadPairs"]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, control, "loader", begin=pc, end=pc))
        confirm = ["Story_PlayCue", "Sound_Update", "OS_WaitVBlankIntr"]
        for name in ["TextPage_Render", *confirm]:
            pc = addr[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, boundary, name, begin=pc, end=pc))
        cpu.mem_write(state + 0x18, struct.pack("<I", actor))
        story.call("TextPage_Init", box + 0xA4, 32, 24, thumb=True)
        check("caption width in tiles", word(box + 0xA4), 32)
        check("caption height in tiles", word(box + 0xAC), 24)
        page = bytearray(PAGE_BYTES) + b"\xA5" * 4
        cpu.mem_write(SUB_BG, bytes(page))
        check("caption language", word(box + 0xFC), {"j": 0, "k": 6}.get(lang, 1))
        left, top = origin
        x, y = left, top + 1
        page_number = 0
        pixels = []
        check("caption initially visible", word(box + 0x100), 1)
        sheet = lang
        waited = 0
        frames = elapsed_print = 0
        speed = caption_speed(text)
        selected = profile_bit if expected_branch is None else expected_branch
        steps = caption_updates(lang, text, profile=selected, controls=controls, player=player,
                                system=system, card=card, number=number, wait_cap=wait_cap)
        for pos, column, line, color, glyph, insert_pos, remaining in steps:
            waiting = line == 3 or pos > len(text)
            inserting = insert_pos is not None and glyph is not None
            if interval is not None:
                previous = word(box + 0x14)
                in_insert = word(box) == 5
                if in_insert:
                    previous_insert = word(box + 0x48)
                    limit = min(interval, insert_cap or interval)
                    delays = ((0, i, interval) for i in range(elapsed_print + 1, limit + 1))
                else:
                    delays = printing_delays(interval, elapsed_print, speed)
                for delta, counter, delay in delays:
                    update(0, 5 if in_insert else 3)
                    if in_insert:
                        check("delayed insert cursor", word(box + 0x48), previous_insert)
                    frames += 1
                    check("delayed cursor", word(box + 0x14), previous + delta)
                    elapsed_print = counter
                    check("printing counter", word(box + 0x2C), counter)
                    check("interval before draw", word(box + 0x28), delay)
                    if draws or ticks_played:
                        raise SystemExit("premature caption draw or sound")
                    check_page(cpu, page, lang, pos)
            update(0, 2 if waiting else 5 if inserting else 3)
            if interval is not None:
                frames += 1
                if speed is not None:
                    interval, speed = speed, None
                # An insertion terminator restores the inherited counter. A line feed retains it.
                if in_insert and not glyph:
                    elapsed_print = interval + 1
                else:
                    elapsed_print = 0 if glyph or waiting else elapsed_print + 1
                check("printing interval", word(box + 0x28), interval)
                check("counter after byte", word(box + 0x2C), elapsed_print)
                if ticks_played != ([pos] if glyph and interval else []):
                    raise SystemExit(f"unexpected character ticks at {pos}: {ticks_played}")
                ticks_played.clear()
                if waiting:
                    if expected_updates is not None:
                        check("caption printing frames", frames, expected_updates)
                    print(f"{branch.label} {lang}: {frames} printing updates to page {page_number + 1} "
                          f"at interval {interval}")
            cursor(pos, column, line, color)
            check("caption appearance unchanged", word(flag), appearance)
            check("caption delay", word(box + 0x30), remaining or 0)
            waited += remaining is not None
            if insert_pos is not None:
                if text[pos - 5:pos - 2] == b"\\Ig":
                    start, content = lookup, caption_number(number)
                elif text[pos - 5:pos - 2] == b"\\Nd":
                    check("card name source", word(box + 0x120), 4)
                    start, content = lookup, card
                elif text[pos - 5:pos - 2] == b"\\It":
                    check("system text source", word(box + 0x120), 3)
                    start, content = lookup, system
                else:
                    start, content = expansion, wrapped
                check("caption insertion cursor", word(box + 0x48), start + insert_pos)
                if cpu.mem_read(start, len(content) + 1) != content + b"\0":
                    raise SystemExit(f"wrong caption expansion at byte {pos}")
            if observed != controls:
                raise SystemExit(f"caption controls at {pos}: got {observed}, expected {controls}")
            if controls:
                sheet = {0: "j", 1: "e", 6: "k"}[controls[-1][-1]]
            observed.clear()
            controls.clear()
            expected = [(glyph, x + d, y + d, d, 0x80000 | color) for d in (1, 0)] if glyph else []
            if draws != expected:
                raise SystemExit(f"caption {lang} at byte {pos}: draws {draws}, expected {expected}")
            # A returned @ or skipped LF reaches the renderer but has no ink.
            if glyph and glyph not in (b" ", b"@", b"\n"):
                bitmap = caption_bitmap(story.caption_fonts, sheet, glyph)
                draw_caption_glyph(page, bitmap, x, y, color)
            check_page(cpu, page, lang, pos)
            draws.clear()
            x, y = left + 6 * column, top + 1 + 16 * line
            if not waiting:
                continue

            # With B reserved for printing, it must leave the page and VM untouched.
            for mask in ((0, 4) if b_advances else (0, 4, 2)):
                update(mask, 2)
                cursor(pos, column, line, color)
                check_page(cpu, page, lang, pos)
            check("caption sub BG1", word(0x04001000) & 0x200, 0x200)
            check("caption blend", word(0x04001050), 0x031F1846)
            if story.trace:
                pixels.append(sum(bool(b & 15) + bool(b >> 4) for b in page[TEXT_START:PAGE_BYTES]))

            if capture is not None:
                capture(bytes(cpu.mem_read(SUB_BG + TEXT_START, PAGE_BYTES - TEXT_START)))

            # A continuation clears only the bottom seven tile rows. Mark
            # the entire page so even an extra blank row is observable.
            more = pos < len(text)
            page_number += 1
            cpu.mem_write(SUB_BG, b"\xA5" * PAGE_BYTES)
            cpu.mem_write(game + 0x28, struct.pack("<I", 3))
            update(button if b_advances else 1, 3 if more else 6, 14 if more else 1)
            if events != confirm or draws:
                raise SystemExit(f"unexpected caption confirmation {events}, {draws}")
            events.clear()
            cursor(pos, column, 0 if more else line, color)
            start = TEXT_START if more else 0
            page[:start] = b"\xA5" * start
            page[start:PAGE_BYTES] = bytes(PAGE_BYTES - start)
            check_page(cpu, page, lang, pos)
            check("caption callback", word(game + 0x38), ticks + page_number)
            check("caption elapsed time", word(profile), elapsed + 3 * page_number)
            check("caption frame delta", word(game + 0x2C), 2)
            check("caption pending frames", word(game + 0x28), 0)
            x, y = left, top + 1
            button = 3 - button
        check("saved name and language", bytes(cpu.mem_read(identity, 22)), saved_identity)
        if continuation is not None:
            # Resume the original script only as far as the next dispatcher entry.
            # Its arguments can refer to actors outside this isolated scene.
            resume, command, ip, args = continuation
            run_frame(0, branch.dispatch)
            actual, position = story.command(branch.label, branch.script.code, branch.vm, branch.data)
            check("resumed command", actual, command)
            check("resumed IP", position, ip)
            for i, arg in enumerate(args, 1):
                check("resumed argument", word(branch.data + 4 * i), arg)
            if resume not in branch.ips or branch.results:
                raise SystemExit(f"caption did not resume at {resume:#x}")
            if number is not None:
                branch.repeat_rewards += 1
            elif card is None:
                branch.local_captions += 1
                branch.caption_ticks += waited
            else:
                branch.card_captions += 1
            if story.trace:
                print(f"{branch.label} caption {lang}: profile {profile_bit}, {page_number} page(s), "
                      f"{pixels} nonzero text pixels, {waited} wait ticks, resumed at {resume:#x} to {command:#x}")
            return page_number
        update(0, 6, 5)
        if commands != [(0x888, 0x1D36, 0), (0xA01, 0x1F48, 90)] or branch.results:
            raise SystemExit(f"unexpected caption continuation {commands}, results {branch.results}")
        calls = set(zip(branch.ips, branch.ips[1:]))
        if 0x9A42 not in branch.ips or not {(0x9A47, 0x1D27), (0x9A4D, 0x1F39)} <= calls:
            raise SystemExit("caption did not return to dae05 and call the second wait")
        check("second wait IP", word(branch.vm + 0x48) & 0xFFFF, 0x1F48)
        branch.maps.check_wait(branch.vm, 90)
        if story.trace:
            print(f"{branch.label} caption {lang}: profile {profile_bit}, {page_number} page(s), "
                  f"{pixels} nonzero text pixels, "
                  f"resumed at 0x9a42, waited 90 ticks")
        return page_number
    finally:
        branch.ips, branch.results = ips, results
        for hook in hooks:
            cpu.hook_del(hook)
        for site, data in saved:
            cpu.mem_write(site, data)
