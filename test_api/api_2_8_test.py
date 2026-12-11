"""Tests for the bindings of the API added in Yices 2.7.0 and 2.8.0, and for the
enum constants that changed value when finite fields were added in 2.7.0.
"""
import unittest

from ctypes import c_int32, c_uint32, c_double
from unittest import mock

import yices_api as yapi

from .capabilities import needs_ff_queries, needs_ff_reduction, skip_unless_macro_fix

# pylint: disable=R0914
# pylint: disable=R0915


def mpz_str(z):
    """Converts an mpz_t into its decimal string (via an integer term)."""
    return yapi.yices_term_to_string(yapi.yices_mpz(z), 200, 10, 0)


def empty_model():
    """Returns a model with no assignments."""
    return yapi.yices_model_from_map(0, None, None)


def uninterpreted(tau, name):
    """Creates an uninterpreted term of type tau."""
    t = yapi.yices_new_uninterpreted_term(tau)
    yapi.yices_set_term_name(t, name)
    return t


def int32_value(mdl, t):
    """Returns the int32 value of t in mdl, or None if there is none."""
    val = c_int32()
    if yapi.yices_get_int32_value(mdl, t, val) < 0:
        return None
    return val.value


def rational_value(mdl, t):
    """Returns the value of t in mdl as a pair (num, den), or None if there is none."""
    num = c_int32()
    den = c_uint32()
    if yapi.yices_get_rational32_value(mdl, t, num, den) < 0:
        return None
    return (num.value, den.value)


def yval_of(mdl, t):
    """Returns the node descriptor of the value of t in mdl."""
    yv = yapi.yval_t()
    assert yapi.yices_get_value(mdl, t, yv) == 0
    return yv


class TestGmpHelpers(unittest.TestCase):
    """yices_new_mpz/mpq used to ignore everything but the first character of a python str,
    and to truncate python ints to 32 bits."""

    def setUp(self):
        yapi.yices_init()

    def tearDown(self):
        yapi.yices_exit()

    def test_mpz(self):
        big = 2**127 - 1
        for val in (0, 5, -7, 2**40, -2**70 - 3, big):
            z = yapi.yices_new_mpz(val)
            self.assertEqual(yapi.yices_get_mpz_int(z), val)
            self.assertEqual(mpz_str(z), str(val))
        self.assertEqual(yapi.yices_get_mpz_int(yapi.yices_new_mpz(str(big))), big)
        self.assertEqual(yapi.yices_get_mpz_int(yapi.yices_new_mpz('0x1f')), 31)
        with self.assertRaises(TypeError):
            yapi.yices_new_mpz('12x')

    def test_mpq(self):
        def mpq_str(q):
            return yapi.yices_term_to_string(yapi.yices_mpq(q), 80, 1, 0)
        self.assertEqual(mpq_str(yapi.yices_new_mpq(-6, 4)), '-3/2')
        self.assertEqual(mpq_str(yapi.yices_new_mpq('1', '3')), '1/3')
        self.assertEqual(mpq_str(yapi.yices_new_mpq(2**70, 3 * 2**70)), '1/3')
        with self.assertRaises(ValueError):
            yapi.yices_new_mpq(1, 0)

    def test_mpq_lone_numerator_and_negative_denominator(self):
        def mpq_str(q):
            return yapi.yices_term_to_string(yapi.yices_mpq(q), 80, 1, 0)
        # a numerator alone is a whole number (yices_new_mpq(0) used to be accepted, and must still be)
        self.assertEqual(mpq_str(yapi.yices_new_mpq(0)), '0')
        self.assertEqual(mpq_str(yapi.yices_new_mpq(5)), '5')
        self.assertEqual(mpq_str(yapi.yices_new_mpq('7')), '7')
        # the sign of the denominator goes to the numerator, as it does for strings
        self.assertEqual(mpq_str(yapi.yices_new_mpq(1, -2)), '-1/2')
        self.assertEqual(mpq_str(yapi.yices_new_mpq('1', '-2')), '-1/2')
        self.assertEqual(mpq_str(yapi.yices_new_mpq(-1, -2)), '1/2')

    def test_numbers_of_more_than_4300_digits(self):
        """Python 3.11 refuses to convert an int of more than 4300 decimal digits to or from a str."""
        for val in (3**10000, -(3**10000), 10**5000 + 7):
            self.assertEqual(yapi.yices_get_mpz_int(yapi.yices_new_mpz(val)), val)
        q = yapi.yices_new_mpq(3**10000, 5**10000)
        expected = yapi.yices_division(yapi.yices_mpz(yapi.yices_new_mpz(3**10000)),
                                       yapi.yices_mpz(yapi.yices_new_mpz(5**10000)))
        self.assertGreaterEqual(expected, 0)
        self.assertEqual(yapi.yices_mpq(q), expected)

    def test_missing_gmp_library(self):
        """CDLL raises OSError when a library cannot be loaded: hasGMP must answer False, not raise it."""
        saved = (yapi.libgmp, yapi.libgmpFailed)
        yapi.libgmp, yapi.libgmpFailed = None, None
        try:
            with mock.patch.object(yapi, 'CDLL', side_effect=OSError('libgmp is not here')) as cdll:
                self.assertFalse(yapi.hasGMP())
                self.assertFalse(yapi.hasGMP())
                self.assertEqual(cdll.call_count, 1, 'it must not try to load the library again')
                self.assertIsNone(yapi.yices_new_mpz(5))
                self.assertIsNone(yapi.yices_new_mpq(1, 2))
                # the functions that take an mpz refuse the None that the creation gave
                with self.assertRaises(yapi.YicesAPIException):
                    yapi.yices_mpz(None)
        finally:
            yapi.libgmp, yapi.libgmpFailed = saved

    def test_mpq_zero_denominator_strings(self):
        """A zero denominator given as strings used to kill the interpreter (SIGFPE in gmp)."""
        for num, den in (('1', '0'), ('0', '0'), ('5', '0x0'), ('-3', '000')):
            with self.assertRaises(ValueError, msg=(num, den)):
                yapi.yices_new_mpq(num, den)
        with self.assertRaises(ValueError):
            yapi.yices_new_mpq(0, 0)
        # the object is still usable after the failure
        q = yapi.yices_new_mpq('1', '3')
        with self.assertRaises(ValueError):
            yapi.yices_set_mpq(q, '1', '0')
        yapi.yices_set_mpq(q, '2', '6')
        self.assertEqual(yapi.yices_term_to_string(yapi.yices_mpq(q), 80, 1, 0), '1/3')

    def test_none_is_refused_by_every_gmp_function(self):
        """Without GMP, yices_new_mpz returns None: the library used to be given a NULL mpz and crash."""
        import re   # pylint: disable=C0415
        with open(yapi.__file__) as f:
            source = f.read()
        # every binding whose argtypes include an mpz_t or an mpq_t
        found = [m.group(1) for m in re.finditer(r'libyices\.(yices_\w+)\.argtypes\s*=\s*\[([^\]]*)\]', source)
                 if re.search(r'POINTER\((mpz_t|mpq_t)\)', m.group(2))]
        self.assertGreaterEqual(len(found), 22)
        self.assertEqual(sorted(set(found) - set(yapi._GMP_OBJECT_FUNCTIONS)), [],   # pylint: disable=W0212
                         'a new mpz/mpq binding must be added to _GMP_OBJECT_FUNCTIONS')
        for name in found:
            if not hasattr(yapi.libyices, name):
                continue    # not in this version of the library
            function = getattr(yapi.libyices, name)
            with self.assertRaises(yapi.YicesAPIException, msg=name):
                function(*([None] * len(function.argtypes)))
        # the wrappers refuse None too
        with self.assertRaises(yapi.YicesAPIException):
            yapi.yices_mpz(None)
        with self.assertRaises(yapi.YicesAPIException):
            yapi.yices_get_mpz_value(0, 0, None)

    def test_invalid_strings(self):
        for bad in ('', ' ', 'x', '12x'):
            with self.assertRaises(TypeError, msg=bad):
                yapi.yices_new_mpz(bad)
        # zero is a legal value, it must not skip the conversion
        self.assertEqual(yapi.yices_get_mpz_int(yapi.yices_new_mpz(0)), 0)
        self.assertEqual(yapi.yices_get_mpz_int(yapi.yices_new_mpz('0')), 0)


