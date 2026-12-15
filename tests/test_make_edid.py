"""Tests for the fixed one-size display profile (EDID) generator."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

from make_edid import DEFAULT_MODE, MODES, build_edid  # noqa: E402

EXPECTED = {"1080p": (148500, 1920, 1080, 16), "720p": (74250, 1280, 720, 4)}
EACH_MODE = pytest.mark.parametrize("mode", sorted(MODES))


def blocks_of(mode: str) -> tuple[bytes, bytes]:
    edid = build_edid(mode)
    return edid[:128], edid[128:]


def data_blocks(block: bytes) -> dict[int, list[bytes]]:
    found: dict[int, list[bytes]] = {}
    position = 4
    while position < block[2]:
        tag, length = block[position] >> 5, block[position] & 0x1F
        found.setdefault(tag, []).append(block[position + 1:position + 1 + length])
        position += 1 + length
    return found


def test_default_is_1080p_because_every_hd_and_4k_tv_takes_it_at_60_hz():
    assert DEFAULT_MODE == "1080p"
    assert build_edid() == build_edid("1080p")


@EACH_MODE
def test_is_two_blocks_with_valid_checksums(mode):
    base, cta = blocks_of(mode)

    assert len(base) == len(cta) == 128
    assert sum(base) % 256 == 0
    assert sum(cta) % 256 == 0


@EACH_MODE
def test_base_block_header_and_one_extension(mode):
    base, _ = blocks_of(mode)

    assert base[:8] == bytes([0, 255, 255, 255, 255, 255, 255, 0])
    assert base[18:20] == bytes([1, 3])  # EDID 1.3
    assert base[126] == 1


@EACH_MODE
def test_offers_no_established_or_standard_timings(mode):
    base, _ = blocks_of(mode)

    # nothing but the one detailed timing may be offered, or a desktop could pick another size
    assert base[35:38] == bytes(3)
    assert base[38:54] == bytes([1, 1] * 8)


@EACH_MODE
def test_only_detailed_timing_is_the_standard_60_hz_one(mode):
    base, _ = blocks_of(mode)
    timing = base[54:72]
    pixel_clock_khz = int.from_bytes(timing[0:2], "little") * 10
    h_active = timing[2] | (timing[4] >> 4) << 8
    h_blank = timing[3] | (timing[4] & 0x0F) << 8
    v_active = timing[5] | (timing[7] >> 4) << 8
    v_blank = timing[6] | (timing[7] & 0x0F) << 8

    assert (pixel_clock_khz, h_active, v_active) == EXPECTED[mode][:3]
    refresh = pixel_clock_khz * 1000 / ((h_active + h_blank) * (v_active + v_blank))
    assert round(refresh, 2) == 60.0


@EACH_MODE
def test_range_limits_have_room_for_the_timing(mode):
    base, _ = blocks_of(mode)
    limits = base[90:108]
    line_khz = MODES[mode].pixel_clock_10khz * 10 / (MODES[mode].h_active + MODES[mode].h_blank)

    assert limits[5] <= 60 <= limits[6]
    assert limits[7] <= line_khz <= limits[8]
    assert limits[9] * 10_000 >= EXPECTED[mode][0]


@EACH_MODE
def test_other_descriptors_are_name_limits_and_dummy_not_timings(mode):
    base, _ = blocks_of(mode)

    for start in (72, 90, 108):
        assert base[start:start + 3] == bytes(3)  # a zero pixel clock marks a non-timing descriptor
    assert base[72 + 3] == 0xFC and base[90 + 3] == 0xFD and base[108 + 3] == 0x10


@EACH_MODE
def test_extension_says_hdmi_with_stereo_sound_and_only_the_one_size(mode):
    _, cta = blocks_of(mode)
    blocks = data_blocks(cta)

    assert cta[0] == 2 and cta[1] == 3
    assert cta[3] & 0x0F == 1, "one native timing"
    assert cta[3] & 0x40, "basic audio flag: without it the TV gets no sound"
    assert blocks[2] == [bytes([EXPECTED[mode][3]])], "video block: the one size and nothing else"
    assert blocks[1][0][0] == 0x09, "audio block: 2-channel LPCM"
    assert blocks[1][0][1] & 0x04, "48 kHz supported"
    assert blocks[3][0][:3] == bytes([0x03, 0x0C, 0x00]), "HDMI vendor block: makes the port HDMI, not DVI"
    assert blocks[3][0][6] * 5000 >= EXPECTED[mode][0], "the TV's stated clock limit covers the timing"


@EACH_MODE
def test_extension_carries_no_extra_detailed_timings(mode):
    _, cta = blocks_of(mode)

    assert cta[cta[2]:127] == bytes(127 - cta[2])


def run_cli(*arguments, cwd):
    import subprocess
    script = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "make_edid.py"
    return subprocess.run([sys.executable, str(script), *arguments], cwd=cwd, capture_output=True, text=True)


def test_cli_refuses_a_size_it_does_not_know_and_writes_nothing(tmp_path):
    result = run_cli("4k", "out.bin", cwd=tmp_path)

    assert result.returncode != 0
    assert "1080p" in result.stderr and "720p" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_cli_refuses_a_lone_word_that_is_neither_a_size_nor_a_bin_file(tmp_path):
    result = run_cli("4k", cwd=tmp_path)

    assert result.returncode != 0
    assert list(tmp_path.iterdir()) == []


def test_cli_writes_the_named_size_to_the_named_file(tmp_path):
    result = run_cli("720p", "out.bin", cwd=tmp_path)

    assert result.returncode == 0
    assert (tmp_path / "out.bin").read_bytes() == build_edid("720p")
