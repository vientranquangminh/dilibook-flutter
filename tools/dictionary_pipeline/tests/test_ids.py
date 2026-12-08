from dilibook_dict.ids import entry_key, int_id, source_id


def test_source_id_is_stable():
    assert source_id("bank", "noun", "A sum of money.") == source_id("bank", "noun", "A sum of money.")
    assert source_id("bank", "noun", "A sum of money.") == source_id("bank", "noun", "a  sum of money")


def test_source_id_differs_by_pos():
    assert source_id("bank", "noun", "to rely") != source_id("bank", "verb", "to rely")


def test_int_id_fits_signed_64_bit():
    assert 0 <= int_id("x") < 2**63


def test_entry_key():
    assert entry_key("bank", "noun") == "bank|noun"
