import random

import pytest

from bookbridge.chunking import decode_upload, split_text
from bookbridge.schemas import JobCreate


@pytest.mark.parametrize("limit", [1, 17, 200, 500, 700])
def test_lossless_offsets_and_bound(limit):
    rng = random.Random(1729)
    text = "第一章 起航\n\n" + "".join(rng.choice("甲乙丙。！？；\n abc🌊") for _ in range(5000)) + "\n第二章 归来\n尾声"
    chunks = split_text(text, limit)
    assert "".join(c["source"] for c in chunks) == text
    assert chunks[0]["start"] == 0 and chunks[-1]["end"] == len(text)
    assert all(0 < len(c["source"]) <= limit for c in chunks)
    assert all(c["source"] == text[c["start"]:c["end"]] for c in chunks)
    assert all(a["end"] == b["start"] for a, b in zip(chunks, chunks[1:]))


def test_chapter_and_paragraph_boundaries():
    text = "第一章 起航\n\n林舟踏上旅程。\n\n第二章 归来\n\n故事结束。"
    chunks = split_text(text, 200)
    assert [c["heading"] for c in chunks] == ["第一章 起航", "第二章 归来"]
    assert "".join(c["source"] for c in chunks) == text


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "gb18030"])
def test_upload_encoding(encoding):
    assert decode_upload("第一章 星河\n中文书籍".encode(encoding))[0] == "第一章 星河\n中文书籍"


@pytest.mark.parametrize("content", [b"a\x00b", b"\xff"])
def test_reject_invalid_files(content):
    with pytest.raises(ValueError):
        decode_upload(content)


def test_normalize_newlines_and_validate():
    assert JobCreate(text="\ufeff甲\r\n乙\r丙").text == "甲\n乙\n丙"
    for text in ["", "  \n", "\x00abc", "\ufeff"]:
        with pytest.raises(ValueError):
            JobCreate(text=text)
    with pytest.raises(ValueError):
        JobCreate(text="甲", glossary={"甲": ""})
    with pytest.raises(ValueError):
        JobCreate(text="甲", chunk_chars=701)


def test_million_character_source_is_fully_covered():
    text = ("风吹过河岸，旅人打开书页。\n\n" * 100000)[:1_000_000]
    chunks = split_text(text, 500)
    assert len(text) == 1_000_000
    assert "".join(c["source"] for c in chunks) == text
    assert all(len(c["source"]) <= 500 for c in chunks)