class TestEnumConstants(unittest.TestCase):
    """The constants must agree with the library: finite-field entries are in the
    middle of term_constructor_t and yval_tag_t, so they shift the later values."""

    def setUp(self):
        yapi.yices_init()

    def tearDown(self):
        yapi.yices_exit()

    def test_term_constructors(self):
        true_ = yapi.yices_true()
        x = yapi.yices_new_uninterpreted_term(yapi.yices_int_type())
        y = yapi.yices_new_uninterpreted_term(yapi.yices_int_type())
        bx = yapi.yices_new_uninterpreted_term(yapi.yices_bv_type(8))
        by = yapi.yices_new_uninterpreted_term(yapi.yices_bv_type(8))
        scal = yapi.yices_new_scalar_type(3)
        cons = yapi.yices_constant(scal, 1)
        f = yapi.yices_new_uninterpreted_term(yapi.yices_function_type1(yapi.yices_int_type(), yapi.yices_int_type()))

        cases = [
            (true_, yapi.YICES_BOOL_CONSTANT),
            (yapi.yices_int32(5), yapi.YICES_ARITH_CONSTANT),
            (yapi.yices_bvconst_uint32(8, 5), yapi.YICES_BV_CONSTANT),
            (cons, yapi.YICES_SCALAR_CONSTANT),
            (x, yapi.YICES_UNINTERPRETED_TERM),
            (yapi.yices_ite(yapi.yices_arith_gt0_atom(x), x, y), yapi.YICES_ITE_TERM),
            (yapi.yices_application1(f, x), yapi.YICES_APP_TERM),
            (yapi.yices_eq(x, y), yapi.YICES_EQ_TERM),
            (yapi.yices_not(yapi.yices_new_uninterpreted_term(yapi.yices_bool_type())), yapi.YICES_NOT_TERM),
            (yapi.yices_bvdiv(bx, by), yapi.YICES_BV_DIV),
            (yapi.yices_bvge_atom(bx, by), yapi.YICES_BV_GE_ATOM),
            (yapi.yices_arith_geq_atom(x, y), yapi.YICES_ARITH_GE_ATOM),
            (yapi.yices_add(x, y), yapi.YICES_ARITH_SUM),
            (yapi.yices_bvadd(bx, by), yapi.YICES_BV_SUM),
            (yapi.yices_mul(x, y), yapi.YICES_POWER_PRODUCT),
            (yapi.yices_abs(x), yapi.YICES_ABS),
            (yapi.yices_idiv(x, y), yapi.YICES_IDIV),
            (yapi.yices_bvextract(bx, 0, 3), yapi.YICES_BV_ARRAY),
            (yapi.yices_bitextract(bx, 2), yapi.YICES_BIT_TERM),
        ]
        for term, expected in cases:
            self.assertEqual(yapi.yices_term_constructor(term), expected,
                             yapi.yices_term_to_string(term, 80, 1, 0))

    def test_ff_constructors(self):
        order = yapi.yices_new_mpz(7)
        ff_t = yapi.yices_ff_type(order)
        self.assertGreaterEqual(ff_t, 0)
        x = yapi.yices_new_uninterpreted_term(ff_t)
        y = yapi.yices_new_uninterpreted_term(ff_t)
        c = yapi.yices_ff_const(yapi.yices_new_mpz(3), order)
        self.assertEqual(yapi.yices_term_constructor(c), yapi.YICES_FF_CONSTANT)
        self.assertEqual(yapi.YICES_ARITH_FF_CONSTANT, yapi.YICES_FF_CONSTANT)
        self.assertEqual(yapi.yices_term_constructor(yapi.yices_ff_add(x, y)), yapi.YICES_FF_SUM)
        self.assertEqual(yapi.YICES_ARITH_FF_SUM, yapi.YICES_FF_SUM)
        self.assertEqual(yapi.yices_term_constructor(yapi.yices_ff_mul(x, y)), yapi.YICES_POWER_PRODUCT)

    def test_error_codes(self):
        """The error_code_t constants match the codes that the library reports."""
        self.assertEqual(yapi.yices_error_code(), yapi.YICES_NO_ERROR)

        def code_of(result):
            self.assertEqual(result, -1)
            code = yapi.yices_error_code()
            yapi.yices_clear_error()
            return code

        self.assertEqual(code_of(yapi.yices_new_uninterpreted_term(-5)), yapi.INVALID_TYPE)
        self.assertEqual(code_of(yapi.yices_add(yapi.yices_true(), yapi.yices_int32(1))), yapi.ARITHTERM_REQUIRED)
        self.assertEqual(code_of(yapi.yices_arith_eq_atom(yapi.yices_true(), yapi.yices_int32(1))), yapi.ARITHTERM_REQUIRED)
        self.assertEqual(code_of(yapi.yices_ff_type(yapi.yices_new_mpz(8))), yapi.INVALID_FFSIZE)
        self.assertEqual(code_of(yapi.yices_term_num_children(-3)), yapi.INVALID_TERM)
        # N.B. INVALID_MACRO is checked in TestTypeMacros: a library without the macro fixes crashes on it
        self.assertEqual(code_of(yapi.yices_parse_term('(+ 1')), yapi.SYNTAX_ERROR)
        self.assertEqual(code_of(yapi.yices_parse_term('undefined_name')), yapi.UNDEFINED_TERM_NAME)

    def test_error_codes_are_distinct_and_complete(self):
        """128 error codes in the C header; the values are spread in groups, but they never collide."""
        import re   # pylint: disable=C0415
        with open(yapi.__file__) as f:
            source = f.read()
        # the constants are the 'NAME = <number>' lines of the error_code_t section
        section = source[source.index('#error_code_t'):source.index('# From yices.h')]
        names = re.findall(r'^([A-Z][A-Z0-9_]*) = \d+', section, re.M)
        values = [getattr(yapi, n) for n in names]
        self.assertEqual(len(values), len(set(values)), 'two error constants have the same value')
        self.assertEqual(len(set(values)), 128)

    def test_constructor_error_is_negative(self):
        """term_constructor_t is signed: an error is YICES_CONSTRUCTOR_ERROR (-1), not 4294967295."""
        self.assertEqual(yapi.YICES_CONSTRUCTOR_ERROR, -1)
        self.assertEqual(yapi.yices_term_constructor(-1), yapi.YICES_CONSTRUCTOR_ERROR)
        yapi.yices_clear_error()

    def test_status_and_gen_mode(self):
        self.assertEqual((yapi.STATUS_IDLE, yapi.STATUS_SEARCHING, yapi.STATUS_UNKNOWN, yapi.STATUS_SAT,
                          yapi.STATUS_UNSAT, yapi.STATUS_INTERRUPTED, yapi.STATUS_ERROR), tuple(range(7)))
        self.assertEqual((yapi.YICES_GEN_DEFAULT, yapi.YICES_GEN_BY_SUBST, yapi.YICES_GEN_BY_PROJ,
                          yapi.YICES_GEN_BY_PROJ_WIDE), (0, 1, 2, 3))


