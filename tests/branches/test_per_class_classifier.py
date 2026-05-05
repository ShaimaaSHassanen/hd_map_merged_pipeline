"""PerClassClassifier — per-class independent weights, freeze-all-except, add_class."""
import torch

from branches.ground.heads._classifier import PerClassClassifier


def test_independent_weights_no_softmax_coupling():
    clf = PerClassClassifier(in_channels=8, class_names=["solid", "dashed"])
    features = torch.randn(2, 8, 4, 4)
    out_before = clf(features)

    # Perturb one class's weights; the other class's outputs must not change.
    with torch.no_grad():
        clf._heads["solid"].weight.add_(torch.randn_like(clf._heads["solid"].weight))

    out_after = clf(features)

    # Solid output changes; dashed output does not (independent weights, no softmax).
    assert not torch.allclose(out_before["solid"], out_after["solid"])
    assert torch.allclose(out_before["dashed"], out_after["dashed"])


def test_add_class_appends_with_fresh_weights():
    clf = PerClassClassifier(in_channels=8, class_names=["solid"])
    assert clf.class_names == ["solid"]
    clf.add_class("dashed")
    assert clf.class_names == ["solid", "dashed"]
    # Calling forward includes the new class.
    out = clf(torch.randn(1, 8, 4, 4))
    assert "dashed" in out


def test_freeze_all_except_only_unfreezes_target():
    clf = PerClassClassifier(in_channels=8, class_names=["solid", "dashed", "stop_line"])
    clf.freeze_all_except("dashed")
    for name, head in clf._heads.items():
        for p in head.parameters():
            assert p.requires_grad == (name == "dashed"), f"{name}: expected requires_grad={name == 'dashed'}, got {p.requires_grad}"


def test_double_register_class_raises():
    clf = PerClassClassifier(in_channels=8, class_names=["solid"])
    try:
        clf.add_class("solid")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError on duplicate class")
