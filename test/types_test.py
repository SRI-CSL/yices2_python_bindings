import unittest

from unittest import mock

import yices_api as yapi

from yices.Types import Types
from yices.Yices import Yices
from yices.YicesException import YicesException

# pylint: disable=E0401
from .utils import needs_ff_queries, needs_gmp

# pylint: disable=W0612
# pylint: disable=R0914

class TestTypes(unittest.TestCase):

    def setUp(self):
        Yices.init()

    def tearDown(self):
        Yices.exit()

    def test_types(self):
        bool_t = Types.bool_type()
        int_t = Types.int_type()
        self.assertNotEqual(bool_t, int_t)
        real_t = Types.real_type()
        self.assertNotEqual(real_t, bool_t)
        self.assertNotEqual(real_t, int_t)
        bv_t = Types.bv_type(8)
        scal_t = Types.new_scalar_type(12)
        unint_t = Types.new_uninterpreted_type()
        tup1_t = Types.new_tuple_type([bool_t])
        tup2_t = Types.new_tuple_type([int_t, real_t])
        tup3_t = Types.new_tuple_type([bv_t, scal_t, unint_t])
        tup4_t = Types.new_tuple_type([bool_t, tup1_t, tup2_t, tup3_t])
        fun1_t = Types.new_function_type([int_t], bool_t)
        fun2_t = Types.new_function_type([real_t, bv_t], scal_t)
        fun3_t = Types.new_function_type([tup1_t, tup2_t, tup3_t], fun1_t)
        fun4_t = Types.new_function_type([bool_t, tup1_t, tup2_t, tup3_t], fun3_t)

        self.assertTrue(Types.is_bool(bool_t))
        self.assertFalse(Types.is_bool(int_t))
        self.assertTrue(Types.is_int(int_t))
        self.assertTrue(Types.is_real(real_t))
        self.assertTrue(Types.is_arithmetic(real_t))
        self.assertTrue(Types.is_bitvector(bv_t))
        self.assertTrue(Types.is_tuple(tup1_t))
        self.assertTrue(Types.is_function(fun4_t))
        self.assertTrue(Types.is_scalar(scal_t))
        self.assertTrue(Types.is_uninterpreted(unint_t))
        self.assertTrue(Types.is_subtype(int_t, real_t))
        self.assertFalse(Types.is_subtype(real_t, int_t))
        self.assertEqual(Types.bvtype_size(bv_t), 8)
        self.assertEqual(Types.scalar_type_card(scal_t), 12)
        self.assertEqual(Types.num_children(tup3_t), 3)
        self.assertEqual(Types.child(tup3_t, 1), scal_t)
        type_v = Types.children(tup4_t)
        self.assertEqual(len(type_v), 4)
        self.assertEqual(type_v[0], bool_t)
        self.assertEqual(type_v[1], tup1_t)
        self.assertEqual(type_v[2], tup2_t)
        self.assertEqual(type_v[3], tup3_t)

    @needs_ff_queries
    def test_finite_field_type_ids_do_not_wrap_around(self):
        """ctypes would wrap 2**32 + tau around to tau, so Types.is_ff(2**32 + tau) was True."""
        ff_t = Types.ff_type(7)
        for bad in (ff_t + 2**32, ff_t - 2**32, 2**31):
            with self.assertRaises(YicesException, msg=bad):
                Types.is_ff(bad)
            with self.assertRaises(YicesException, msg=bad):
                Types.ff_type_order(bad)
        with self.assertRaises(TypeError):
            Types.is_ff(1.5)

    @needs_gmp
    def test_finite_field_types(self):
        t7 = Types.ff_type(7)
        self.assertEqual(Types.ff_type(7), t7)
        self.assertNotEqual(Types.ff_type(11), t7)
        self.assertEqual(Types.ff_type(7, name='ff7'), t7)
        self.assertEqual(Types.get_by_name('ff7'), t7)
        for bad in (8, 0, -7, 1):
            with self.assertRaises(YicesException):
                Types.ff_type(bad)

    @needs_gmp
    @needs_ff_queries
    def test_finite_field_type_queries(self):
        int_t = Types.int_type()
        t7 = Types.ff_type(7)
        self.assertTrue(Types.is_ff(t7))
        self.assertFalse(Types.is_ff(int_t))
        self.assertEqual(Types.ff_type_order(t7), 7)
        big = 2**127 - 1
        self.assertEqual(Types.ff_type_order(Types.ff_type(big)), big)
        with self.assertRaises(YicesException):
            Types.ff_type_order(int_t)

    def test_finite_field_types_without_gmp(self):
        with mock.patch.object(yapi, 'hasGMP', return_value=False):
            with self.assertRaises(YicesException):
                Types.ff_type(7)

    @needs_gmp
    def test_finite_field_types_with_an_old_library(self):
        t7 = Types.ff_type(7)
        missing = yapi.YicesAPIException('not available in this version of the Yices library')
        with mock.patch.object(yapi, 'yices_type_is_ff', side_effect=missing):
            with self.assertRaises(YicesException):
                Types.is_ff(t7)
        with mock.patch.object(yapi, 'yices_ff_type_order', side_effect=missing):
            with self.assertRaises(YicesException):
                Types.ff_type_order(t7)