class TestTypeMacros(unittest.TestCase):
    """N.B. This needs a library that includes the fixes to the type macro functions
    (INVALID_MACRO reported for a bad or deleted macro id, macro types kept by the
    garbage collector). With an older library, yices_delete_type_macro(<bad id>) crashes
    the process instead of reporting an error."""

    @classmethod
    def setUpClass(cls):
        skip_unless_macro_fix()

    def setUp(self):
        yapi.yices_init()

    def tearDown(self):
        yapi.yices_exit()

    def test_bad_macro_id(self):
        yapi.yices_delete_type_macro(12345)
        self.assertEqual(yapi.yices_error_code(), yapi.INVALID_MACRO)
        yapi.yices_clear_error()

    def test_macros(self):
        tv0 = yapi.yices_type_variable(0)
        self.assertEqual(tv0, yapi.yices_type_variable(0))
        self.assertNotEqual(tv0, yapi.yices_type_variable(1))
        bool_t = yapi.yices_bool_type()
        int_t = yapi.yices_int_type()

        # (define-sort pred (X) (-> X bool))
        body = yapi.yices_function_type1(tv0, bool_t)
        macro = yapi.yices_type_macro('pred', 1, yapi.make_type_array([tv0]), body)
        self.assertGreaterEqual(macro, 0)
        self.assertEqual(yapi.yices_get_macro_by_name('pred'), macro)
        self.assertEqual(yapi.yices_instance_type(macro, 1, yapi.make_type_array([int_t])),
                         yapi.yices_function_type1(int_t, bool_t))

        # (declare-sort box 1)
        box = yapi.yices_type_constructor('box', 1)
        self.assertGreaterEqual(box, 0)
        self.assertNotEqual(box, macro)
        box_int = yapi.yices_instance_type(box, 1, yapi.make_type_array([int_t]))
        self.assertGreaterEqual(box_int, 0)

        # errors
        self.assertEqual(yapi.yices_type_constructor('bad', 0), -1)
        self.assertEqual(yapi.yices_instance_type(box, 2, yapi.make_type_array([int_t, int_t])), -1)
        yapi.yices_clear_error()

        # the macro body must survive a garbage collection
        yapi.yices_garbage_collect(None, 0, None, 0, 0)
        self.assertEqual(yapi.yices_instance_type(macro, 1, yapi.make_type_array([bool_t])),
                         yapi.yices_function_type1(bool_t, bool_t))

        # remove the name, then delete the macro
        yapi.yices_remove_type_macro_name('pred')
        self.assertEqual(yapi.yices_get_macro_by_name('pred'), -1)
        yapi.yices_delete_type_macro(macro)
        self.assertEqual(yapi.yices_error_code(), 0)

        # a deleted id is rejected, and deleting it again (or a bad id) is reported, not fatal
        self.assertEqual(yapi.yices_instance_type(macro, 1, yapi.make_type_array([int_t])), -1)
        self.assertEqual(yapi.yices_error_string(), 'invalid macro id: {0}'.format(macro))
        yapi.yices_clear_error()
        yapi.yices_delete_type_macro(macro)
        self.assertEqual(yapi.yices_error_string(), 'invalid macro id: {0}'.format(macro))
        yapi.yices_clear_error()
        yapi.yices_delete_type_macro(12345)
        self.assertEqual(yapi.yices_error_string(), 'invalid macro id: 12345')
        yapi.yices_clear_error()
        yapi.yices_delete_type_macro(box)
        self.assertEqual(yapi.yices_error_code(), 0)


