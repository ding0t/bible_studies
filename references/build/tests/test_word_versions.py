import word_versions


def test_revisions_of_one_version_share_a_vote():
    verse = {"KJV": "bowels", "Geneva": "bowels", "NKJV": "bowels", "LITV": "bowels", "NIV": "stomach", "CSB": "stomach"}
    assert [(word, n, versions) for word, n, versions in word_versions.votes([verse])] == [("stomach", 2, 2), ("bowels", 1, 4)]


def test_the_forms_of_a_word_are_counted_together():
    assert word_versions.votes([{"NIV": "troubled", "CSB": "trouble", "NLT": "stirred"}])[0][1:] == (2, 2)


def test_a_meaning_is_measured_by_the_votes_it_covers():
    found = [("dry", 3, 3), ("parched", 1, 1), ("ruin", 4, 4)]
    nearness = {("to dry up", "parched"): .9}
    like = lambda a, b: nearness.get((a, b))
    assert word_versions.share("to dry up", found, like, .8) == .5
    assert word_versions.share("to lay waste, ruin", found, like, .8) == .5
