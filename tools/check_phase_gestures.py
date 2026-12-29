"""Run just the phase-button gestures and recorded input checks from the transition suite."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import Machine
from check_lesson import tutorial_panel
from check_lesson_phase import PhaseButtons
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1


class PhaseMachine(Machine):
    def hook(self, cpu, pc, size, name):
        if name == "Heap_Free":
            self.events.append(("buffer", cpu.reg_read(UC_ARM_REG_R0)))
        else:
            self.events.append(("unload", cpu.reg_read(UC_ARM_REG_R1)))
        cpu.reg_write(UC_ARM_REG_R0, 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def word(self, address):
        return struct.unpack("<I", self.cpu.mem_read(address, 4))[0]

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


def run(root):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    archives = pac.nitrofs_files(rom)
    cards = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    files = {
        "/duel2d/" + name: data
        for name, data in pac.parse_pac(archives["Data_arc_pac/duel2d.pac"])
        if name.startswith("phase_btn") or name == "ph_color_change.lz5bg"
    }
    m = PhaseMachine(root, hooks=["Heap_Free", "FS_UnloadOverlay"])
    m.store(m.addr["gGameState"] + 0xB80, 9)
    buttons = PhaseButtons(m.cpu, m.addr, m.word, m.store, m.call_entry)
    buttons.load(files, m.events)
    buttons.check_input(overlays(rom)["ov003"], cards, tutorial_panel, files, m.events, gestures_only=True)
    print(f"{root} OK: phase gestures, opposing effect kinds 5 and 6, input recording and playback")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for link in parser.parse_args().links:
        run(link)
