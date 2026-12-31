from collections import ChainMap, OrderedDict, UserDict
from collections.abc import MutableSequence, Sequence
from enum import Enum
from shelve import Shelf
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


@pytest.mark.parametrize("mapping", (UserDict, ChainMap))
def test_deepfreeze_non_dict_mapping(mapping):
    assert cool.deepfreeze([mapping({"x": [1]})]) == (frozendict(x=(1,)),)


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


@pytest.mark.parametrize("base, o, converter, after", (
    (list, [65, 66], bytes, b"AB"),
    (set, {1}, tuple, (1,)),
))
def test_register_subclass(base, o, converter, after):
    class Sub(base):
        pass
    
    cool.register(Sub, converter)
    
    try:
        res = cool.deepfreeze(Sub(o))
    finally:
        cool.unregister(Sub)
    
    assert res == after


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
    
    # their copies share the data with them
    seq = MutableSeq([[1]])
    shelf = Shelf({})
    shelf["x"] = [1]
    
    for converters in (None, {MutableSeq: tuple, Shelf: frozendict}):
        cool.deepfreeze([seq, shelf], custom_converters=converters)
        
        assert seq[0] == [1]
        assert shelf["x"] == [1]


def test_enum(my_enum):
    assert cool.deepfreeze(my_enum) is my_enum


def test_get_items():
    with pytest.raises(TypeError):
        _cool.getItems(5)


def test_no_dict_and_hash(no_dict_and_hash):
    with pytest.raises(TypeError):
        cool.deepfreeze(no_dict_and_hash)


def test_deepfreeze_writable_memoryview():
    data = bytearray(b"ab")
    frozen = cool.deepfreeze({"payload": memoryview(data)})
    assert frozen == frozendict(payload=b"ab")
    # the frozen copy must not change when the original buffer does
    data[0] = ord("z")
    assert frozen["payload"] == b"ab"
    # a read-only view is already immutable and is kept as is
    readonly = memoryview(b"ab")
    assert cool.deepfreeze(readonly) is readonly
