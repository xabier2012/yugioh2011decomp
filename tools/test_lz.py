"""Synthetic LZ10 and LZ11 streams, including every encoding boundary."""

import random

import pytest
from lz import LZ10, LZ11, compress, decompress, verify_member


@pytest.mark.parametrize(
    "mode,length,token",
    [
        (LZ10, 3, "0001"),
        (LZ10, 18, "f001"),
        (LZ11, 3, "2001"),
        (LZ11, 16, "f001"),
        (LZ11, 17, "000001"),
        (LZ11, 272, "0ff001"),
        (LZ11, 273, "10000001"),
        (LZ11, 65808, "1ffff001"),
    ],
)
def test_reference_lengths(mode, length, token):
    raw = (b"ab" * (length + 2))[: length + 2]
    stream = (
        bytes([mode])
        + len(raw).to_bytes(3, "little")
        + b"\x20ab"
        + bytes.fromhex(token)
    )
    assert decompress(stream) == raw
    assert compress(raw, mode) == stream


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_empty_literal_groups_and_long_runs(mode):
    assert compress(b"", mode) == bytes([mode, 0, 0, 0])
    assert decompress(bytes([mode, 0, 0, 0])) == b""
    assert compress(b"123456789", mode)[4:] == b"\x0012345678\x009"
    for data in (bytes(70000), random.Random(42).randbytes(10000), b"abc" * 2000):
        assert decompress(compress(data, mode)) == data


def test_first_longest_match_and_distance_one():
    # Last abc occurs both four and eight bytes back.
    assert compress(b"abc1abc2abc", LZ10)[4:] == b"\x0aabc1\x00\x032\x00\x07"
    # The decoder can copy at distance one. The writer emits two literals.
    assert decompress(bytes.fromhex("10 05 00 00 40 61 10 00")) == b"aaaaa"
    assert compress(b"aaaaa", LZ10)[4:] == b"\x20aa\x00\x01"


def test_full_window_and_eviction():
    assert compress(b"abc" + bytes(4093) + b"abc", LZ11).endswith(b"\x2f\xff")
    # The final literal starts a second group with its own flag byte.
    assert compress(b"abc" + bytes(4094) + b"abc", LZ11).endswith(b"ab\x00c")


@pytest.mark.parametrize(
    "stream",
    [
        "",
        "10 00",
        "12 00 00 00",
        "10 01 00 00",
        "10 01 00 00 00",
        "10 03 00 00 80 00 00",
        "10 03 00 00 40 61 00 00",
        "11 04 00 00 40 61 20",
        "11 12 00 00 40 61 00 00",
        "11 12 01 00 40 61 10 00 00",
        "10 00 00 00 00",
    ],
)
def test_invalid_streams(stream):
    with pytest.raises(ValueError):
        decompress(bytes.fromhex(stream))


def test_noncanonical_stream_is_reported_by_name():
    with pytest.raises(ValueError, match="example.lz: recompressed bytes differ"):
        verify_member(("example.lz", bytes.fromhex("10 05 00 00 40 61 10 00")))


def test_invalid_compression_parameters():
    with pytest.raises(ValueError):
        compress(b"", 0x12)
    with pytest.raises(ValueError):
        compress(bytes(1 << 24), LZ11)
