"""The licence rule, as a test rather than a promise in a README.

A copyleft weight file in a public MIT repo is expensive to undo and easy to
miss, so Hiss names every model's licence and this test refuses the ones that
would change the terms of the project.
"""

from __future__ import annotations

from hiss.models import MODELS

FORBIDDEN = ("AGPL", "GPL-3", "GPLv3", "SSPL", "CC-BY-NC", "noncommercial")


def test_every_model_states_a_permissive_licence():
    for key, spec in MODELS.items():
        assert spec.licence, f"{key} has no licence recorded"
        for bad in FORBIDDEN:
            assert bad.lower() not in spec.licence.lower(), f"{key} is {spec.licence}"


def test_every_model_says_where_it_comes_from():
    for spec in MODELS.values():
        assert spec.url.startswith("https://")
        assert spec.source
        assert spec.about
