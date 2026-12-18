from coherent_rag.ingest import chunk_text, ingest_directory
from coherent_rag.registry import Registry


def test_chunking_is_deterministic_and_bounded():
    text = "\n\n".join(f"para {i} " + "x" * 300 for i in range(10))
    a = chunk_text(text, 800, 120)
    assert a == chunk_text(text, 800, 120)
    assert all(len(c) <= 800 for c in a) and len(a) > 1


def test_oversize_block_is_split_with_overlap():
    assert len(chunk_text("y" * 2000, 800, 120)) == 3


def test_reingest_unchanged_then_edit(tmp_path):
    d = tmp_path / "c"; d.mkdir()
    (d / "a.md").write_text("# A\n\nlimit is 10 kg\n\nother text")
    with Registry(tmp_path / "r.sqlite") as r:
        assert ingest_directory(r, d).changed_chunks == 1
        assert ingest_directory(r, d).changed_chunks == 0
        (d / "a.md").write_text("# A\n\nlimit is 12 kg\n\nother text")
        assert ingest_directory(r, d).changed_chunks == 1


def test_heading_stays_with_its_block():
    text = "intro\n\n## Heading\n\n" + "z" * 790
    assert any(c.startswith("## Heading") for c in chunk_text(text, 800, 120))
