import unittest

from yices.Types import Types
from yices.Yices import Yices
from yices.YicesException import YicesException

# pylint: disable=E0401
from .utils import library_has_macro_fix


class TestTypeMacros(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # checked here, not by a decorator, so that merely importing this module does not run the probe
        if not library_has_macro_fix():
            raise unittest.SkipTest('needs a libyices with the type macro fixes of SRI-CSL/yices2#758')

    def setUp(self):
        Yices.init()
        self.int_t = Types.int_type()
        self.bool_t = Types.bool_type()

    def tearDown(self):
        Yices.exit()

    def make_pair(self):
        v0, v1 = Types.type_variable(0), Types.type_variable(1)
        return Types.type_macro('ppair', [v0, v1], Types.new_tuple_type([v0, v1]))

    def test_constructor(self):
        lst = Types.type_constructor('plist', 1)
        self.assertEqual(Types.get_macro_by_name('plist'), lst)
        i1 = Types.instance_type(lst, [self.int_t])
        self.assertEqual(Types.instance_type(lst, [self.int_t]), i1)
        self.assertNotEqual(Types.instance_type(lst, [self.bool_t]), i1)
        self.assertIsNone(Types.get_macro_by_name('nope'))

    def test_macro(self):
        pair = self.make_pair()
        self.assertEqual(Types.instance_type(pair, [self.int_t, self.bool_t]),
                         Types.new_tuple_type([self.int_t, self.bool_t]))

    def test_errors(self):
        lst = Types.type_constructor('plist', 1)
        with self.assertRaises(YicesException):
            Types.instance_type(lst, [self.int_t, self.bool_t])
        with self.assertRaises(YicesException):
            Types.instance_type(lst, [])
        with self.assertRaises(YicesException):
            Types.type_constructor('zero', 0)
        with self.assertRaises(YicesException):
            Types.type_macro('novars', [], self.int_t)
        with self.assertRaises(YicesException):
            Types.delete_type_macro(-5)
        # uint32 arguments must not wrap around (2**32 + 1 would silently be arity 1)
        for bad in (-1, 2**32, 2**32 + 1):
            with self.assertRaises(YicesException):
                Types.type_variable(bad)
            with self.assertRaises(YicesException):
                Types.type_constructor('wrapped', bad)
        self.assertIsNone(Types.get_macro_by_name('wrapped'))

    def test_shadowed_name(self):
        old = Types.type_constructor('plist', 1)
        new = Types.type_constructor('plist', 1)
        self.assertNotEqual(old, new)
        self.assertEqual(Types.get_macro_by_name('plist'), new)
        # deleting the shadowed macro does not unbind the name of the newer one
        Types.delete_type_macro(old)
        self.assertEqual(Types.get_macro_by_name('plist'), new)

    def test_delete(self):
        lst = Types.type_constructor('plist', 1)
        i1 = Types.instance_type(lst, [self.int_t])
        Types.delete_type_macro(lst)
        self.assertIsNone(Types.get_macro_by_name('plist'))
        with self.assertRaises(YicesException):
            Types.instance_type(lst, [self.int_t])
        with self.assertRaises(YicesException):
            Types.delete_type_macro(lst)
        self.assertEqual(Types.to_string(i1, 80, 1, 0), '(plist int)')

    def test_remove_name(self):
        pair = self.make_pair()
        Types.remove_type_macro_name('ppair')
        self.assertIsNone(Types.get_macro_by_name('ppair'))
        self.assertEqual(Types.instance_type(pair, [self.int_t, self.bool_t]),
                         Types.new_tuple_type([self.int_t, self.bool_t]))
        Types.remove_type_macro_name('unknown')


class TestTypeMacroArguments(unittest.TestCase):
    """Arguments that are refused before the library sees them, so that these tests run with any libyices."""

    def setUp(self):
        Yices.init()

    def tearDown(self):
        Yices.exit()

    def test_names(self):
        """A name that is not a str crashed the process (None) or was registered under another name (bytes, int)."""
        v = Types.type_variable(0)
        for bad in (None, b'abc', 5, 1.5):
            for call in (lambda: Types.type_constructor(bad, 1),
                         lambda: Types.type_macro(bad, [v], v),
                         lambda: Types.get_macro_by_name(bad),
                         lambda: Types.remove_type_macro_name(bad)):
                with self.assertRaises(TypeError, msg=repr(bad)):
                    call()
        # the C string ends at a NUL character: the name would be cut
        for bad in ('a\0b', '\0'):
            for call in (lambda: Types.type_constructor(bad, 1),
                         lambda: Types.type_macro(bad, [v], v),
                         lambda: Types.get_macro_by_name(bad),
                         lambda: Types.remove_type_macro_name(bad)):
                with self.assertRaises(YicesException, msg=repr(bad)):
                    call()
        self.assertIsNone(Types.get_macro_by_name('a'))
        self.assertIsNone(Types.get_macro_by_name('b'))

    def test_ids_do_not_wrap_around(self):
        """ctypes would wrap 2**32 + id around to id: delete_type_macro(2**32) deleted the macro 0."""
        int_t = Types.int_type()
        v = Types.type_variable(0)
        for bad in (2**31, 2**32, 2**32 + 1, -2**31 - 1):
            for call in (lambda: Types.delete_type_macro(bad),
                         lambda: Types.instance_type(bad, [int_t]),
                         lambda: Types.instance_type(0, [bad]),
                         lambda: Types.type_macro('wrapped_m', [bad], v),
                         lambda: Types.type_macro('wrapped_m', [v], bad)):
                with self.assertRaises(YicesException, msg=bad):
                    call()
        self.assertIsNone(Types.get_macro_by_name('wrapped_m'))
        for bad in (1.0, None, '3'):
            with self.assertRaises(TypeError, msg=repr(bad)):
                Types.delete_type_macro(bad)
            with self.assertRaises(TypeError, msg=repr(bad)):
                Types.instance_type(0, [bad])
