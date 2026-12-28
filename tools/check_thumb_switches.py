"""Execute the Thumb switch dispatches recognized by mwcc_scan in the extracted European ROM."""

from bisect import bisect_left
from collections import Counter

from check_display_cells import expect
from mwcc_scan import RELOC_RE, ROOT, SYMBOL_RE, module_image, thumb_tables
from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_MODE_ARM, Uc
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0


def switches():
    config = ROOT / "config/eur/arm9"
    for symbols in sorted(config.rglob("symbols.txt")):
        image, base = module_image("eur", symbols.parent)
        relocs = (symbols.parent / "relocs.txt").read_text().splitlines()
        kinds = {int(m["from"], 16): m["kind"] for line in relocs if (m := RELOC_RE.match(line))}
        sites = sorted(kinds)
        for line in symbols.read_text().splitlines():
            match = SYMBOL_RE.match(line)
            if not match or match["mode"] != "thumb":
                continue
            address, size = int(match["addr"], 16), int(match["size"], 16)
            code = image[address - base:address - base + size]
            offsets = sites[bisect_left(sites, address):bisect_left(sites, address + size)]
            mask = {site - address + i for site in offsets for i in range(4)}
            calls = {site - address for site in offsets if kinds[site] == "thumb_call"}
            tables = thumb_tables(code, mask, calls)
            if tables:
                yield match["name"], address, code, tables


def main():
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    reads = []

    def read(cpu, access, address, size, value, data):
        reads.append((address, size))

    cpu.hook_add(UC_HOOK_MEM_READ, read)
    functions = cases = pads = 0
    counts = Counter()
    fiend_targets = []
    last_turn_targets = []
    ai_targets = []
    for name, address, code, tables in switches():
        functions += 1
        # Overlays reuse addresses. Discard translated blocks from previous images.
        cpu.mem_write(address, code)
        cpu.ctl_flush_tb()
        for table in tables:
            counts[table.width] += 1
            pads += table.width * len(table.targets) % 2
            # Start after the range check. Bits 3..5 of the first ADDS name
            # the input register in both index scaling sequences.
            pos = table.offset - 12
            index = UC_ARM_REG_R0 + ((code[pos] >> 3) & 7)
            for slot, target in enumerate(table.targets):
                reads.clear()
                cpu.reg_write(index, slot)
                cpu.emu_start((address + pos) | 1, 0, count=6)
                label = f"{name} +{table.offset:#x} slot {slot}"
                expect(label + " load", reads, [(address + table.offset + slot * table.width, table.width)])
                expect(label + " destination", cpu.reg_read(UC_ARM_REG_PC), address + target)
                if name == "Duel_ResolveFiendComedian":
                    fiend_targets.append(cpu.reg_read(UC_ARM_REG_PC))
                elif name == "Duel_ResolveLastTurn":
                    last_turn_targets.append(cpu.reg_read(UC_ARM_REG_PC))
                elif name == "func_ov005_0234326c":
                    ai_targets.append(cpu.reg_read(UC_ARM_REG_PC))
                cases += 1
    # Stages 0x7C through 0x80 use five signed halfwords at 0x02214E02.
    expect("Fiend Comedian stages", fiend_targets,
           [0x02214EBA, 0x02214E50, 0x02214E48, 0x02214E32, 0x02214E0C])
    # Stages 0x7B through 0x80 use six signed halfwords at 0x02214F04.
    expect("Last Turn stages", last_turn_targets,
           [0x02214FD6, 0x02214F98, 0x02214F78, 0x02214F60, 0x02214F44, 0x02214F10])
    # The AI reads a signed halfword at +0x2C and accepts indices 0 through 5.
    expect("AI dispatch at 0x02343296", ai_targets,
           [0x023432A2, 0x023432AC, 0x023432E4, 0x02343310, 0x0234334A, 0x0234336A])
    expect("European Thumb switches", (functions, counts[1], counts[2], pads, cases), (383, 121, 333, 54, 4128))
    print(f"{functions} functions, {counts[1]} byte tables, {counts[2]} halfword tables, "
          f"{pads} padding bytes, {cases} loads and destinations OK")


if __name__ == "__main__":
    main()
