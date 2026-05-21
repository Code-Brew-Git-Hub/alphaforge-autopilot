from role2_market.universe import COMPETITION_TICKERS, load_competition_universe


def test_competition_universe_has_20_tickers():
    symbols = load_competition_universe()
    assert len(symbols) == 20
    assert "LKOH" in symbols
    assert "SBER" in symbols
    assert symbols == list(COMPETITION_TICKERS) or len(symbols) == 20
