# Installing

## 1. Base ROM

Copy your own dump to `orig/baserom_eur.nds` and check it:

```sh
python tools/rom_info.py orig/baserom_eur.nds
```

The SHA-1 must be `7617788d197ffd45d2ab2bb6deadbf0f9874e2fa` (No-Intro, Europe, `BYYP`).
The secure area is already decrypted in this dump, so no BIOS file should be needed.

## 2. Prerequisites

| Tool | Windows | Linux |
| --- | --- | --- |
| Python 3.11+ | python.org installer | distro package |
| Python packages | `python -m pip install -r tools/requirements.txt` | same, inside a venv |
| Ninja | `winget install Ninja-build.Ninja` | `apt install ninja-build` |
| Git | git-scm.com | distro package |

`mwccarm`/`mwldarm` are 32-bit Windows programs: they run natively on Windows; on Linux the
build uses [wibo](https://github.com/decompals/wibo).

## 3. Tools fetched by the build

The build downloads these into the repository on first run (all git-ignored). Versions are
pinned in `tools/configure.py` and [docs/toolchain.md](docs/toolchain.md).

| Tool | Version | Source |
| --- | --- | --- |
| `dsd` (ds-decomp) | v0.12.1 | <https://github.com/AetiasHax/ds-decomp/releases> (`dsd-windows-x86_64.exe`) |
| `objdiff-cli` | v3.8.3 | <https://github.com/encounter/objdiff/releases> (`objdiff-cli-windows-x86_64.exe`) |
| `sjiswrap` | v1.2.2 | <https://github.com/encounter/sjiswrap/releases> |
| `mwccarm` / `mwldarm` | see toolchain doc | `mwccarm.zip` from <https://github.com/decompme/compilers/releases> |
| `wibo` (Linux only) | 1.1.0 | <https://github.com/decompals/wibo/releases> |

## 4. Build

```sh
python tools/configure.py eur   # checks orig/baserom_eur.nds, writes build.ninja
ninja                           # downloads missing tools, then objdiff.json, dsd checks, ROM, SHA-1
```

Useful targets: `ninja sha1` (ROM and SHA-1 only), `ninja check`, `ninja report`
(`build/eur/report.json`), `ninja dis` (disassembly in `build/eur/asm/`).

The output ROM is `build/eur/yugioh2011_eur.nds`. Success prints `SHA1 OK`.
Use `ninja mod` for intentional edits and `ninja shift` for the
[relocation test](docs/shift.md) on the matching sources.
To edit files inside the archives, follow the [PAC build instructions](docs/formats/pac.md#build-a-rom-from-the-extracted-members).
The one-time extraction supplies the inputs to `ninja pac` and `ninja pac-sha1`.

Optional: put your ARM7 BIOS at `arm7_bios.bin` (git-ignored) and dsd will compute the secure
area CRC itself. With the original encrypted prefix unchanged, `tools/fix_header_crc.py`
can update the checksum from the base ROM and the changed bytes without a BIOS.

## 5. Optional tools for reverse engineering

| Tool | Version | Notes |
| --- | --- | --- |
| objdiff GUI | v3.8.3 | `objdiff-windows-x86_64.exe`; open the repo folder after `ninja objdiff` |
| Ghidra | 11.2.1 | Required by dsd-ghidra. Needs JDK 21+ |
| dsd-ghidra | v0.7.0 | Ghidra extension; *Analysis → Sync DSD* imports symbols and relocations from `config/` |
| melonDS | 1.1 | GDB stub: *Config → Emu settings → Devtools*, ARM9 port 3333 (turn the JIT off) |
| gdb-multiarch | MSYS2 package | `target remote localhost:3333` |