class TestFiniteFields(unittest.TestCase):

    def setUp(self):
        yapi.yices_init()

    def tearDown(self):
        yapi.yices_exit()

    def test_types_and_constants(self):
        order = yapi.yices_new_mpz(7)
        ff_t = yapi.yices_ff_type(order)
        self.assertGreaterEqual(ff_t, 0)

        # 7 is a prime, 8 is not
        self.assertEqual(yapi.yices_ff_type(yapi.yices_new_mpz(8)), -1)
        yapi.yices_clear_error()

        got = yapi.yices_new_mpz()
        c10 = yapi.yices_ff_const(yapi.yices_new_mpz(10), order)   # 10 = 3 mod 7
        self.assertGreaterEqual(c10, 0)
        self.assertEqual(yapi.yices_ff_const_value(c10, got), 0)
        self.assertEqual(mpz_str(got), '3')

    @needs_ff_queries
    def test_type_queries(self):
        order = yapi.yices_new_mpz(7)
        ff_t = yapi.yices_ff_type(order)
        self.assertEqual(yapi.yices_type_is_ff(ff_t), 1)
        self.assertEqual(yapi.yices_type_is_ff(yapi.yices_int_type()), 0)
        got = yapi.yices_new_mpz()
        self.assertEqual(yapi.yices_ff_type_order(ff_t, got), 0)
        self.assertEqual(mpz_str(got), '7')

    def test_arithmetic(self):
        order = yapi.yices_new_mpz(7)
        ff_t = yapi.yices_ff_type(order)
        x = uninterpreted(ff_t, 'ffx')
        y = uninterpreted(ff_t, 'ffy')
        c2 = yapi.yices_ff_const(yapi.yices_new_mpz(2), order)
        for t in (yapi.yices_ff_add(x, y), yapi.yices_ff_sub(x, y), yapi.yices_ff_neg(x),
                  yapi.yices_ff_mul(x, y), yapi.yices_ff_square(x), yapi.yices_ff_power(x, 3),
                  yapi.yices_ff_sum(3, yapi.make_term_array([x, y, c2])),
                  yapi.yices_ff_product(3, yapi.make_term_array([x, y, c2])),
                  yapi.yices_ff_eq_atom(x, y), yapi.yices_ff_neq_atom(x, y),
                  yapi.yices_ff_eq0_atom(x), yapi.yices_ff_neq0_atom(x)):
            self.assertGreaterEqual(t, 0)

        # the operations on constants are evaluated modulo 7
        def const(v):
            return yapi.yices_ff_const(yapi.yices_new_mpz(v), order)
        def value(t):
            z = yapi.yices_new_mpz()
            self.assertEqual(yapi.yices_ff_const_value(t, z), 0, 'not a constant: ' + yapi.yices_term_to_string(t, 80, 1, 0))
            return mpz_str(z)
        c3, c4, c5 = const(3), const(4), const(5)
        three = yapi.make_term_array([c3, c4, c5])
        self.assertEqual(value(yapi.yices_ff_add(c3, c5)), '1')       # 8
        self.assertEqual(value(yapi.yices_ff_sub(c3, c5)), '5')       # -2
        self.assertEqual(value(yapi.yices_ff_neg(c3)), '4')           # -3
        self.assertEqual(value(yapi.yices_ff_mul(c3, c5)), '1')       # 15
        self.assertEqual(value(yapi.yices_ff_square(c4)), '2')        # 16
        self.assertEqual(value(yapi.yices_ff_power(c3, 3)), '6')      # 27
        self.assertEqual(value(yapi.yices_ff_sum(3, three)), '5')     # 12
        self.assertEqual(value(yapi.yices_ff_product(3, three)), '4') # 60

        # mixing fields of different orders, or an integer, is an error
        ff11 = yapi.yices_ff_type(yapi.yices_new_mpz(11))
        z = uninterpreted(ff11, 'ffz')
        self.assertEqual(yapi.yices_ff_add(x, z), -1)
        self.assertEqual(yapi.yices_ff_add(x, yapi.yices_int32(1)), -1)
        yapi.yices_clear_error()

        # coefficient of a finite-field sum: 2*x + y
        s = yapi.yices_ff_add(yapi.yices_ff_mul(c2, x), y)
        self.assertEqual(yapi.yices_term_constructor(s), yapi.YICES_FF_SUM)
        coeff = yapi.yices_new_mpz()
        term = c_int32()
        seen = {}
        for i in range(yapi.yices_term_num_children(s)):
            self.assertEqual(yapi.yices_ffsum_component(s, i, coeff, term), 0)
            seen[term.value] = mpz_str(coeff)
        self.assertEqual(seen[x], '2')
        self.assertEqual(seen[y], '1')

    def test_atoms_are_evaluated(self):
        """The atoms say what they mean: equality, disequality, and the same with zero."""
        ff_t = yapi.yices_ff_type(yapi.yices_new_mpz(7))
        x, y, z, w = (uninterpreted(ff_t, name) for name in ('atx', 'aty', 'atz', 'atw'))
        mdl = empty_model()
        for term, val in ((x, 3), (y, 3), (z, 4), (w, 0)):
            self.assertEqual(yapi.yices_model_set_ff_mpz(mdl, term, yapi.yices_new_mpz(val)), 0)

        def holds(atom):
            self.assertGreaterEqual(atom, 0)
            return yapi.yices_formula_true_in_model(mdl, atom)
        self.assertEqual(holds(yapi.yices_ff_eq_atom(x, y)), 1)
        self.assertEqual(holds(yapi.yices_ff_eq_atom(x, z)), 0)
        self.assertEqual(holds(yapi.yices_ff_neq_atom(x, y)), 0)
        self.assertEqual(holds(yapi.yices_ff_neq_atom(x, z)), 1)
        self.assertEqual(holds(yapi.yices_ff_eq0_atom(w)), 1)
        self.assertEqual(holds(yapi.yices_ff_eq0_atom(x)), 0)
        self.assertEqual(holds(yapi.yices_ff_neq0_atom(w)), 0)
        self.assertEqual(holds(yapi.yices_ff_neq0_atom(x)), 1)
        yapi.yices_free_model(mdl)

    def test_model_values(self):
        order = yapi.yices_new_mpz(7)
        ff_t = yapi.yices_ff_type(order)
        x = uninterpreted(ff_t, 'ffx')
        mdl = empty_model()
        self.assertEqual(yapi.yices_model_set_ff_mpz(mdl, x, yapi.yices_new_mpz(5)), 0)
        val = yapi.yices_new_mpz()
        mod = yapi.yices_new_mpz()
        self.assertEqual(yapi.yices_get_ff_value(mdl, x, val, mod), 0)
        self.assertEqual((mpz_str(val), mpz_str(mod)), ('5', '7'))

        yv = yval_of(mdl, x)
        self.assertEqual(yv.node_tag, yapi.YVAL_FINITEFIELD)
        val2 = yapi.yices_new_mpz()
        mod2 = yapi.yices_new_mpz()
        self.assertEqual(yapi.yices_val_get_ff(mdl, yv, val2, mod2), 0)
        self.assertEqual((mpz_str(val2), mpz_str(mod2)), ('5', '7'))
        yapi.yices_free_model(mdl)

    @needs_ff_reduction
    def test_model_values_are_reduced(self):
        """A value that is not below the order is reduced modulo it; libyices 2.8.0 keeps it as it is."""
        ff_t = yapi.yices_ff_type(yapi.yices_new_mpz(7))
        x = uninterpreted(ff_t, 'ffx')
        mdl = empty_model()
        self.assertEqual(yapi.yices_model_set_ff_mpz(mdl, x, yapi.yices_new_mpz(12)), 0)  # 12 = 5 mod 7
        val = yapi.yices_new_mpz()
        mod = yapi.yices_new_mpz()
        self.assertEqual(yapi.yices_get_ff_value(mdl, x, val, mod), 0)
        self.assertEqual((mpz_str(val), mpz_str(mod)), ('5', '7'))
        yapi.yices_free_model(mdl)


