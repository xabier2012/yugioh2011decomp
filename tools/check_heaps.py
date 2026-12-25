"""Exercise heap routing and transition cleanup with linked expanded heaps."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_CPSR,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)


def check_heaps(root, addresses, table):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    state = addresses["gOverlayState"]
    primary = 0x02300000
    secondary = 0x02310000
    size = 0x4000
    stop = 0x023F8000

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def call(name, *args):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, stop)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
            cpu.reg_write(reg, value)
        mask = cpu.reg_read(UC_ARM_REG_CPSR) & 0x80
        cpu.emu_start(addresses[name] | 1, stop, count=50000)
        check(name + " return", cpu.reg_read(UC_ARM_REG_PC), stop)
        check(name + " IRQ mask", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, mask)
        return cpu.reg_read(UC_ARM_REG_R0)

    for base in (primary, secondary):
        check("heap handle", call("NNS_FndCreateExpHeapEx", base, size, 0), base)
        check("heap end", word(base + 0x1C), base + size)
    store(state + 0x2C, primary)
    store(state + 0x50, secondary)
    store(state + 0x38, 1)

    def allocate(group, base, expected, alignment=4):
        count = word(state + 0x28)
        ptr = call("Heap_Alloc", 37, alignment, group)
        if not base < ptr < base + size or ptr % abs(alignment):
            raise SystemExit(f"heap group {group}: unexpected address {ptr:#x}")
        check("allocation count", word(state + 0x28), count + 1)
        check("block group", call("NNS_FndGetGroupIDForMBlockExpHeap", ptr), expected)
        return ptr

    def live(base):
        # Follow the same used-block list as the linked heap visitor.
        block = word(base + 0x2C)
        blocks = set()
        while block:
            if not base <= block < base + size or block + 16 in blocks:
                raise SystemExit(f"invalid block list at {block:#x}")
            blocks.add(block + 16)
            block = word(block + 12)
        return blocks

    for mask in (0, 0x80):
        cpu.reg_write(UC_ARM_REG_CPSR, (cpu.reg_read(UC_ARM_REG_CPSR) & ~0x80) | mask)
        call("Heap_SetCurrent", 1)
        store(state + 0x38, 0)
        first = allocate(1, primary, 1)
        store(state + 0x38, 1)
        second = allocate(2, secondary, 2, -16)
        special = allocate(5, secondary, 0)
        check("group 5 clears selector", call("Heap_GetCurrent"), 0)
        store(state + 0x50, 0)
        fallback = allocate(5, primary, 0)
        store(state + 0x50, secondary)
        third = allocate(2, primary, 2)
        kept = allocate(3, primary, 3)
        call("Heap_Free", 0)
        check("null free", word(state + 0x28), 6)
        call("Heap_FreeGroup", 1)
        if live(primary) != {fallback, third, kept} or live(secondary) != {
            second,
            special,
        }:
            raise SystemExit(f"group cleanup failed for {first:#x}")
        call("Heap_FreeTransitionGroups")
        check("remaining blocks", word(state + 0x28), 3)
        if live(primary) != {kept} or live(secondary) != {second, special}:
            raise SystemExit("transition freed the wrong blocks")
        call("Heap_Free", second)
        call("Heap_Free", special)
        call("Heap_SetCurrent", 1)
        call("Heap_Free", kept)
        check("final allocation count", word(state + 0x28), 0)
        if live(primary) or live(secondary):
            raise SystemExit("heap blocks remain after cleanup")

    check_files(cpu, addresses, word, store, call)

    # A failed allocation still increments the game's counter.
    check("oversized allocation", call("Heap_Alloc", size * 2, 4, 5), 0)
    check("failed allocation count", word(state + 0x28), 1)
    check("failed allocation selector", call("Heap_GetCurrent"), 0)

    check_overlay_loader(cpu, addresses, table, word, store, call)


def check_files(cpu, addresses, word, store, call):
    """Run localized reads with real heap blocks, seek logic and LZ decoders."""
    import lz

    path, dest = 0x02360000, 0x02361000
    # Str_Find checks the leading byte even when the needle is empty.
    for text, needle, expected in (
        (b"", b"", 0), (b"abc", b"", 3), (b"", b"x", -1),
        (b"ab", b"abc", -1), (b"aaaab", b"aaab", 1), (b"abc", b"abc", 0),
        (b"#e/#j", b"#", 0), (b"a.LZ", b".LZ", 1), (b"a.lz", b".LZ", -1),
        (b"\x81\xff\x80", b"\xff\x80", 1), (b"ab\0c", b"c", -1),
    ):
        cpu.mem_write(path, text + b"\0")
        cpu.mem_write(dest, needle + b"\0")
        check(f"find {needle!r} in {text!r}", call("Str_Find", path, dest), expected & 0xFFFFFFFF)

    profile = addresses["gSaveProfile"] + 0x2438
    raw = b"pattern-0123456789" * 24
    packed = lz.compress(raw, lz.LZ10)
    requests = []
    reads = []
    data = raw
    capacity = len(packed)

    def stub(uc, pc, size, name):
        first, second, third = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == "RomFile_Lookup":
            filename = bytes(uc.mem_read(first, 32)).split(b"\0", 1)[0]
            requests.append(filename)
            if filename in (b"sample_e.bin", b"sample_e.LZbin"):
                store(second + 4, len(data))
                result = 1
        elif name == "RomFile_Read":
            pos = word(first + 8)
            reads.append((pos, third))
            uc.mem_write(second, data[pos:pos + third])
            result = third
        elif name == "func_0207c488":
            check("scratch alignment", second, 4)
            result = capacity
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("RomFile_Lookup", "RomFile_Read", "func_0207c488", "DC_StoreRange", "DC_FlushRange"):
        pc = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=pc, end=pc))
    cpu.mem_write(path, b"missing.bin\0")
    check("missing file", call("RomFile_Exists", path), 0)
    check("missing load", call("File_LoadInto", path, dest, 0), 0)
    cpu.mem_write(path, b"sample_#.bin\0")
    for language, letter in enumerate(b"jegfiskr"):
        store(profile, language << 8)
        requests.clear()
        check("raw file size", call("File_LoadInto", path, dest, len(raw)), len(raw))
        expected = [b"sample_%c.bin" % letter]
        if language != 1:
            expected.append(b"sample_e.bin")
        if requests != expected or cpu.mem_read(dest, len(raw)) != raw:
            raise SystemExit(f"localized reads {requests}, expected {expected}")
    data = packed
    cpu.mem_write(path, b"sample_e.LZbin\0")
    check("stored size", call("File_GetStoredSize", path), len(packed))
    check("expanded size", call("File_GetExpandedSize", path), len(raw))
    for capacity in (len(packed), 7):
        for allocate in (False, True):
            reads.clear()
            if allocate:
                output = call("File_Load", path, 4, 0)
            else:
                cpu.mem_write(dest, bytes(len(raw)))
                # The output allocation is large enough even when the reported capacity is one byte short.
                check("decoded size", call("File_LoadInto", path, dest, len(raw) - 1), len(raw))
                output = dest
            expected = [(0, 4)]
            if capacity == len(packed):
                expected.append((0, len(packed)))
            else:
                expected.extend((i, min(capacity, len(packed) - i)) for i in range(4, len(packed), capacity))
            if reads != expected or cpu.mem_read(output, len(raw)) != raw:
                raise SystemExit(f"incorrect LZ load at capacity {capacity}, reads {reads}")
            if allocate:
                call("File_Free", output)
            check("remaining file allocations", word(addresses["gOverlayState"] + 0x28), 0)
    for hook in hooks:
        cpu.hook_del(hook)


def check_overlay_loader(cpu, addresses, table, word, store, call):
    """Run the loader and heap policy with synthetic overlay extents and file I/O."""
    state = addresses["gOverlayState"]
    entries = addresses["gOverlayEntries"]
    none = 0xFFFFFFFF
    low, high = 0x02320000, 0x02380000
    cpu.mem_map(0x02FFF000, 0x1000)
    cpu.mem_map(0x04000000, 0x1000)
    store(0x02FFFDA0, low)
    store(0x02FFFDC4, high)
    events = []
    reject = None
    use_rom = False
    link_mode = 0

    def stub(uc, pc, size, name):
        a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 1
        if name == "FS_LoadOverlayInfo":
            check("info processor", b, 0)
            events.append(("info", c))
            info = table[f"ov{c:03}"][:4] if use_rom else (c, low, c * 0x1000, 0x80)
            uc.mem_write(a, struct.pack("<4I", *info))
        elif name == "Link_GetMode":
            events.append(("link",))
            result = link_mode
        elif name == "func_02036d28":
            events.append(("load", a))
            result = int(a != reject)
        elif name == "Overlay_Install41Callbacks":
            check("active before installing callbacks", word(state + 0x48), 1)
            events.append(("install", 41))
        elif name == "Overlay_Clear41Callbacks":
            events.append(("clear", 41))
        elif name == "FS_UnloadOverlay":
            check("unload processor", a, 0)
            events.append(("unload", b))
        elif name == "FS_SetDefaultDMA":
            events.append(("dma", a))
        elif name == "OS_EnableIrqMask":
            events.append(("irq", a))
        elif name == "FS_LoadTable":
            events.append(("table", a, b))
            result = 0x1800
        elif name == "DC_StoreAll":
            events.append(("store",))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("FS_LoadOverlayInfo", "FS_UnloadOverlay", "Link_GetMode", "func_02036d28", "Overlay_Install41Callbacks",
                 "Overlay_Clear41Callbacks", "FS_SetDefaultDMA", "DC_StoreAll", "OS_EnableIrqMask", "FS_LoadTable"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address)

    def expect(*expected):
        if events != list(expected):
            raise SystemExit(f"overlay calls {events}, expected {expected}")
        events.clear()

    def heap(base):
        check("overlay heap", word(state + 0x2C), base)
        check("shared overlay heap", word(addresses["gOverlayContext"]), base)
        check("overlay heap end", word(base + 0x1C), high)

    call("Overlay_Init")
    expect(("info", 49), ("load", 41), ("install", 41), ("irq", 1 << 18), ("table", 0, 0),
           ("table", addresses["sFileTableBuffer"], 0x1800))
    heap(low + 0x31080)
    check("initial first ID", word(state + 16), none)
    check("initial second ID", word(state + 20), none)
    # Replace the pending menu request with the duel before touching either overlay.
    game = addresses["gGameState"]
    previous = addresses["gOverlayContext"] + 4
    menu = addresses["Overlay31_RunThreeStages"]
    duel = addresses["func_ov003_0214651c"]
    store(previous, none)
    store(game + 4, menu)
    call("Overlay_RequestTransition", 31, 28, menu)
    check("previous initial index", word(previous), 0)
    check("pending menu callback", word(state + 36), menu)
    call("Overlay_RequestTransition", 2, 4, duel)
    expect()
    check("superseded first index", word(previous), 31)
    check("pending duel first", word(state), 2)
    check("pending duel second", word(state + 4), 4)
    check("pending duel", word(state + 32), 1)
    check("pending duel callback", word(state + 36), duel)
    check("deferred callback", word(game), 0)
    check("deferred VBlank clear", word(game + 4), menu)
    call("Overlay_ApplyTransition")
    expect(("clear", 41), ("unload", 41), ("info", 49), ("dma", 2), ("load", 3), ("dma", 2),
           ("load", 5), ("store",))
    heap(low)
    check("duel loaded", word(state + 28), 1)
    check("installed duel callback", word(game), duel)
    check("VBlank cleared", word(game + 4), 0)
    check("consumed duel", word(state + 32), 0)
    check("consumed duel callback", word(state + 36), 0)
    call("Overlay_ApplyTransition")
    expect()

    call("Overlay_RequestTransition", 31, 7, 0)
    check("previous duel index", word(previous), 2)
    reject = 31
    call("Overlay_ApplyTransition")
    check("null callback preserves duel callback", word(game), duel)
    check("consumed failed request", word(state + 32), 0)
    expect(("clear", 41), ("unload", 41), ("info", 31), ("info", 47), ("unload", 3), ("unload", 5),
           ("dma", 2), ("load", 31), ("dma", 2), ("load", 1), ("store",))
    heap(low + 0x1F080)
    check("failed pair", word(state + 28), 0)
    check("previous first ID", word(state + 16), 3)
    check("previous second ID", word(state + 20), 5)

    # All retail entries select DMA 2. Exercise the other branch on a copy.
    store(entries + 4, 1)
    call("Overlay_LoadExtra", 0, 21)
    expect(("dma", none), ("load", 2), ("dma", 2), ("load", 22), ("store",))
    call("Overlay_LoadExtra", 1, none)
    expect(("dma", 2), ("load", 0), ("store",))
    call("Overlay_UnloadExtra")
    expect(("unload", 0), ("unload", 22))

    # Overlay 49 borrows the second duel slot. Use the actual extents from this link.
    use_rom = True
    start = sum(table["ov049"][1:4])
    end = sum(table["ov005"][1:3])
    restore = (("dma", 2), ("load", 5), ("store",))
    unload = (("info", 5), ("unload", 5), ("store",))
    store(state + 0x34, 0)
    store(state + 0x14, 5)
    call("Overlay_RestoreDuelSecond")
    call("Overlay_UnloadDuelSecond")
    call("Overlay_UnloadDuelSecond")
    expect(*unload)
    check("unloaded duel slot", word(state + 0x14), none)
    for link_mode, mode in ((1, 1), (0, 10), (0, 11), (0, 12)):
        store(addresses["gDuelSetup"] + 0x80, mode)
        call("Overlay_RestoreDuelSecond")
        expect(("link",))
        check("blocked duel restore", word(state + 0x14), none)
    store(addresses["gDuelSetup"] + 0x80, 9)
    call("Overlay_RestoreDuelSecond")
    expect(("link",), *restore)
    check("restored duel slot", word(state + 0x14), 5)

    def model_state(value):
        check("model state field", word(state + 0x4C), value)
        check("model state getter", call("Overlay_GetModelState"), value)

    call("Overlay_SetModelState2")
    call("Overlay_SetModelState1")
    model_state(0)
    call("Overlay_LoadModels")
    expect(*unload, ("load", 49), ("info", 5), ("info", 49))
    model_state(1)
    check("model heap enabled", word(state + 0x38), 1)
    check("model heap base", word(state + 0x50), start)
    check("model heap end", word(start + 0x1C), end)
    block = call("Heap_Alloc", 32, 4, 5)
    if not start < block < end:
        raise SystemExit(f"model heap allocation at {block:#x}")
    call("Heap_Free", block)
    call("Overlay_SetModelState2")
    model_state(2)
    call("Overlay_SetModelState1")
    model_state(1)
    call("Overlay_LoadModels")
    expect(("load", 49))
    check("nested model heap", word(state + 0x18), 1)
    call("Overlay_UnloadModels")
    expect(("unload", 49), *restore)
    model_state(0)
    check("reused model heap", word(state + 0x50), start)
    check("balanced depth", word(state + 0x18), 0)
    call("Overlay_UnloadModels")
    expect(("unload", 49))
    check("released model heap", word(state + 0x50), 0)
    check("model heap disabled", word(state + 0x38), 0)

    store(state + 0x34, 1)
    call("Overlay_LoadModels")
    expect(*unload, ("load", 49))
    model_state(1)
    check("reserved heap", word(state + 0x38), 0)
    call("Overlay_UnloadModels")
    expect(("unload", 49))
    model_state(0)
    check("reserved duel slot", word(state + 0x14), none)

    # Use this ROM's extents for both request slots. Table order wins when
    # both requests are special, even when the first slot has a smaller ID.
    mode = addresses["gFileSettings"] + 4
    reject = None
    special = (31, 29, 32, 34, 30)
    for selected in special:
        for first, second in ((selected, none), (20, selected), (30, selected)):
            store(state, first)
            store(state + 4, second)
            call("Overlay_ConfigureHeap", 1)
            queries = [("info", selected)]
            if selected == 31:
                queries.append(("info", 47))
            expect(("clear", 41), ("unload", 41), *queries)
            check("special heap mode", word(mode), 1)
            check("overlay 41 inactive", word(state + 0x48), 0)
            heap(sum(table[f"ov{selected:03}"][1:4]))

    # The sixth pair (20, 20) lies outside the search. Transition back to
    # the reserved layout, then confirm that a second request keeps live data.
    store(state, 20)
    store(state + 4, none)
    call("Overlay_ConfigureHeap", 1)
    expect(("info", 49), ("load", 41), ("install", 41))
    check("ordinary heap mode", word(mode), 0)
    heap(start)
    block = call("Heap_Alloc", 32, 4, 1)
    if not start < block < high:
        raise SystemExit(f"reserved heap allocation at {block:#x}")
    store(block, 0x12345678)
    call("Overlay_ConfigureHeap", 1)
    expect()
    check("preserved allocation", word(block), 0x12345678)
    check("preserved used block", word(start + 0x2C), block - 16)
    call("Heap_Free", block)
    call("Overlay_ConfigureHeap", 0)
    expect(("clear", 41), ("unload", 41), ("info", 49))
    heap(low)
    check("unreserved layout", word(state + 0x34), 0)
    call("Overlay_ConfigureHeap", 0)
    expect()
