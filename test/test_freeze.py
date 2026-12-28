from collections import OrderedDict
from collections.abc import MutableSequence, Sequence
from enum import Enum
from types import MappingProxyType

import frozendict as cool
import pytest
from array import array
from frozendict import FreezeError, FreezeWarning
from frozendict import cool as _cool
from frozendict import frozendict


class A:
    def __init__(self, x):
        self.x = x


class NoDictAndHash:
    __slots__ = (
        "x",
    )
    
    def __init__(self, x):
        self.x = x
    
    def __hash__(self):
        raise TypeError()


class BaseSeq(Sequence):

    def __init__(self, seq):
        self._items = list(seq)
        
    def __getitem__(self, i):
        return self._items[i]
    
    def __len__(self):
        return len(self._items)    


class FrozenSeqA(BaseSeq):
    pass


class FrozenSeqB(BaseSeq):
    pass


class MutableSeq(BaseSeq, MutableSequence):
    
    def __delitem__(self, i):
        del self._items[i]
    
    def __setitem__(self, i, v):
        self._items[i] = v
        
    def insert(self, index, value):
        self._items.insert(index, value)


def custom_a_converter(a):
    return frozendict(**a.__dict__, y="mbuti")


def custom_inverse_converter(o):
    return dict(**o, y="mbuti")


class ByteValues(list):
    pass


class DictSubclass(dict):
    pass


class SetSubclass(set):
    pass


class BytearraySubclass(bytearray):
    pass


class TupleSubclass(tuple):
    pass


def custom_dict(o):
    return (
        "custom-dict",
        tuple(
            (key, cool.deepfreeze(value))
            for key, value in o.items()
        ),
    )


def custom_set(o):
    return (
        "custom-set",
        frozenset(cool.deepfreeze(x) for x in o),
    )


def custom_bytearray(o):
    return ("custom-bytearray", bytes(o))


@pytest.fixture
def before_cure_inverse():
    return [frozendict(a={1: 2})]


@pytest.fixture
def after_cure_inverse():
    return (frozendict(a=frozendict({1: 2}), y="mbuti"), )


@pytest.fixture
def no_cure_inverse():
    return (frozendict(a=frozendict({1: 2})), )


@pytest.fixture
def a():
    a = A(3)
    
    return a


@pytest.fixture
def no_dict_and_hash():
    res = NoDictAndHash(3)
    
    return res


@pytest.fixture
def before_cure(a):
    return {"x": [
        5, 
        frozendict(y = {5, "b", memoryview(b"b")}), 
        array("B", (0, 1, 2)), 
        OrderedDict(a=bytearray(b"a")),
        MappingProxyType({2: []}),
        a
    ]}
    

@pytest.fixture
def after_cure():
    return frozendict(x = (
        5, 
        frozendict(y = frozenset({5, "b", memoryview(b"b")})), 
        (0, 1, 2), 
        frozendict(a = b'a'),
        MappingProxyType({2: ()}),
        frozendict(x = 3),
    ))


@pytest.fixture
def after_cure_a(a):
    return custom_a_converter(a)


@pytest.fixture
def my_enum():
    Color = Enum('Color', ['RED', 'GREEN', 'BLUE'])
    # noinspection PyUnresolvedReferences
    return Color.RED


def test_deepfreeze(before_cure, after_cure):
    assert cool.deepfreeze(before_cure) == after_cure


def test_deepfreeze_object_attributes():
    obj = A([{'nested': [1, 2]}])
    frozen = cool.deepfreeze(obj)
    assert frozen == frozendict(x=(frozendict(nested=(1, 2)),))
    assert isinstance(hash(frozen), int)
    obj.x[0]['nested'].append(3)
    assert frozen['x'][0]['nested'] == (1, 2)


def test_deepfreeze_object_attributes_custom_converter():
    obj = A([1, 2])
    assert cool.deepfreeze(
        obj, custom_converters={list: frozenset}
    ) == frozendict(x=frozenset({1, 2}))


def test_register_bad_to_convert():
    with pytest.raises(ValueError):
        # noinspection PyTypeChecker
        cool.register(5, 7)


def test_register_bad_converter():
    with pytest.raises(ValueError):
        # noinspection PyTypeChecker
        cool.register(frozendict, 7)


def test_unregister_not_present():
    with pytest.raises(FreezeError):
        cool.unregister(frozendict)


