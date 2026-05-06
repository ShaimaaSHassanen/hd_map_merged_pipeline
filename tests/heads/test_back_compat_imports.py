"""Lock the back-compat invariant for PR-3a's relocations.

PR-3a moved ``PerClassClassifier``, ``bev_pixel_to_utm`` and ``elements_from_mask`` from
``branches/ground/heads/`` to the new top-level ``src/heads/`` package. The legacy modules
re-export the new canonical homes for back-compat through PR-3b. PR-3c will delete the
legacy directory; until then, the two import paths must resolve to the **same** object.

If a future refactor accidentally diverges them (e.g. someone copy-pastes a fix into
``heads/_classifier.py`` but forgets the re-export shim), these tests fail loudly.
"""
from __future__ import annotations


def test_per_class_classifier_old_and_new_paths_resolve_to_same_class():
    from branches.ground.heads._classifier import PerClassClassifier as legacy
    from heads._classifier import PerClassClassifier as canonical

    assert legacy is canonical


def test_bev_pixel_to_utm_old_and_new_paths_resolve_to_same_function():
    from branches.ground.heads.base import bev_pixel_to_utm as legacy
    from heads._bev_utils import bev_pixel_to_utm as canonical

    assert legacy is canonical


def test_elements_from_mask_old_and_new_paths_resolve_to_same_function():
    from branches.ground.heads.base import elements_from_mask as legacy
    from heads._bev_utils import elements_from_mask as canonical

    assert legacy is canonical


def test_ground_head_static_method_resolves_to_canonical_bev_pixel_to_utm():
    """``GroundHead.bev_pixel_to_utm`` is set via ``staticmethod(bev_pixel_to_utm)`` from heads._bev_utils.

    Class-attribute access on a ``staticmethod`` returns the wrapped function via the descriptor
    protocol. We compare to the canonical function so a future refactor that re-binds the
    attribute to a different (or stale) implementation fails this test.
    """
    from branches.ground.heads.base import GroundHead
    from heads._bev_utils import bev_pixel_to_utm as canonical

    assert GroundHead.bev_pixel_to_utm is canonical


def test_legacy_classifier_module_reexports_in_dunder_all():
    """The legacy shim module's ``__all__`` still lists the symbol — guards against a typo
    in the re-export."""
    import branches.ground.heads._classifier as legacy_mod

    assert "PerClassClassifier" in legacy_mod.__all__


def test_canonical_modules_advertise_their_public_api():
    """The new canonical modules' ``__all__`` lists the moved symbols — guards against an
    accidental re-org of the new package's public surface."""
    import heads._bev_utils as bev_utils_mod
    import heads._classifier as classifier_mod

    assert "PerClassClassifier" in classifier_mod.__all__
    assert {"bev_pixel_to_utm", "elements_from_mask"} <= set(bev_utils_mod.__all__)
