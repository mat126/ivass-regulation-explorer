import re


def test_patterns_compile_and_cover_topics(cfg):
    topics = {m["id"] for m in cfg.taxonomy["macro_topics"]}
    for topic, levels in cfg.keywords["topics"].items():
        assert topic in topics
        assert set(levels) <= set(cfg.settings["classification"]["weights"])
        for p in sum(levels.values(), []):
            re.compile(p)
    # every topic except "other" can be reached by keywords
    assert topics - set(cfg.keywords["topics"]) == {"other"}


def test_shared_ids_match_eiopa_names(cfg):
    shared = {m["id"] for m in cfg.taxonomy["macro_topics"] if m["shared_with_eiopa"]}
    assert {"governance", "investments", "own_funds", "insurance_distribution", "reporting", "other"} <= shared
