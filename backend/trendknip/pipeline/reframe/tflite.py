"""Read a TensorFlow Lite network and rewrite it as ONNX.

Google publishes its face models in the TensorFlow Lite format. Its own runtimes for that
format report usage to Google, so the app runs the models with ONNX Runtime, which it
already ships for speech. The networks are small and simple: this covers exactly the
operations they use, and refuses anything else.

Both formats are thin wrappers around tables: TensorFlow Lite uses FlatBuffers (schema.fbs
in the TensorFlow sources) and ONNX uses Protocol Buffers (onnx.proto). The numbers below
are positions of fields in those two files.

TensorFlow Lite stores images as height, width, channels, and ONNX wants the channels
first. So everything with four dimensions is turned around, and turned back only where the
order of the values matters.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

import numpy as np

NHWC_TO_NCHW = (0, 3, 1, 2)
NCHW_TO_NHWC = (0, 2, 3, 1)

_DTYPES = {0: "<f4", 1: "<f2", 2: "<i4"}
_PADDING = {0: "SAME_UPPER", 1: "VALID"}

_ADD, _CONCAT, _CONV, _DEPTHWISE, _DEQUANTIZE = 0, 2, 3, 4, 6
_LOGISTIC, _MAX_POOL, _RELU, _RESHAPE, _PAD, _PRELU = 14, 17, 19, 22, 34, 54


class UnsupportedModel(ValueError):
    """The network uses something this converter does not know."""


# --------------------------------------------------------------------------
# FlatBuffers
# --------------------------------------------------------------------------


class _Table:
    def __init__(self, data: bytes, position: int) -> None:
        self.data = data
        self.position = position
        self.fields = position - self._number("i", position)

    def _number(self, kind: str, position: int) -> int:
        return struct.unpack_from(f"<{kind}", self.data, position)[0]

    def _field(self, index: int) -> int | None:
        entry = 4 + 2 * index
        if entry >= self._number("H", self.fields):
            return None
        offset = self._number("H", self.fields + entry)
        return self.position + offset if offset else None

    def number(self, index: int, kind: str = "i", default: int = 0) -> int:
        field = self._field(index)
        return default if field is None else self._number(kind, field)

    def _target(self, field: int) -> int:
        return field + self._number("I", field)

    def table(self, index: int) -> _Table | None:
        field = self._field(index)
        return None if field is None else _Table(self.data, self._target(field))

    def tables(self, index: int) -> list[_Table]:
        field = self._field(index)
        if field is None:
            return []
        start = self._target(field)
        items = range(start + 4, start + 4 + 4 * self._number("I", start), 4)
        return [_Table(self.data, self._target(item)) for item in items]

    def array(self, index: int, dtype: str) -> np.ndarray:
        field = self._field(index)
        if field is None:
            return np.empty(0, dtype)
        start = self._target(field)
        return np.frombuffer(self.data, dtype, self._number("I", start), start + 4)


# --------------------------------------------------------------------------
# Protocol Buffers
# --------------------------------------------------------------------------


def _varint(value: int) -> bytes:
    value &= (1 << 64) - 1
    result = bytearray()
    while value > 0x7F:
        result.append(value & 0x7F | 0x80)
        value >>= 7
    result.append(value)
    return bytes(result)


def _int(field: int, value: int) -> bytes:
    return _varint(field << 3) + _varint(value)


def _bytes(field: int, value: bytes | str) -> bytes:
    data = value.encode() if isinstance(value, str) else value
    return _varint(field << 3 | 2) + _varint(len(data)) + data


def _attribute(name: str, value: int | str | Sequence[int]) -> bytes:
    if isinstance(value, int):
        content = _int(3, value) + _int(20, 2)
    elif isinstance(value, str):
        content = _bytes(4, value) + _int(20, 3)
    else:
        content = b"".join(_int(8, item) for item in value) + _int(20, 7)
    return _bytes(5, _bytes(1, name) + content)


def _tensor(name: str, values: np.ndarray) -> bytes:
    kind = {"f": 1, "i": 7}[values.dtype.kind]
    values = values.astype("<f4" if kind == 1 else "<i8")
    dims = b"".join(_int(1, size) for size in values.shape)
    return dims + _int(2, kind) + _bytes(8, name) + _bytes(9, values.tobytes())


def _value(name: str, shape: Sequence[int]) -> bytes:
    dims = b"".join(_bytes(1, _int(1, size)) for size in shape)
    return _bytes(1, name) + _bytes(2, _bytes(1, _int(1, 1) + _bytes(2, dims)))


# --------------------------------------------------------------------------
# Conversion
# --------------------------------------------------------------------------


class _Converter:
    def __init__(self, data: bytes) -> None:
        model = _Table(data, struct.unpack_from("<I", data)[0])
        self.buffers = model.tables(4)
        self.codes = [max(code.number(0, "b"), code.number(3)) for code in model.tables(1)]
        (graph,) = model.tables(2)
        self.tensors = graph.tables(0)
        self.inputs = graph.array(1, "<i4")
        self.outputs = graph.array(2, "<i4")
        self.operators = graph.tables(3)

        self.constants: dict[int, np.ndarray] = {}
        self.nodes: list[bytes] = []
        self.initializers: list[bytes] = []

    def shape(self, tensor: int) -> tuple[int, ...]:
        return tuple(int(size) for size in self.tensors[tensor].array(0, "<i4"))

    def constant(self, tensor: int) -> np.ndarray | None:
        if tensor not in self.constants:
            table = self.tensors[tensor]
            content = self.buffers[table.number(2, "I")].array(0, "u1")
            if not content.size:
                return None
            dtype = _DTYPES[table.number(1, "b")]
            self.constants[tensor] = np.frombuffer(content.tobytes(), dtype).reshape(
                self.shape(tensor)
            )
        return self.constants[tensor]

    def add(self, name: str, inputs: list[str], output: str, **attributes: object) -> None:
        self.nodes.append(
            b"".join(_bytes(1, item) for item in inputs)
            + _bytes(2, output)
            + _bytes(4, name)
            + b"".join(_attribute(key, value) for key, value in attributes.items())  # type: ignore[arg-type]
        )

    def store(self, name: str, values: np.ndarray) -> str:
        self.initializers.append(_tensor(name, values))
        return name

    def convert(self) -> bytes:
        for index, operator in enumerate(self.operators):
            self._operator(
                self.codes[operator.number(0, "I")],
                [int(i) for i in operator.array(1, "<i4")],
                int(operator.array(2, "<i4")[0]),
                operator.table(4),
                f"c{index}",
            )
        graph = (
            b"".join(_bytes(1, node) for node in self.nodes)
            + _bytes(2, "face")
            + b"".join(_bytes(5, tensor) for tensor in self.initializers)
            + b"".join(_bytes(11, self._described(tensor)) for tensor in self.inputs)
            + b"".join(_bytes(12, self._described(tensor)) for tensor in self.outputs)
        )
        return _int(1, 8) + _bytes(7, graph) + _bytes(8, _int(2, 13))

    def _described(self, tensor: int) -> bytes:
        shape = self.shape(tensor)
        if len(shape) == 4:
            shape = tuple(shape[axis] for axis in NHWC_TO_NCHW)
        return _value(f"t{tensor}", shape)

    def _operator(
        self, code: int, inputs: list[int], output: int, options: _Table | None, name: str
    ) -> None:
        source, target = f"t{inputs[0]}", f"t{output}"

        def option(index: int, kind: str = "b") -> int:
            return options.number(index, kind) if options else 0

        if code == _DEQUANTIZE:
            stored = self.constant(inputs[0])
            if stored is None:
                raise UnsupportedModel("Only stored values can be converted to float32.")
            self.constants[output] = stored.astype(np.float32)
        elif code in (_CONV, _DEPTHWISE):
            weights, bias = self.constant(inputs[1]), self.constant(inputs[2])
            if weights is None or bias is None:
                raise UnsupportedModel("The weights of a convolution are missing.")
            # The options of a depthwise convolution have one more field in the middle.
            self._refuse_activation(option(4 if code == _DEPTHWISE else 3))
            groups = weights.shape[3] if code == _DEPTHWISE else 1
            order = (3, 0, 1, 2) if code == _DEPTHWISE else NHWC_TO_NCHW
            kernel = self.store(f"{name}w", weights.transpose(order))
            self.add(
                "Conv",
                [source, kernel, self.store(f"{name}b", bias)],
                target,
                auto_pad=_PADDING[option(0)],
                strides=[option(2, "i"), option(1, "i")],
                group=groups,
            )
        elif code == _MAX_POOL:
            self._refuse_activation(option(5))
            self.add(
                "MaxPool",
                [source],
                target,
                auto_pad=_PADDING[option(0)],
                strides=[option(2, "i"), option(1, "i")],
                kernel_shape=[option(4, "i"), option(3, "i")],
            )
        elif code == _ADD:
            self._refuse_activation(option(0))
            self.add("Add", [f"t{item}" for item in inputs], target)
        elif code == _RELU:
            self.add("Relu", [source], target)
        elif code == _LOGISTIC:
            self.add("Sigmoid", [source], target)
        elif code == _PRELU:
            slope = self.constant(inputs[1])
            if slope is None or slope.ndim != 3:
                raise UnsupportedModel("This PReLU has no slope per channel.")
            self.add("PRelu", [source, self.store(f"{name}s", slope.transpose(2, 0, 1))], target)
        elif code == _PAD:
            amounts = self.constant(inputs[1])
            if amounts is None or amounts.shape != (4, 2):
                raise UnsupportedModel("Only images can be padded.")
            pads = amounts[list(NHWC_TO_NCHW)].T.ravel()
            self.add("Pad", [source, self.store(f"{name}p", pads)], target)
        elif code == _RESHAPE:
            if len(self.shape(inputs[0])) == 4:
                self.add("Transpose", [source], f"{name}t", perm=NCHW_TO_NHWC)
                source = f"{name}t"
            shape = self.shape(output)
            if len(shape) == 4:
                raise UnsupportedModel("A reshape cannot give an image.")
            self.add("Reshape", [source, self.store(f"{name}r", np.array(shape))], target)
        elif code == _CONCAT:
            if len(self.shape(output)) == 4:
                raise UnsupportedModel("Images cannot be joined.")
            self._refuse_activation(option(1))
            self.add("Concat", [f"t{item}" for item in inputs], target, axis=option(0, "i"))
        else:
            raise UnsupportedModel(f"Operation {code} is not supported.")

    def _refuse_activation(self, activation: int) -> None:
        if activation:
            raise UnsupportedModel("A combined activation is not supported.")


def to_onnx(data: bytes) -> bytes:
    """Convert a network. Its input becomes channels first; outputs keep their order."""
    return _Converter(data).convert()