class TestModelBuilders(unittest.TestCase):

    def setUp(self):
        yapi.yices_init()
        self.int_t = yapi.yices_int_type()
        self.real_t = yapi.yices_real_type()
        self.bool_t = yapi.yices_bool_type()

    def tearDown(self):
        yapi.yices_exit()

    def test_mpz_mpq_arguments_are_passed_by_pointer(self):
        """yices_model_set_mpz/mpq and yices_bvconst_mpz used to take the gmp object by value (crash)."""
        mdl = empty_model()
        i = uninterpreted(self.int_t, 'i')
        r = uninterpreted(self.real_t, 'r')
        bv_t = yapi.yices_bv_type(8)
        b = uninterpreted(bv_t, 'b')
        self.assertEqual(yapi.yices_model_set_mpz(mdl, i, yapi.yices_new_mpz(5)), 0)
        self.assertEqual(int32_value(mdl, i), 5)
        self.assertEqual(yapi.yices_model_set_mpq(mdl, r, yapi.yices_new_mpq(3, 4)), 0)
        self.assertEqual(rational_value(mdl, r), (3, 4))
        self.assertEqual(yapi.yices_model_set_bv_mpz(mdl, b, yapi.yices_new_mpz(7)), 0)
        self.assertEqual(yapi.yices_term_to_string(yapi.yices_bvconst_mpz(8, yapi.yices_new_mpz(5)), 80, 1, 0), '0b00000101')
        yapi.yices_free_model(mdl)

    def test_set_scalar_double_float_term(self):
        mdl = empty_model()
        scal_t = yapi.yices_new_scalar_type(3)
        s = uninterpreted(scal_t, 's')
        r1 = uninterpreted(self.real_t, 'r1')
        r2 = uninterpreted(self.real_t, 'r2')
        i = uninterpreted(self.int_t, 'i')
        self.assertEqual(yapi.yices_model_set_scalar(mdl, s, 2), 0)
        self.assertEqual(yapi.yices_model_set_double(mdl, r1, 0.5), 0)
        self.assertEqual(yapi.yices_model_set_float(mdl, r2, 0.25), 0)
        self.assertEqual(yapi.yices_model_set_term(mdl, i, yapi.yices_int32(7)), 0)
        self.assertEqual(rational_value(mdl, r1), (1, 2))
        self.assertEqual(rational_value(mdl, r2), (1, 4))
        self.assertEqual(int32_value(mdl, i), 7)
        dval = c_double()
        self.assertEqual(yapi.yices_get_double_value(mdl, r1, dval), 0)
        self.assertEqual(dval.value, 0.5)
        # the scalar value is the constant of index 2
        self.assertEqual(yapi.yices_formula_true_in_model(mdl, yapi.yices_eq(s, yapi.yices_constant(scal_t, 2))), 1)
        # a second assignment to the same term is an error
        self.assertEqual(yapi.yices_model_set_term(mdl, i, yapi.yices_int32(8)), -1)
        yapi.yices_clear_error()
        yapi.yices_free_model(mdl)

    def test_clone_project_export(self):
        mdl = empty_model()
        x = uninterpreted(self.int_t, 'x')
        y = uninterpreted(self.int_t, 'y')
        self.assertEqual(yapi.yices_model_set_int32(mdl, x, 7), 0)
        self.assertEqual(yapi.yices_model_set_int32(mdl, y, 8), 0)

        clone = yapi.yices_model_clone(mdl)
        self.assertIsNotNone(clone)
        self.assertEqual((int32_value(clone, x), int32_value(clone, y)), (7, 8))

        proj = yapi.yices_model_project(mdl, 1, yapi.make_term_array([x]))
        self.assertIsNotNone(proj)
        self.assertEqual(int32_value(proj, x), 7)

        # the domain must consist of uninterpreted terms
        self.assertIsNone(yapi.yices_model_project(mdl, 1, yapi.make_term_array([yapi.yices_int32(3)])))
        yapi.yices_clear_error()

        # export the value of x from mdl into proj
        src_val = yval_of(mdl, y)
        dst_val = yapi.yval_t()
        self.assertEqual(yapi.yices_model_export_value(mdl, proj, src_val, dst_val), 0)
        out = c_int32()
        self.assertEqual(yapi.yices_val_get_int32(proj, dst_val, out), 0)
        self.assertEqual(out.value, 8)

        for m in (clone, proj, mdl):
            yapi.yices_free_model(m)

    def test_tuples_mappings_functions(self):
        mdl = empty_model()
        i = uninterpreted(self.int_t, 'i')
        b = uninterpreted(self.bool_t, 'b')
        self.assertEqual(yapi.yices_model_set_int32(mdl, i, 3), 0)
        self.assertEqual(yapi.yices_model_set_bool(mdl, b, 1), 0)
        yv_i = yval_of(mdl, i)
        yv_b = yval_of(mdl, b)

        # tuple
        elems = yapi.make_empty_yval_array(2)
        elems[0] = yv_i
        elems[1] = yv_b
        tup = yapi.yval_t()
        self.assertEqual(yapi.yices_model_make_tuple(mdl, 2, elems, tup), 0)
        self.assertEqual(tup.node_tag, yapi.YVAL_TUPLE)
        tup_t = yapi.yices_tuple_type2(self.int_t, self.bool_t)
        t = uninterpreted(tup_t, 't')
        self.assertEqual(yapi.yices_model_set_tuple(mdl, t, 2, elems), 0)
        self.assertEqual(yval_of(mdl, t).node_tag, yapi.YVAL_TUPLE)

        # function f : int -> bool with f(3) = true and default false
        args = yapi.make_empty_yval_array(1)
        args[0] = yv_i
        mapping = yapi.yval_t()
        self.assertEqual(yapi.yices_model_make_mapping(mdl, 1, args, yv_b, mapping), 0)
        self.assertEqual(mapping.node_tag, yapi.YVAL_MAPPING)
        mappings = yapi.make_empty_yval_array(1)
        mappings[0] = mapping
        yv_false = yval_of(mdl, yapi.yices_false())
        fun_t = yapi.yices_function_type1(self.int_t, self.bool_t)
        fun = yapi.yval_t()
        self.assertEqual(yapi.yices_model_make_function(mdl, fun_t, 1, mappings, yv_false, fun), 0)
        self.assertEqual(fun.node_tag, yapi.YVAL_FUNCTION)
        f = uninterpreted(fun_t, 'f')
        self.assertEqual(yapi.yices_model_set_function(mdl, f, 1, mappings, yv_false), 0)
        app3 = yapi.yices_application1(f, yapi.yices_int32(3))
        app4 = yapi.yices_application1(f, yapi.yices_int32(4))
        self.assertEqual(yapi.yices_formula_true_in_model(mdl, app3), 1)
        self.assertEqual(yapi.yices_formula_true_in_model(mdl, app4), 0)
        yapi.yices_free_model(mdl)

    def test_division_by_zero_functions(self):
        mdl = empty_model()

        # The setters must be used before any evaluation in the model (the first
        # evaluation makes the default constant-zero interpretation explicit).
        # So we take the value descriptor from a variable that has an explicit value.
        x = uninterpreted(self.real_t, 'x')
        self.assertEqual(yapi.yices_model_set_int32(mdl, x, 42), 0)
        yv_42 = yval_of(mdl, x)

        # (/ a 0) = 42 for every a
        fun_t = yapi.yices_function_type1(self.real_t, self.real_t)
        fun = yapi.yval_t()
        self.assertEqual(yapi.yices_model_make_function(mdl, fun_t, 0, yapi.make_empty_yval_array(0), yv_42, fun), 0)
        self.assertEqual(yapi.yices_model_set_zero_rdiv_function(mdl, fun), 0)

        # the getters return function values (the default is the constant-zero function)
        for getter in (yapi.yices_model_get_zero_rdiv_function,
                       yapi.yices_model_get_zero_idiv_function,
                       yapi.yices_model_get_zero_mod_function):
            out = yapi.yval_t()
            self.assertEqual(getter(mdl, out), 0)
            self.assertEqual(out.node_tag, yapi.YVAL_FUNCTION)

        div0 = yapi.yices_division(yapi.yices_int32(5), yapi.yices_int32(0))
        eq42 = yapi.yices_arith_eq_atom(div0, yapi.yices_int32(42))
        self.assertEqual(yapi.yices_formula_true_in_model(mdl, eq42), 1)

        # the interpretation can't be set twice, nor after an evaluation made the defaults explicit
        self.assertEqual(yapi.yices_model_set_zero_rdiv_function(mdl, fun), -1)
        self.assertEqual(yapi.yices_error_string(), 'duplicate term in input array')
        yapi.yices_clear_error()
        self.assertEqual(yapi.yices_model_set_zero_idiv_function(mdl, fun), -1)
        yapi.yices_clear_error()
        yapi.yices_free_model(mdl)

    def test_zero_division_getters_return_what_was_set(self):
        """Each getter returns its own function: the value of a division by zero is 42, 7 and 9."""
        mdl = empty_model()
        rx = uninterpreted(self.real_t, 'zrx')
        ix = uninterpreted(self.int_t, 'zix')
        iy = uninterpreted(self.int_t, 'ziy')
        for term, val in ((rx, 42), (ix, 7), (iy, 9)):
            self.assertEqual(yapi.yices_model_set_int32(mdl, term, val), 0)
        real_fun_t = yapi.yices_function_type1(self.real_t, self.real_t)
        int_fun_t = yapi.yices_function_type1(self.int_t, self.int_t)
        for setter, fun_t, term in ((yapi.yices_model_set_zero_rdiv_function, real_fun_t, rx),
                                    (yapi.yices_model_set_zero_idiv_function, int_fun_t, ix),
                                    (yapi.yices_model_set_zero_mod_function, int_fun_t, iy)):
            fun = yapi.yval_t()
            self.assertEqual(yapi.yices_model_make_function(mdl, fun_t, 0, yapi.make_empty_yval_array(0),
                                                            yval_of(mdl, term), fun), 0)
            self.assertEqual(setter(mdl, fun), 0)

        for getter, expected in ((yapi.yices_model_get_zero_rdiv_function, 42),
                                 (yapi.yices_model_get_zero_idiv_function, 7),
                                 (yapi.yices_model_get_zero_mod_function, 9)):
            fun = yapi.yval_t()
            self.assertEqual(getter(mdl, fun), 0)
            default = yapi.yval_t()
            mappings = yapi.yval_vector_t()
            yapi.yices_init_yval_vector(mappings)
            self.assertEqual(yapi.yices_val_expand_function(mdl, fun, default, mappings), 0)
            value = c_int32()
            self.assertEqual(yapi.yices_val_get_int32(mdl, default, value), 0)
            self.assertEqual(value.value, expected)
            yapi.yices_delete_yval_vector(mappings)
        yapi.yices_free_model(mdl)

    def test_zero_idiv_and_mod_functions(self):
        """The idiv and mod setters work too (each in a fresh model: see the test above)."""
        five, zero = yapi.yices_int32(5), yapi.yices_int32(0)
        fun_t = yapi.yices_function_type1(self.int_t, self.int_t)
        for setter, division, value in ((yapi.yices_model_set_zero_idiv_function, yapi.yices_idiv(five, zero), 7),
                                        (yapi.yices_model_set_zero_mod_function, yapi.yices_imod(five, zero), 9)):
            mdl = empty_model()
            x = uninterpreted(self.int_t, 'x')
            self.assertEqual(yapi.yices_model_set_int32(mdl, x, value), 0)
            yv = yval_of(mdl, x)
            fun = yapi.yval_t()
            self.assertEqual(yapi.yices_model_make_function(mdl, fun_t, 0, yapi.make_empty_yval_array(0), yv, fun), 0)
            self.assertEqual(setter(mdl, fun), 0)
            atom = yapi.yices_arith_eq_atom(division, yapi.yices_int32(value))
            self.assertEqual(yapi.yices_formula_true_in_model(mdl, atom), 1)
            yapi.yices_free_model(mdl)

    def test_set_yval(self):
        mdl = empty_model()
        x = uninterpreted(self.int_t, 'x')
        y = uninterpreted(self.int_t, 'y')
        self.assertEqual(yapi.yices_model_set_int32(mdl, x, 17), 0)
        self.assertEqual(yapi.yices_model_set_yval(mdl, y, yval_of(mdl, x)), 0)
        self.assertEqual(int32_value(mdl, y), 17)
        # y has a value now
        self.assertEqual(yapi.yices_model_set_yval(mdl, y, yval_of(mdl, x)), -1)
        yapi.yices_clear_error()
        yapi.yices_free_model(mdl)

    def test_cubes_and_budget(self):
        mdl = empty_model()
        x = uninterpreted(self.real_t, 'x')
        self.assertEqual(yapi.yices_model_set_int32(mdl, x, 3), 0)
        atom = yapi.yices_arith_gt_atom(x, yapi.yices_int32(1))

        v = yapi.term_vector_t()
        yapi.yices_init_term_vector(v)
        self.assertGreaterEqual(yapi.yices_implicant_cubes_for_formula(mdl, atom, 2, v), 1)
        self.assertGreaterEqual(v.size, 1)
        # the literals of a cube are true in the model (cubes are separated by NULL_TERM)
        null_term = -1
        literals = [v.data[i] for i in range(v.size) if v.data[i] != null_term]
        self.assertTrue(literals)
        for lit in literals:
            self.assertEqual(yapi.yices_formula_true_in_model(mdl, lit), 1, yapi.yices_term_to_string(lit, 80, 1, 0))
        yapi.yices_delete_term_vector(v)

        yapi.yices_init_term_vector(v)
        self.assertGreaterEqual(yapi.yices_implicant_cubes_for_formulas(mdl, 1, yapi.make_term_array([atom]), 0, v), 1)
        yapi.yices_delete_term_vector(v)

        elim = yapi.make_term_array([x])
        for mode in (yapi.YICES_GEN_DEFAULT, yapi.YICES_GEN_BY_PROJ, yapi.YICES_GEN_BY_PROJ_WIDE):
            yapi.yices_init_term_vector(v)
            self.assertEqual(yapi.yices_generalize_model_with_budget(mdl, atom, 1, elim, mode, 0, v), 0, mode)
            yapi.yices_delete_term_vector(v)
            yapi.yices_init_term_vector(v)
            self.assertEqual(yapi.yices_generalize_model_array_with_budget(mdl, 1, yapi.make_term_array([atom]),
                                                                           1, elim, mode, 4, v), 0, mode)
            yapi.yices_delete_term_vector(v)
        yapi.yices_free_model(mdl)

    @staticmethod
    def _terms(vector):
        return [vector.data[i] for i in range(vector.size)]

    def test_cube_cap(self):
        """max_cubes limits the number of cubes, 0 means no limit; the cubes are separated by NULL_TERM."""
        mdl = empty_model()
        x = uninterpreted(self.real_t, 'cx')
        self.assertEqual(yapi.yices_model_set_int32(mdl, x, 3), 0)
        # two disjuncts, both true: the implicants are one cube for each
        formula = yapi.yices_or2(yapi.yices_arith_gt_atom(x, yapi.yices_int32(1)),
                                 yapi.yices_arith_gt_atom(x, yapi.yices_int32(2)))

        def number_of_cubes(cap, array=False):
            v = yapi.term_vector_t()
            yapi.yices_init_term_vector(v)
            if array:
                code = yapi.yices_implicant_cubes_for_formulas(mdl, 1, yapi.make_term_array([formula]), cap, v)
            else:
                code = yapi.yices_implicant_cubes_for_formula(mdl, formula, cap, v)
            self.assertGreaterEqual(code, 0)
            terms = self._terms(v)
            yapi.yices_delete_term_vector(v)
            cubes = [[]]
            for term in terms:
                if term == -1:
                    cubes.append([])
                else:
                    cubes[-1].append(term)
            return len([cube for cube in cubes if cube])
        for array in (False, True):
            self.assertEqual(number_of_cubes(1, array), 1, array)
            self.assertEqual(number_of_cubes(2, array), 2, array)
            self.assertEqual(number_of_cubes(0, array), 2, array)
        yapi.yices_free_model(mdl)

    def test_generalization_budget_and_mode(self):
        """The budget limits the cubes that the wide projection uses, and the mode selects the projection."""
        mdl = empty_model()
        x = uninterpreted(self.real_t, 'gx')
        y = uninterpreted(self.real_t, 'gy')
        self.assertEqual(yapi.yices_model_set_int32(mdl, x, 10), 0)
        self.assertEqual(yapi.yices_model_set_int32(mdl, y, 1), 0)
        # exists y: one of three ranges of y, each of them projects to a different cube over x
        ranges = [yapi.yices_and2(yapi.yices_arith_gt_atom(y, yapi.yices_int32(-low)),
                                  yapi.yices_arith_lt_atom(y, yapi.yices_add(x, yapi.yices_int32(shift))))
                  for shift, low in ((0, 0), (1, 5), (2, 9))]
        formula = yapi.yices_or(3, yapi.make_term_array(ranges))
        self.assertEqual(yapi.yices_formula_true_in_model(mdl, formula), 1)
        elim = yapi.make_term_array([y])

        def generalize(mode, budget, array=False):
            v = yapi.term_vector_t()
            yapi.yices_init_term_vector(v)
            if array:
                code = yapi.yices_generalize_model_array_with_budget(
                    mdl, 1, yapi.make_term_array([formula]), 1, elim, mode, budget, v)
            else:
                code = yapi.yices_generalize_model_with_budget(mdl, formula, 1, elim, mode, budget, v)
            self.assertEqual(code, 0)
            terms = self._terms(v)
            yapi.yices_delete_term_vector(v)
            return terms
        wide = yapi.YICES_GEN_BY_PROJ_WIDE
        one, three, unbounded = generalize(wide, 1), generalize(wide, 3), generalize(wide, 0)
        self.assertNotEqual(one, three)            # a budget of one cube gives a narrower result
        self.assertEqual(three, unbounded)         # three cubes are all there is, 0 is no limit
        self.assertNotEqual(generalize(yapi.YICES_GEN_BY_PROJ, 3), three)    # the mode matters
        self.assertEqual(generalize(wide, 1, array=True), one)
        self.assertEqual(generalize(wide, 3, array=True), three)
        for term in one + three:
            self.assertEqual(yapi.yices_formula_true_in_model(mdl, term), 1)
        yapi.yices_free_model(mdl)


if __name__ == '__main__':
    unittest.main()