def test_deepfreeze_bad_custom_converters_key(before_cure):
    with pytest.raises(ValueError):
        # noinspection PyTypeChecker
        cool.deepfreeze(before_cure, custom_converters={7: 7})


def test_deepfreeze_bad_custom_converters_val(before_cure):
    with pytest.raises(ValueError):
        # noinspection PyTypeChecker
        cool.deepfreeze(before_cure, custom_converters={frozendict: 7})


def test_deepfreeze_bad_custom_inverse_converters_key(before_cure):
    with pytest.raises(ValueError):
        # noinspection PyTypeChecker
        cool.deepfreeze(before_cure, custom_inverse_converters={7: 7})


def test_deepfreeze_bad_custom_inverse_converters_val(before_cure):
    with pytest.raises(ValueError):
        # noinspection PyTypeChecker
        cool.deepfreeze(
            before_cure,
            custom_inverse_converters = {frozendict: 7}
        )


def test_register_custom(a):
    cool.register(A, custom_a_converter)
    assert cool.deepfreeze(a) == custom_a_converter(a)
    cool.unregister(A)
    assert cool.deepfreeze(a) == frozendict(a.__dict__)
    
    
def test_deepfreeze_custom(a):
    assert cool.deepfreeze(
        a,
        custom_converters={A: custom_a_converter}
    ) == custom_a_converter(a)


def test_deepfreeze_inverse(before_cure_inverse, after_cure_inverse):
    assert cool.deepfreeze(
        before_cure_inverse,
        custom_inverse_converters={frozendict: custom_inverse_converter}
    ) == after_cure_inverse


def test_register_inverse(
    before_cure_inverse,
    after_cure_inverse,
    no_cure_inverse,
):
    with pytest.warns(FreezeWarning):
        cool.register(
            frozendict,
            custom_inverse_converter,
            inverse=True
        )
    
    assert cool.deepfreeze(before_cure_inverse) == after_cure_inverse
    
    cool.unregister(frozendict, inverse=True)
    
    assert cool.deepfreeze(before_cure_inverse) == no_cure_inverse


def test_prefer_forward():
    assert isinstance(
        cool.deepfreeze(
            [FrozenSeqA((0, 1, 2))],
            custom_converters={FrozenSeqA: FrozenSeqB},
            custom_inverse_converters={FrozenSeqA: MutableSeq}
            )[0],
        FrozenSeqB
        )


def test_original_immutate():
    unfrozen = {
        "int": 1,
        "nested": {"int": 1},
    }

    cool.deepfreeze(unfrozen)
    
    assert type(unfrozen["nested"]) is dict


def test_enum(my_enum):
    assert cool.deepfreeze(my_enum) is my_enum


def test_get_items():
    with pytest.raises(TypeError):
        _cool.getItems(5)


def test_no_dict_and_hash(no_dict_and_hash):
    with pytest.raises(TypeError):
        cool.deepfreeze(no_dict_and_hash)


def test_deepfreeze_registered_list_subclass():
    cool.register(ByteValues, bytes)

    try:
        assert cool.deepfreeze(
            ByteValues([65, 66])
        ) == b"AB"
        assert cool.deepfreeze(
            {"x": ByteValues([65, 66])}
        ) == frozendict(x=b"AB")
    finally:
        cool.unregister(ByteValues)


def test_deepfreeze_registered_dict_subclass():
    cool.register(DictSubclass, custom_dict)

    try:
        assert cool.deepfreeze(
            DictSubclass(a=[1, 2])
        ) == ("custom-dict", (("a", (1, 2)),))
    finally:
        cool.unregister(DictSubclass)


def test_deepfreeze_registered_set_subclass():
    cool.register(SetSubclass, custom_set)

    try:
        assert cool.deepfreeze(
            SetSubclass({1, 2})
        ) == ("custom-set", frozenset({1, 2}))
    finally:
        cool.unregister(SetSubclass)


def test_deepfreeze_registered_bytearray_subclass():
    cool.register(BytearraySubclass, custom_bytearray)

    try:
        assert cool.deepfreeze(
            BytearraySubclass(b"AB")
        ) == ("custom-bytearray", b"AB")
    finally:
        cool.unregister(BytearraySubclass)


def test_deepfreeze_registered_tuple_subclass():
    cool.register(TupleSubclass, frozenset)

    try:
        assert cool.deepfreeze(
            TupleSubclass(([1, 2], 3))
        ) == frozenset({(1, 2), 3})
    finally:
        cool.unregister(TupleSubclass)
