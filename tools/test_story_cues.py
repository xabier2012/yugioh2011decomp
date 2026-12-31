"""Guard the direct cue inventory against partial or ambiguous script evidence."""

import pytest
import rpg_ws
from check_story_cues import cue_sites


def script(operand, copies=1):
    # A zero displacement jumps to the wrapper immediately following the CALL.
    code = operand + b"\xe8\x00\x00"
    size = len(code) + copies * len(rpg_ws.ax_wrapper(0, 0x980))
    return code + copies * rpg_ws.ax_wrapper((size + 1) & 14, 0x980)


@pytest.mark.parametrize("padding", [0, 2, 14])
def test_direct_cue(padding):
    code = script(b"\x90" * padding + b"\xb8\x5c\x01")
    assert list(cue_sites(code)) == [(padding + 3, 348)]


@pytest.mark.parametrize("copies", [0, 2])
def test_wrapper_must_be_unique(copies):
    with pytest.raises(ValueError, match="one command"):
        list(cue_sites(script(b"\xb8\x5c\x01", copies)))


@pytest.mark.parametrize("operand", [b"\xbb\x5c\x01", b"\xc7\x06\x00\xb8\x5c\x01"])
def test_operand_must_be_a_complete_mov_ax(operand):
    with pytest.raises(ValueError, match="literal cue"):
        list(cue_sites(script(operand)))
