"""The Model class wraps the Yices model_t structure.

If a context is satisfiable, Yices can build a model of the context’s
assertions. Functions are provided to extract the values of terms in a
model. Atomic values (e.g., integer or bitvector constants) can be
obtained directly. Non-atomic values—that is, tuples or functions—are
represented internally as nodes in a DAG. The API includes functions
to explore this DAG and get the values of tuples or functions.
"""

import ctypes
import math

from fractions import Fraction

import yices_api as yapi

from ._argcheck import check_id, check_ids, check_int32, check_uint32
from ._mpz import mpz_int, temp_mpz
from .Yvals import Yval
from .YicesException import YicesException
from .Yices import Yices


def _check_yval(yval):
    """Returns yval if it is a node descriptor (yapi.yval_t), raises a YicesException otherwise.

    The library would be given a NULL pointer for None, and crash.
    """
    if not isinstance(yval, yapi.yval_t):
        raise YicesException(msg='expected a node descriptor (a yapi.yval_t), got {0!r}\n'.format(yval))
    return yval


def _yval_array(yvals):
    """Makes a C array of node descriptors (yapi.yval_t) from a python sequence."""
    return (yapi.yval_t * len(yvals))(*[_check_yval(yval) for yval in yvals])


def _is_finite(value, ctype):
    """True if the number value is still finite once converted to the C floating point type ctype."""
    try:
        return math.isfinite(ctype(value).value)
    except OverflowError:
        return False


def _collect_terms(termv):
    """Returns the content of the term vector termv as a python list."""
    return [termv.data[i] for i in range(termv.size)]


def _split_cubes(literals):
    """Splits the literals returned by yices_implicant_cubes_* at the NULL_TERM (-1) separators, into a list of cubes."""
    cubes = [[]]
    for literal in literals:
        if literal == -1:
            cubes.append([])
        else:
            cubes[-1].append(literal)
    return cubes


