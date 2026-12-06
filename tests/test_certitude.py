"""Tests des formules de facteurs de certitude (MYCIN)."""

import pytest

from app.expert.certitude import cf_conclusion, cf_conjonction, cf_disjonction, combiner


def test_deux_positifs_se_renforcent():
    # 0.6 + 0.5 x (1 - 0.6) = 0.8
    assert combiner(0.6, 0.5) == pytest.approx(0.8)


def test_deux_negatifs_se_renforcent():
    # -0.6 + -0.5 x (1 - 0.6) = -0.8
    assert combiner(-0.6, -0.5) == pytest.approx(-0.8)


def test_signes_opposes():
    # (0.8 - 0.4) / (1 - 0.4) = 0.6667
    assert combiner(0.8, -0.4) == pytest.approx(0.4 / 0.6)
    assert combiner(-0.4, 0.8) == pytest.approx(0.4 / 0.6)


def test_contradiction_totale_donne_zero():
    assert combiner(1.0, -1.0) == 0.0


def test_combinaison_commutative():
    for a, b in [(0.3, 0.7), (-0.2, -0.9), (0.5, -0.3)]:
        assert combiner(a, b) == pytest.approx(combiner(b, a))


def test_combinaison_reste_dans_les_bornes():
    assert combiner(1.0, 1.0) == 1.0
    assert combiner(-1.0, -1.0) == -1.0


def test_zero_est_neutre():
    assert combiner(0.0, 0.7) == pytest.approx(0.7)
    assert combiner(0.0, -0.7) == pytest.approx(-0.7)


def test_conjonction_disjonction_conclusion():
    assert cf_conjonction([0.9, 0.4, 0.7]) == 0.4
    assert cf_disjonction([0.9, 0.4, 0.7]) == 0.9
    assert cf_conclusion(0.8, 0.5) == pytest.approx(0.4)
