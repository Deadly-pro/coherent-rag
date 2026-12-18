from coherent_rag.metrics import answer_correct, citation_supported
from coherent_rag.pipeline import parse
from coherent_rag.retrieve import RetrievedChunk
from coherent_rag.router import Router, Tier

R = [RetrievedChunk("a", "t", "h", 0.03), RetrievedChunk("b", "t", "h", 0.029)]


def dec(**kw):
    base = dict(question="q", retrieved=R, draft_answer="x", confidence=0.9, citation_ok=True)
    return Router().decide(**{**base, **kw})


def test_router_signals_in_order():
    assert dec().tier == Tier.WORKHORSE
    assert dec(draft_answer=None).reason == "no_draft"
    assert dec(flagged_unanswerable=True).reason == "abstain_accepted"
    from coherent_rag.router import RouterConfig
    assert Router(RouterConfig(escalate_on_abstain=True)).decide(question="q", retrieved=R, draft_answer="x", confidence=0.9, citation_ok=True, flagged_unanswerable=True).reason == "flagged_unanswerable"
    assert dec(confidence=0.3).reason == "low_confidence"
    assert dec(citation_ok=False).reason == "citation_check_failed"


def test_answer_correct():
    assert answer_correct("1,180 mm", "The reach is 1180 mm")
    assert not answer_correct("1,180 mm", "The reach is 1,250 mm")
    assert answer_correct("Marta Veskioja", "CEO: Marta Veskioja")
    assert not answer_correct(None, "anything")


def test_citation_supported():
    assert citation_supported("14.5 kg", ["| Maximum payload | 14.5 kg |"])
    assert not citation_supported("16 kg", ["| Maximum payload | 14.5 kg |"])
    assert not citation_supported("14.5 kg", [])


def test_parse_tolerates_prose_and_garbage():
    p = parse('sure!\n{"answer": "5", "cited_chunk_ids": ["a"], "confidence": 0.8, "answerable": true}')
    assert p["parsed"] and p["answer"] == "5" and p["cited"] == ["a"]
    assert not parse("no json here")["parsed"]


def test_gold_parenthetical_is_not_required():
    assert answer_correct("79 Nm (four M12 bolts)", "79 Nm")
    assert answer_correct("5 (range 1 to 10)", "The default is 5.")


def test_short_gold_answer_is_not_unscorable():
    from coherent_rag.metrics import answer_correct
    assert answer_correct("`U` key", "The `U` key opens the shell")
    assert not answer_correct("`U` key", "The F5 key")
