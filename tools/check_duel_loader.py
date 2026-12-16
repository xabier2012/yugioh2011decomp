"""Replay duel file table setup through the four graphics registration sites."""

from check_shift import check
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)


def check_duel_loader(cpu, addr, word, store, load):
    """Leave the live file slots ready for the phase HUD replay."""
    state = addr["data_ov003_022943f8"]
    stage = addr["func_ov003_02144d40"]
    slots = addr["data_ov047_022de624"]
    selector = addr["data_ov047_022de620"]
    # Guard, cached table, live table and the two linked wrapper addresses.
    tables = (
        (addr["data_ov003_0229855c"], addr["data_ov003_02294098"], addr["data_ov003_02294558"],
         addr["func_ov003_02146718"], addr["func_ov003_02146724"]),
        (addr["data_ov003_02298560"], addr["data_ov003_02294080"], addr["data_ov003_02294570"],
         addr["func_ov003_0214673c"], addr["func_ov003_02146750"]),
    )
    # Replay the tails of the graphics routines, supplying registers live
    # after their unrelated graphics work. Stop before each stack teardown.
    sites = (
        ("func_ov003_0218cfc8", 0x2A0, 0x330, "func_ov003_0218cf50", "func_ov003_0218cf80",
         "func_ov047_022dd760", {UC_ARM_REG_R0: 0, UC_ARM_REG_R4: addr["data_ov003_0229777c"]}),
        ("func_ov003_0218347c", 0x494, 0x528, "func_ov003_02183404", "func_ov003_02183434",
         "func_ov047_022dd79c", {UC_ARM_REG_R4: 0, UC_ARM_REG_R5: state}),
        ("func_ov003_0214ee48", 0x1C, 0xC4, "func_ov003_0214edd0", "func_ov003_0214ee00",
         "func_ov047_022dd7d8", {UC_ARM_REG_R4: 0, UC_ARM_REG_R5: 0xFFFFFFFF,
                                 UC_ARM_REG_R6: addr["data_ov003_02295148"]}),
        ("func_ov003_02169fd8", 0x1CC, 0x26C, "func_ov003_02169f60", "func_ov003_02169f90",
         "func_ov047_022dd814", {}),
    )

    # Check that the linked setup still calls these routines in this order.
    calls = ("func_ov003_02194658", *(site[0] for site in sites))
    for offset, name in zip((0x3DC, 0x3EC, 0x3F4, 0x478, 0x488), calls, strict=True):
        pc = stage + offset
        check(f"duel setup BL to {name}", word(pc), 0xEB000000 | ((addr[name] - pc - 8) >> 2))

    def run(start, end):
        cpu.emu_start(start, end, count=2000)
        check(f"duel setup from {start:#x}", cpu.reg_read(UC_ARM_REG_PC), end)

    def verify(step):
        check("file setup counter", word(state + 0x190), step)
        flags = b"\x01" * step + bytes(10 - step)
        if cpu.mem_read(state + 0x194, 10) != flags:
            raise SystemExit(f"duel file flags after step {step}")
        for guard, cache, live, target, other in tables:
            check("file table guard", word(guard), 1)
            check("cached file address", word(cache), target - 0x200)
            check("live file address", word(live), target - (4 - step) * 0x80)
            for i, delta in enumerate((0x200, 0x180, 0x100, 0x80, None), 1):
                expected = other ^ (target - delta if delta else 0xFFFFFFFF)
                check("cached file entry", word(cache + i * 4), expected)
                check("live file entry", word(live + i * 4), expected)

    writes = set()

    def record(uc, access, address, size, value, data):
        writes.add(address)

    cache_start = tables[1][1]
    check("file cache spacing", tables[0][1] - cache_start, 24)
    cpu.mem_map(0x02FFF000, 0x1000)
    hook = cpu.hook_add(UC_HOOK_MEM_WRITE, record, begin=cache_start, end=cache_start + 47)
    try:
        # A cold and a warm start also exercise both callback slot orders.
        for order in (0, 1):
            writes.clear()
            cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
            pool = addr["data_ov003_02298570"]
            cpu.mem_write(pool, b"\xCC" * 0x84)
            run(stage + 0x3D8, addr["Overlay_UnloadDuelSecond"])
            run(cpu.reg_read(UC_ARM_REG_LR), addr["func_02036d28"])
            check("requested duel overlay", cpu.reg_read(UC_ARM_REG_R0), 47)
            load("ov047")
            run(cpu.reg_read(UC_ARM_REG_LR), stage + 0x3E0)
            check("file setup stack", cpu.reg_read(UC_ARM_REG_SP), 0x023F0000)
            if cpu.mem_read(pool, 0x84) != bytes(0x84):
                raise SystemExit("duel file pool reset")
            if writes != (set() if order else set(range(cache_start, cache_start + 48, 4))):
                raise SystemExit("duel file cache initialization")
            verify(0)
            store(0x02FFFC3C, order)
            for i, (name, start, end, first, second, entry, regs) in enumerate(sites):
                if name == "func_ov003_0218347c":
                    # Run the HUD initializer up to its first graphics call.
                    run(stage + 0x3F0, addr[name] + 0xB0)
                    hud = addr["data_ov003_022972d4"]
                    check("HUD enabled", word(hud), 1)
                    check("no HUD owner", word(hud + 12), 0xFFFFFFFF)
                    check("initial phase", word(hud + 16), 7)
                    check("previous phase", word(hud + 20), 7)
                    check("initial side timer", word(hud + 28), 0)
                    cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
                for reg, value in regs.items():
                    cpu.reg_write(reg, value)
                run(addr[name] + start, addr[entry])
                check("callback increment", cpu.reg_read(UC_ARM_REG_R0), 0x80)
                check("callback index", cpu.reg_read(UC_ARM_REG_R1), i)
                check("callback order", word(selector), order)
                selected = word(slots + 4 * order)
                check("file callback", selected, addr[first])
                check("other file callback", word(slots + 4 * (order ^ 1)), addr[second])
                # Model overlay 47 dispatch only. Run the registered callback
                # with the original arguments and return to the actual caller.
                run(selected, addr[name] + end)
                verify(i + 1)
    finally:
        cpu.hook_del(hook)
        cpu.mem_unmap(0x02FFF000, 0x1000)
