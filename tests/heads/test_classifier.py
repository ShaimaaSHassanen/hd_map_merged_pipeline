"""Head-local per-class classifier — :class:`heads._classifier.PerClassClassifier`.

Independence at the parameter level is the property the active-learning fine-tuning
loop relies on: freezing all-except-one class must leave the chosen class trainable
and every other class frozen, without touching the head's queries / cross-attention or
the shared decoder. Also pins iteration order (declaration order) since the trainer's
named_subcomponents walk depends on it for the ``<head>/<class>.pt`` checkpoint layout.
"""
from __future__ import annotations

import torch

from heads._classifier import PerClassClassifier


def test_forward_returns_one_logit_tensor_per_class():
    classifier = PerClassClassifier(d_model=8, class_names=["a", "b"])
    queries = torch.randn(2, 4, 8)
    logits = classifier(queries)
    assert set(logits.keys()) == {"a", "b"}
    for name, t in logits.items():
        assert t.shape == (2, 4), f"class {name!r} has bad shape {t.shape}"


def test_freeze_all_except_freezes_other_classes():
    classifier = PerClassClassifier(d_model=8, class_names=["a", "b"])
    classifier.freeze_all_except("a")
    for name, sub in classifier.named_class_modules():
        for p in sub.parameters():
            assert p.requires_grad == (name == "a")


def test_freeze_all_except_unknown_class_raises():
    classifier = PerClassClassifier(d_model=8, class_names=["a", "b"])
    try:
        classifier.freeze_all_except("c")
    except KeyError:
        pass
    else:
        raise AssertionError("expected KeyError for unknown class")


def test_named_class_modules_yields_in_declaration_order():
    classifier = PerClassClassifier(d_model=8, class_names=["a", "b"])
    names = [name for name, _ in classifier.named_class_modules()]
    assert names == ["a", "b"]
