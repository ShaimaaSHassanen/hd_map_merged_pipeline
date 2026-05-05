import pytest

from core.registry import register_dataset, registry


def test_register_and_lookup():
    @register_dataset("smoke_test_dataset_xyz123")
    class _D:
        pass

    assert registry.get_dataset("smoke_test_dataset_xyz123") is _D


def test_lookup_missing_raises_with_listing():
    with pytest.raises(KeyError) as ei:
        registry.get_dataset("does-not-exist")
    assert "Available" in str(ei.value)


def test_double_registration_different_class_rejects():
    @register_dataset("smoke_dup_xyz")
    class _D:
        pass

    with pytest.raises(ValueError):
        @register_dataset("smoke_dup_xyz")
        class _Other:
            pass
