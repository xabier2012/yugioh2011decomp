# Adapted from zeldaret/ph (CC0-1.0).
"""Host platform detection shared by configure.py and download_tool.py."""

import platform
from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    system: str
    """Operating system: "windows", "linux" or "macos"."""
    machine: str
    """Machine architecture: "x86_64" or "arm64"."""
    exe: str
    """Executable suffix: ".exe" on Windows, "" otherwise."""


def get_platform() -> Platform | None:
    system = platform.system()
    exe = ""
    if system == "Windows":
        system, exe = "windows", ".exe"
    elif system == "Linux":
        system = "linux"
    elif system == "Darwin":
        system = "macos"
    else:
        print(f"Unknown system '{system}'")
        return None

    match platform.machine().lower():
        case "amd64" | "x86_64":
            machine = "x86_64"
        case "arm64" | "aarch64":
            machine = "arm64"
        case other:
            print(f"Unknown machine '{other}'")
            return None

    return Platform(system=system, machine=machine, exe=exe)
