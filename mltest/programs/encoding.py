"""Feature extraction: turn program inputs/outputs of any type into numeric vectors for ML."""
from __future__ import annotations

from typing import Any, Iterable, Sequence

from mltest.programs.catalog import LIST_PARAMS, BoolParam, FloatParam, IntParam, Param, StrParam

_LIST_WIDTH = 6
_STR_WIDTH = 6


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def list_features(xs: Sequence[Any]) -> list[float]:
    if not xs:
        return [0.0] * _LIST_WIDTH
    n = len(xs)
    if not all(_is_number(x) for x in xs):
        distinct = len({repr(x) for x in xs})
        return [float(n), 0.0, 0.0, sum(len(str(x)) for x in xs) / n, 0.0, float(n - distinct)]
    ascending = sum(xs[i] <= xs[i + 1] for i in range(n - 1)) / (n - 1) if n > 1 else 1.0
    return [float(n), float(min(xs)), float(max(xs)), sum(xs) / n, ascending, float(n - len(set(xs)))]


def str_features(s: str, literals: Sequence[str] = ()) -> list[float]:
    s = s if isinstance(s, str) else str(s)
    features = [float(len(s)), float(sum(c.isdigit() for c in s)), float(sum(c.isupper() for c in s)),
                float(sum(c.isalpha() for c in s)), float(sum(c.isspace() for c in s)),
                float(len(s) >= 2 and s == s[::-1])]
    features += [float(s == lit) for lit in literals]
    return features


def encode_inputs(params: Sequence[Param], inputs: tuple, moduli: Iterable[int] = ()) -> list[float]:
    """Raw values, string/list summaries, pairwise differences of numbers, divisibility by code constants."""
    moduli = tuple(moduli)
    features: list[float] = []
    numbers: list[float] = []
    for param, value in zip(params, inputs):
        if isinstance(param, (IntParam, FloatParam)):
            v = float(value) if _is_number(value) else 0.0
            features.append(v)
            if isinstance(param, IntParam) and isinstance(value, int):
                features.extend(float(value % m == 0) for m in moduli)
            else:
                features.extend(0.0 for _ in moduli)
            numbers.append(v)
        elif isinstance(param, BoolParam):
            features.append(float(bool(value)))
        elif isinstance(param, StrParam):
            features.extend(str_features(value, param.literals))
        elif isinstance(param, LIST_PARAMS):
            features.extend(list_features(list(value) if isinstance(value, (list, tuple)) else []))
        else:
            features.append(float(hash(repr(value)) % 1000))
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            features.append(numbers[i] - numbers[j])
    return features


def useful_moduli(constants: Iterable[Any]) -> tuple[int, ...]:
    """Constants in the code worth testing divisibility against (e.g. 4, 100, 400)."""
    return tuple(sorted({abs(c) for c in constants if isinstance(c, int) and not isinstance(c, bool)
                         and 2 <= abs(c) <= 1000}))


def program_features(program: Any, inputs: tuple) -> list[float]:
    """Input encoding plus equivalence-class membership: works for every adapter type."""
    return encode_inputs(program.params, inputs, useful_moduli(program.constants)) + program.partition.vector(inputs)


class OutputEncoder:
    """Fixed-width encoding of a program output (str labels one-hot encoded)."""

    def __init__(self) -> None:
        self.vocabulary: dict[str, int] = {}

    def fit(self, outputs: Iterable[Any]) -> "OutputEncoder":
        for output in outputs:
            key = self._label(output)
            if key is not None and key not in self.vocabulary and len(self.vocabulary) < 50:
                self.vocabulary[key] = len(self.vocabulary)
        return self

    @staticmethod
    def _label(output: Any) -> str | None:
        if isinstance(output, str):
            return output if len(output) <= 40 else None
        if isinstance(output, bool) or output is None:
            return repr(output)
        return None

    def transform(self, inputs: tuple, output: Any, error: str | None) -> list[float]:
        is_number = _is_number(output)
        is_list = isinstance(output, (list, tuple))
        features = [float(error is not None), float(output is None), float(output) if is_number else 0.0,
                    float(output is True), float(output is False)]

        one_hot = [0.0] * (len(self.vocabulary) + 1)  # last slot = unseen label
        label = self._label(output)
        if label is not None:
            one_hot[self.vocabulary.get(label, len(self.vocabulary))] = 1.0
        features += one_hot
        features += str_features(output)[:_STR_WIDTH] if isinstance(output, str) else [0.0] * _STR_WIDTH

        features += list_features(list(output)) if is_list else [0.0] * _LIST_WIDTH
        numeric_list = is_list and all(_is_number(x) for x in output)
        source = next((x for x in inputs if isinstance(x, list)), None)
        if numeric_list and source is not None and all(_is_number(x) for x in source):
            features += [float(len(output) - len(source)), float(sum(output) - sum(source))]
        else:
            features += [0.0, 0.0]
        numbers = [float(x) for x in inputs if _is_number(x)]
        if is_number and numbers:  # relation of the output to the numeric inputs
            features += [float(output) - max(numbers), float(output) - min(numbers)]
        else:
            features += [0.0, 0.0]
        return features