class Model:

    GEN_DEFAULT    = yapi.YICES_GEN_DEFAULT
    GEN_BY_SUBST   = yapi.YICES_GEN_BY_SUBST
    GEN_BY_PROJ    = yapi.YICES_GEN_BY_PROJ
    GEN_BY_PROJ_WIDE = yapi.YICES_GEN_BY_PROJ_WIDE


    __population = 0


    def __init__(self, model=None):
        if model is not None:
            self.model =  model
        else:
            self.model = Yices.new_model()
        Model.__population += 1


    @staticmethod
    def from_context(context, keep_subst):
        #model = yapi.yices_get_model(context.context, keep_subst)
        model = Yices.get_model(context.context, keep_subst)
        if model == 0:
            raise YicesException('yices_get_model')
        return Model(model)


    @staticmethod
    def from_map(mapping):
        dom = mapping.keys()
        rng = [ mapping[d] for d in dom]
        #model = yapi.yices_model_from_map(len(dom), yapi.make_term_array(dom), yapi.make_term_array(rng))
        model = Yices.model_from_map(len(dom), yapi.make_term_array(dom), yapi.make_term_array(rng))
        if model == 0:
            raise YicesException('yices_model_from_map')
        return Model(model)


    def collect_defined_terms(self):
        defined_terms = yapi.term_vector_t()
        yapi.yices_init_term_vector(defined_terms)
        #yapi.yices_model_collect_defined_terms(self.model, defined_terms)
        Yices.model_collect_defined_terms(self.model, defined_terms)
        retval = []
        for i in range(0, defined_terms.size):
            retval.append(defined_terms.data[i])
        yapi.yices_delete_term_vector(defined_terms)
        return retval

    def dispose(self):
        assert self.model is not None
        #yapi.yices_free_model(self.model)
        Yices.free_model(self.model)
        self.model = None
        Model.__population -= 1


    def get_bool_value(self, term):
        ytval = ctypes.c_int32()
        errcode = yapi.yices_get_bool_value(self.model, term, ytval)
        if errcode == -1:
            raise YicesException('yices_get_bool_value')
        return bool(ytval.value)


    def get_integer_value(self, term):
        ytval = ctypes.c_int64()
        errcode = yapi.yices_get_int64_value(self.model, term, ytval)
        if errcode == -1:
            raise YicesException('yices_get_int64_value')
        return ytval.value

    def get_fraction_value(self, term):
        ytnum = ctypes.c_int64()
        ytden = ctypes.c_uint64()
        errcode = yapi.yices_get_rational64_value(self.model, term, ytnum, ytden)
        if errcode == -1:
            raise YicesException('yices_get_rational64_value')
        return Fraction(ytnum.value, ytden.value)


    def get_float_value(self, term):
        ytval = ctypes.c_double()
        errcode = yapi.yices_get_double_value(self.model, term, ytval)
        if errcode == -1:
            raise YicesException('yices_get_double_value')
        return ytval.value

    def get_scalar_value(self, term):
        """ Returns the index of the value. This is the low level version, and does not use yapi.yices_constant. """
        ytval = ctypes.c_int32()
        errcode = yapi.yices_get_scalar_value(self.model, term, ytval)
        if errcode == -1:
            raise YicesException('yices_get_scalar_value')
        return ytval.value


    def set_bool(self, term, val):
        """set the value of a boolean term."""
        yval = ctypes.c_int32()
        yval.value = 1 if val else 0
        errcode = yapi.yices_model_set_bool(self.model, term, val)
        if errcode == -1:
            raise YicesException('yices_model_set_bool')

    def set_integer(self, term, val):
        """set the value of an integer term."""
        yval = ctypes.c_int64()
        yval.value = val
        errcode = yapi.yices_model_set_int64(self.model, term, val)
        if errcode == -1:
            raise YicesException('yices_model_set_int64')

    def set_fraction(self, term, fraction):
        """set the value of an real term."""
        ytnum = ctypes.c_int64()
        ytnum.value = fraction.numerator
        ytden = ctypes.c_uint64()
        ytden.value = fraction.denominator
        errcode = yapi.yices_model_set_rational64(self.model, term, ytnum, ytden)
        if errcode == -1:
            raise YicesException('yices_model_set_rational64')

    def set_bv(self, term, integer):
        """set the value of an bv term."""
        ytnum = ctypes.c_int64()
        ytnum.value = integer
        errcode = yapi.yices_model_set_bv_int64(self.model, term, ytnum)
        if errcode == -1:
            raise YicesException('yices_model_set_bv_int64')

    def set_bv_from_array(self, term, int_array):
        """set the value of an bv term from an array of integers."""
        iarray = yapi.make_int32_array(int_array)
        errcode = yapi.yices_model_set_bv_from_array(self.model, term, len(int_array), iarray)
        if errcode == -1:
            raise YicesException('yices_model_set_bv_from_array')

    # new in 2.8.0
    def set_ff(self, term, value):
        """set the value of a finite-field term (a Python int). Versions of libyices after 2.8.0 reduce the value
        modulo the order of the field. Version 2.8.0 keeps the value as given."""
        with temp_mpz(value) as val:
            errcode = yapi.yices_model_set_ff_mpz(self.model, check_id(term), val)
            if errcode == -1:
                raise YicesException('yices_model_set_ff_mpz')

    # new in 2.7.0
    def set_term(self, var, value):
        """set the value of the uninterpreted term var to the constant term value."""
        errcode = yapi.yices_model_set_term(self.model, check_id(var), check_id(value))
        if errcode == -1:
            raise YicesException('yices_model_set_term')

    # new in 2.7.0
    def set_double(self, term, value):
        """set the value of a real term from a Python float, which must be finite (the library crashes on inf and nan)."""
        if not _is_finite(value, ctypes.c_double):
            raise YicesException(msg='Model.set_double: value must be a finite float, got {0!r}\n'.format(value))
        errcode = yapi.yices_model_set_double(self.model, check_id(term), value)
        if errcode == -1:
            raise YicesException('yices_model_set_double')

    # new in 2.7.0
    def set_float(self, term, value):
        """set the value of a real term from a Python float, rounded to single precision, which must stay finite."""
        if not _is_finite(value, ctypes.c_float):
            raise YicesException(msg='Model.set_float: value must be a float that is finite in single precision, got {0!r}\n'.format(value))
        errcode = yapi.yices_model_set_float(self.model, check_id(term), value)
        if errcode == -1:
            raise YicesException('yices_model_set_float')

    # new in 2.7.0
    def set_scalar(self, term, index):
        """set the value of a term of scalar or uninterpreted type to the constant with the given index."""
        errcode = yapi.yices_model_set_scalar(self.model, check_id(term), check_int32(index, 'Model.set_scalar: index'))
        if errcode == -1:
            raise YicesException('yices_model_set_scalar')

    # Values that are not atoms (tuples, mappings, functions) are described by node descriptors
    # (yapi.yval_t), which are only meaningful for the model that produced them.

    def get_yval(self, term):
        """Returns the node descriptor (a yapi.yval_t) of the value of the term in the model."""
        yval = yapi.yval_t()
        errcode = yapi.yices_get_value(self.model, check_id(term), yval)
        if errcode == -1:
            raise YicesException('yices_get_value')
        return yval

    # new in 2.7.0
    def set_yval(self, term, yval):
        """set the value of the uninterpreted term to the value described by the node descriptor yval."""
        errcode = yapi.yices_model_set_yval(self.model, check_id(term), _check_yval(yval))
        if errcode == -1:
            raise YicesException('yices_model_set_yval')

    # new in 2.8.0
    def make_tuple(self, yvals):
        """Returns the node descriptor of the tuple whose components are described by the list of node descriptors yvals."""
        if len(yvals) == 0:
            raise YicesException(msg='Model.make_tuple: yvals must not be empty\n')
        tup = yapi.yval_t()
        errcode = yapi.yices_model_make_tuple(self.model, len(yvals), _yval_array(yvals), tup)
        if errcode == -1:
            raise YicesException('yices_model_make_tuple')
        return tup

    # new in 2.8.0
    def set_tuple(self, term, yvals):
        """set the value of a tuple term to the tuple whose components are described by the list of node descriptors yvals."""
        if len(yvals) == 0:
            raise YicesException(msg='Model.set_tuple: yvals must not be empty\n')
        errcode = yapi.yices_model_set_tuple(self.model, check_id(term), len(yvals), _yval_array(yvals))
        if errcode == -1:
            raise YicesException('yices_model_set_tuple')

    # new in 2.8.0
    def make_mapping(self, args, value):
        """Returns the node descriptor of the mapping [args -> value] (both given as node descriptors)."""
        if len(args) == 0:
            # the library accepts this, but no function type has arity 0
            raise YicesException(msg='Model.make_mapping: args must not be empty\n')
        mapping = yapi.yval_t()
        errcode = yapi.yices_model_make_mapping(self.model, len(args), _yval_array(args), _check_yval(value), mapping)
        if errcode == -1:
            raise YicesException('yices_model_make_mapping')
        return mapping

    # new in 2.8.0
    def make_function(self, fun_type, mappings, default):
        """Returns the node descriptor of a function of type fun_type, given by a list of mappings and a default value."""
        fun = yapi.yval_t()
        errcode = yapi.yices_model_make_function(self.model, check_id(fun_type), len(mappings), _yval_array(mappings),
                                                 _check_yval(default), fun)
        if errcode == -1:
            raise YicesException('yices_model_make_function')
        return fun

    # new in 2.8.0
    def set_function(self, term, mappings, default):
        """set the value of a function term, given by a list of mappings and a default value (node descriptors)."""
        errcode = yapi.yices_model_set_function(self.model, check_id(term), len(mappings), _yval_array(mappings), _check_yval(default))
        if errcode == -1:
            raise YicesException('yices_model_set_function')

    # new in 2.8.0
    def get_ff_value(self, term):
        """Returns the value of a finite-field term as the pair (value, order) of Python ints."""
        with temp_mpz() as val, temp_mpz() as order:
            errcode = yapi.yices_get_ff_value(self.model, check_id(term), val, order)
            if errcode == -1:
                raise YicesException('yices_get_ff_value')
            return (mpz_int(val), mpz_int(order))

    # new in 2.8.0
    def clone(self):
        """Returns a copy of the model. As for every Model, the caller must dispose of it."""
        model = yapi.yices_model_clone(self.model)
        if model is None:
            raise YicesException('yices_model_clone')
        return Model(model)

    # new in 2.8.0
    def project(self, terms):
        """Returns a new model that has the values of this model for the given uninterpreted terms only."""
        model = yapi.yices_model_project(self.model, len(terms), yapi.make_term_array(check_ids(terms)))
        if model is None:
            raise YicesException('yices_model_project')
        return Model(model)

    # new in 2.8.0
    def export_value(self, dst, yval):
        """Copies the value described by yval (a node descriptor of this model) into the Model dst.

        Returns the node descriptor of the copy, which is only meaningful for dst.
        """
        exported = yapi.yval_t()
        errcode = yapi.yices_model_export_value(self.model, dst.model, _check_yval(yval), exported)
        if errcode == -1:
            raise YicesException('yices_model_export_value')
        return exported

    # The model's interpretation of division by zero is a function value (a node descriptor).
    # The setters must be used before any evaluation in the model, because the first evaluation
    # makes the default (constant-zero) interpretations explicit, and they can only be set once.

    def _get_zero_function(self, getter, name):
        fun = yapi.yval_t()
        if getter(self.model, fun) == -1:
            raise YicesException(name)
        return fun

    def _set_zero_function(self, setter, name, fun):
        if setter(self.model, _check_yval(fun)) == -1:
            raise YicesException(name)

    # new in 2.8.0
    def get_zero_rdiv_function(self):
        """Returns the node descriptor of the function that interprets division by zero for reals."""
        return self._get_zero_function(yapi.yices_model_get_zero_rdiv_function, 'yices_model_get_zero_rdiv_function')

    # new in 2.8.0
    def get_zero_idiv_function(self):
        """Returns the node descriptor of the function that interprets integer division by zero."""
        return self._get_zero_function(yapi.yices_model_get_zero_idiv_function, 'yices_model_get_zero_idiv_function')

    # new in 2.8.0
    def get_zero_mod_function(self):
        """Returns the node descriptor of the function that interprets modulo by zero."""
        return self._get_zero_function(yapi.yices_model_get_zero_mod_function, 'yices_model_get_zero_mod_function')

    # new in 2.8.0
    def set_zero_rdiv_function(self, fun):
        """Sets the interpretation of division by zero for reals to the function value fun (type real -> real)."""
        self._set_zero_function(yapi.yices_model_set_zero_rdiv_function, 'yices_model_set_zero_rdiv_function', fun)

    # new in 2.8.0
    def set_zero_idiv_function(self, fun):
        """Sets the interpretation of integer division by zero to the function value fun (type int -> int)."""
        self._set_zero_function(yapi.yices_model_set_zero_idiv_function, 'yices_model_set_zero_idiv_function', fun)

    # new in 2.8.0
    def set_zero_mod_function(self, fun):
        """Sets the interpretation of modulo by zero to the function value fun (type int -> int)."""
        self._set_zero_function(yapi.yices_model_set_zero_mod_function, 'yices_model_set_zero_mod_function', fun)

    def formula_true_in_model(self, term):
        return yapi.yices_formula_true_in_model(self.model, term) == 1
        #return Yices.formula_true_in_model(self.model, term) == 1

    def formulas_true_in_model(self, term_array):
        tarray = yapi.make_term_array(term_array)
        return yapi.yices_formulas_true_in_model(self.model, len(term_array), tarray) == 1
        #return Yices.yices_formulas_true_in_model(self.model, len(term_array), tarray) == 1

    def get_value_from_rational_yval(self, yval):
        if yapi.yices_val_is_int64(self.model, yval):
            val = ctypes.c_int64()
            errcode = yapi.yices_val_get_int64(self.model,  yval, val)
            if errcode == -1:
                raise YicesException('yices_val_get_int64')
            return val.value
        if yapi.yices_val_is_rational64(self.model, yval):
            ytnum = ctypes.c_int64()
            ytden = ctypes.c_uint64()
            errcode = yapi.yices_val_get_rational64(self.model,  yval, ytnum, ytden)
            if errcode == -1:
                raise YicesException('yices_val_get_rational64')
            return Fraction(ytnum.value, ytden.value)
        val = ctypes.c_double()
        errcode = yapi.yices_val_get_double(self.model,  yval, val)
        if errcode == -1:
            raise YicesException('yices_val_get_double')
        return val.value

    def get_value_from_ff_yval(self, yval):
        """Returns the value of a finite-field node as a Python int in the range [0, order)."""
        # temp_mpz raises a YicesException without GMP (the library would be given NULL mpz values)
        # and clears the two mpz objects, which this method used to leak
        with temp_mpz() as val, temp_mpz() as order:
            errcode = yapi.yices_val_get_ff(self.model, yval, val, order)
            if errcode == -1:
                raise YicesException('yices_val_get_ff')
            return mpz_int(val)

    def get_value_from_bool_yval(self, yval):
        value = ctypes.c_int32()
        errcode =  yapi.yices_val_get_bool(self.model, yval, value)
        if errcode == -1:
            raise YicesException('yices_val_get_bool')
        return bool(value.value)

    def get_value_from_scalar_yval(self, yval):
        value = ctypes.c_int32()
        typev = ctypes.c_int32()
        errcode =  yapi.yices_val_get_scalar(self.model, yval, value, typev)
        if errcode == -1:
            raise YicesException('yices_val_get_scalar')
        return yapi.yices_constant(typev.value, value.value)

    def get_value_from_bv_yval(self, yval):
        bvsize = yapi.yices_val_bitsize(self.model, yval)
        if bvsize <= 0:
            return None
        bvarray = yapi.make_empty_int32_array(bvsize)
        errcode = yapi.yices_val_get_bv(self.model, yval, bvarray)
        if errcode == -1:
            raise YicesException('yices_val_get_bv')
        return [ bvarray[i] for i in range(0, bvsize) ]

    #this problem is part of the gmp libpoly conundrum
    def get_value_from_algebraic_yval(self, yval):
        val = ctypes.c_double()
        errcode = yapi.yices_val_get_double(self.model,  yval, val)
        if errcode == -1:
            raise YicesException('yices_val_get_double')
        return val.value

    def get_value_from_tuple_yval(self, yval):
        tuple_size = yapi.yices_val_tuple_arity(self.model, yval)
        if tuple_size <= 0:
            return None
        yval_array = yapi.make_empty_yval_array(tuple_size)
        errcode = yapi.yices_val_expand_tuple(self.model, yval, yval_array)
        if errcode == -1:
            raise YicesException('yices_val_expand_tuple')
        retval = [ self.get_value_from_yval(yval_array[i]) for i in range(0, tuple_size) ]
        return tuple(retval)

    def get_value_from_mapping_yval(self, yval):
        mapping_size = yapi.yices_val_mapping_arity(self.model, yval)
        if mapping_size <= 0:
            return None
        ytgt = yapi.yval_t()
        ysrc = yapi.make_empty_yval_array(mapping_size)
        errcode = yapi.yices_val_expand_mapping(self.model, yval, ysrc, ytgt)
        if errcode == -1:
            raise YicesException('yices_val_expand_mapping')
        src = [self.get_value_from_yval(ysrc[i]) for i in range(0, mapping_size) ]
        tgt = self.get_value_from_yval(ytgt)
        return (tuple(src), tgt)

    def get_value_from_function_yval(self, yval):
        function_size = yapi.yices_val_function_arity(self.model, yval)
        if function_size <= 0:
            return None
        ydefault = yapi.yval_t()
        ymapping = yapi.yval_vector_t()
        yapi.yices_init_yval_vector(ymapping)
        errcode = yapi.yices_val_expand_function(self.model, yval, ydefault, ymapping)
        if errcode == -1:
            yapi.yices_delete_yval_vector(ymapping)
            raise YicesException('yices_val_expand_function')
        default = self.get_value_from_yval(ydefault)
        mapping = [ self.get_value_from_yval(ymapping.data[i]) for i in range(0, ymapping.size) ]
        dict_map = {}
        for (src, tgt) in mapping:
            dict_map[src] = tgt
        yapi.yices_delete_yval_vector(ymapping)
        def retfun(src):
            if src in dict_map:
                return dict_map[src]
            return default
        return retfun


    def get_value_from_yval(self, yval):
        tag = yval.node_tag
        if tag == Yval.BOOL:
            return self.get_value_from_bool_yval(yval)
        if tag == Yval.RATIONAL:
            return self.get_value_from_rational_yval(yval)
        if tag == Yval.SCALAR:
            return self.get_value_from_scalar_yval(yval)
        if tag == Yval.BV:
            return self.get_value_from_bv_yval(yval)
        if tag == Yval.ALGEBRAIC:
            return self.get_value_from_algebraic_yval(yval)
        if tag == Yval.FINITEFIELD:
            return self.get_value_from_ff_yval(yval)
        if tag == Yval.TUPLE:
            return self.get_value_from_tuple_yval(yval)
        if tag == Yval.MAPPING:
            return self.get_value_from_mapping_yval(yval)
        if tag == Yval.FUNCTION:
            return self.get_value_from_function_yval(yval)
        raise YicesException(msg='Model.get_value_from_yval: unexpected yval tag {0}\n'.format(tag))



    def get_value(self, term):
        yval = yapi.yval_t()
        errcode = yapi.yices_get_value(self.model, term, yval)
        if errcode == -1:
            raise YicesException('yices_get_value')
        return self.get_value_from_yval(yval)


    #yices tuples should be returned as python tuples

    #yices functions should be returned as closures (i.e functions)

    def get_value_as_term(self, term):
        return yapi.yices_get_value_as_term(self.model, term)

    def implicant_for_formula(self, term):
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            code = yapi.yices_implicant_for_formula(self.model, term, termv)
            retval = []
            if code != -1:
                for i in range(0, termv.size):
                    retval.append(termv.data[i])
            yapi.yices_delete_term_vector(termv)
            return retval
        except yapi.YicesAPIException as catastrophy:
            yapi.yices_delete_term_vector(termv)
            raise YicesException('implicant_for_formula') from catastrophy


    def implicant_for_formulas(self, term_array):
        tarray = yapi.make_term_array(term_array)
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            code = yapi.yices_implicant_for_formulas(self.model, len(term_array), tarray, termv)
            retval = []
            if code != -1:
                for i in range(0, termv.size):
                    retval.append(termv.data[i])
            yapi.yices_delete_term_vector(termv)
            return retval
        except yapi.YicesAPIException as catastrophy:
            yapi.yices_delete_term_vector(termv)
            raise YicesException('implicant_for_formulas') from catastrophy

    def generalize_model(self, term, elim_array, mode):
        var_array = yapi.make_term_array(elim_array)
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        errcode = yapi.yices_generalize_model(self.model, term, len(elim_array), var_array, mode, termv)
        if errcode == -1:
            yapi.yices_delete_term_vector(termv)
            raise YicesException('yices_generalize_model')
        retval = []
        for i in range(0, termv.size):
            retval.append(termv.data[i])
        yapi.yices_delete_term_vector(termv)
        return retval

    def generalize_model_array(self, term_array, elim_array, mode):
        tarray = yapi.make_term_array(term_array)
        var_array = yapi.make_term_array(elim_array)
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        errcode = yapi.yices_generalize_model_array(self.model, len(term_array), tarray, len(elim_array), var_array, mode, termv)
        if errcode == -1:
            yapi.yices_delete_term_vector(termv)
            raise YicesException('yices_generalize_model_array')
        retval = []
        for i in range(0, termv.size):
            retval.append(termv.data[i])
        yapi.yices_delete_term_vector(termv)
        return retval

    # new in 2.8.0
    def implicant_cubes_for_formula(self, term, max_cubes):
        """Returns up to max_cubes implicant cubes of the formula, as a list of lists of literals.

        Each cube is true in the model and implies the formula. Raises a YicesException if the formula is not true.
        max_cubes has no default, and 0 means no cap: the number of cubes can be exponential in the size
        of the formula (16 disjunctions of two atoms make 65536 cubes), so a cap should be a decision.
        """
        check_uint32(max_cubes, 'Model.implicant_cubes_for_formula: max_cubes')
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            if yapi.yices_implicant_cubes_for_formula(self.model, check_id(term), max_cubes, termv) == -1:
                raise YicesException('yices_implicant_cubes_for_formula')
            return _split_cubes(_collect_terms(termv))
        finally:
            yapi.yices_delete_term_vector(termv)

    # new in 2.8.0
    def implicant_cubes_for_formulas(self, term_array, max_cubes):
        """Same as implicant_cubes_for_formula for the conjunction of the formulas in term_array."""
        check_uint32(max_cubes, 'Model.implicant_cubes_for_formulas: max_cubes')
        tarray = yapi.make_term_array(check_ids(term_array))
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            if yapi.yices_implicant_cubes_for_formulas(self.model, len(term_array), tarray, max_cubes, termv) == -1:
                raise YicesException('yices_implicant_cubes_for_formulas')
            return _split_cubes(_collect_terms(termv))
        finally:
            yapi.yices_delete_term_vector(termv)

    # new in 2.8.0
    def generalize_model_with_budget(self, term, elim_array, mode, cube_budget):
        """Same as generalize_model, with a budget on the number of cubes.

        The budget is used by Model.GEN_BY_PROJ_WIDE only; the library treats any mode that it does not
        know as Model.GEN_DEFAULT, and ignores the budget then.
        """
        check_uint32(cube_budget, 'Model.generalize_model_with_budget: cube_budget')
        var_array = yapi.make_term_array(check_ids(elim_array))
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            errcode = yapi.yices_generalize_model_with_budget(self.model, check_id(term), len(elim_array), var_array,
                                                              check_uint32(mode, 'Model.generalize_model_with_budget: mode'),
                                                              cube_budget, termv)
            if errcode == -1:
                raise YicesException('yices_generalize_model_with_budget')
            return _collect_terms(termv)
        finally:
            yapi.yices_delete_term_vector(termv)

    # new in 2.8.0
    def generalize_model_array_with_budget(self, term_array, elim_array, mode, cube_budget):
        """Same as generalize_model_array, with a budget on the number of cubes.

        The budget is used by Model.GEN_BY_PROJ_WIDE only; the library treats any mode that it does not
        know as Model.GEN_DEFAULT, and ignores the budget then.
        """
        check_uint32(cube_budget, 'Model.generalize_model_array_with_budget: cube_budget')
        tarray = yapi.make_term_array(check_ids(term_array))
        var_array = yapi.make_term_array(check_ids(elim_array))
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            errcode = yapi.yices_generalize_model_array_with_budget(self.model, len(term_array), tarray,
                                                                    len(elim_array), var_array,
                                                                    check_uint32(mode, 'Model.generalize_model_array_with_budget: mode'),
                                                                    cube_budget, termv)
            if errcode == -1:
                raise YicesException('yices_generalize_model_array_with_budget')
            return _collect_terms(termv)
        finally:
            yapi.yices_delete_term_vector(termv)

    # new in 2.6.2
    # term support
    def support_for_term(self, term):
        """Returns the list of uninterpreted terms that fix the value of the given term in the model."""
        termv = yapi.term_vector_t()
        yapi.yices_init_term_vector(termv)
        try:
            code = yapi.yices_model_term_support(self.model, term, termv)
            retval = []
            if code != -1:
                for i in range(0, termv.size):
                    retval.append(termv.data[i])
            yapi.yices_delete_term_vector(termv)
            return retval
        except yapi.YicesAPIException as catastrophy:
            yapi.yices_delete_term_vector(termv)
            raise YicesException('support_for_term') from catastrophy

    # new in 2.6.2
    # term array support
    def support_for_terms(self, term_array):
        """Returns the list of uninterpreted terms that fix the value in the model of every term in the given array."""
        tarray = yapi.make_term_array(term_array)
        termv = yapi.term_vector_t()
        try:
            yapi.yices_init_term_vector(termv)
            code = yapi.yices_model_term_array_support(self.model, len(term_array), tarray, termv)
            retval = []
            if code != -1:
                for i in range(0, termv.size):
                    retval.append(termv.data[i])
            yapi.yices_delete_term_vector(termv)
            return retval
        except yapi.YicesAPIException as catastrophy:
            yapi.yices_delete_term_vector(termv)
            raise YicesException('support_for_terms') from catastrophy


    # printing

    def print_to_fd(self, fd, width=None, height=None, offset=None):
        if (width is None) or (height is None) or (offset is None):
            errcode = yapi.yices_print_model_fd(fd, self.model)
            if errcode == -1:
                raise YicesException('yices_print_model_fd')
        else:
            errcode = yapi.yices_pp_model_fd(fd, self.model, int(width), int(height), int(offset))
            if errcode == -1:
                raise YicesException('yices_pp_print_model_fd')

    def print_term_values(self, fd, term_array, width=None, height=None, offset=None):
        """Print the values of the terms in the model to the file descriptor, pretty print if width, height, and offset are supplied."""
        tarray = yapi.make_term_array(term_array)
        if (width is None) or (height is None) or (offset is None):
            yapi.yices_print_term_values_fd(fd, self.model, len(term_array), tarray)
        else:
            yapi.yices_pp_term_values_fd(fd, self.model, len(term_array), tarray, int(width), int(height), int(offset))


    def to_string(self, width, height, offset):
        #this gonna just have to leak
        return yapi.yices_model_to_string(self.model, int(width), int(height), int(offset))


    @staticmethod
    def population():
        """returns the current live population of Model objects."""
        return Model.__population
