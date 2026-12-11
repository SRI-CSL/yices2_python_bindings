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
