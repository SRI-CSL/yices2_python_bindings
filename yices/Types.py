""" The Types class provides Pythonesque static methods for constructing and manipulating yices' types."""
import yices_api as yapi

from ._argcheck import check_id, check_ids, check_name, check_uint32
from ._mpz import mpz_int, temp_mpz
from .YicesException import YicesException

class Types:


    NULL_TYPE = -1
    BOOL      = yapi.yices_bool_type()
    INT       = yapi.yices_int_type()
    REAL      = yapi.yices_real_type()
    BV8       = yapi.yices_bv_type(8)
    BV16      = yapi.yices_bv_type(16)
    BV32      = yapi.yices_bv_type(32)
    BV64      = yapi.yices_bv_type(64)


    @staticmethod
    def bv_type(nbits, name=None):
        if nbits <= 0:
            raise YicesException(msg="nbits must be positive")
        tau = yapi.yices_bv_type(nbits)
        if name and not Types.set_name(tau, name):
            return None
        return tau

    # new in 2.8.0
    @staticmethod
    def ff_type(order, name=None):
        """Returns the finite-field type whose order (a Python int) is a prime number.

        Raises a YicesException if the order is not a prime, or if the GMP library is not available.
        """
        with temp_mpz(order) as order_mpz:
            tau = yapi.yices_ff_type(order_mpz)
        if tau == Types.NULL_TYPE:
            raise YicesException('yices_ff_type')
        if name and not Types.set_name(tau, name):
            return None
        return tau

    @staticmethod
    def bool_type(name=None):
        tau = yapi.yices_bool_type()
        if name and not Types.set_name(tau, name):
            return None
        return tau

    @staticmethod
    def int_type(name=None):
        tau = yapi.yices_int_type()
        if name and not Types.set_name(tau, name):
            return None
        return tau

    @staticmethod
    def real_type(name=None):
        tau = yapi.yices_real_type()
        if name and not Types.set_name(tau, name):
            return None
        return tau

    @staticmethod
    def new_scalar_type(card, name=None):
        if card <= 0:
            raise YicesException(msg="new_scalar_type: card must be positive")
        tau = yapi.yices_new_scalar_type(card)
        if name and not Types.set_name(tau, name):
            return None
        return tau

    @staticmethod
    def new_uninterpreted_type(name=None):
        tau = yapi.yices_new_uninterpreted_type()
        if name and not Types.set_name(tau, name):
            return None
        return tau

    @staticmethod
    def new_tuple_type(types,  name=None):
        tau = -1
        tlen = len(types)
        if tlen <= 0:
            raise YicesException(msg="new_tuple_type: len(types) must be positive")
        if tlen == 1:
            tau = yapi.yices_tuple_type1(types[0])
        elif tlen == 2:
            tau = yapi.yices_tuple_type2(types[0], types[1])
        elif tlen == 3:
            tau = yapi.yices_tuple_type3(types[0], types[1], types[2])
        else:
            tarray = yapi.make_type_array(types)
            tau = yapi.yices_tuple_type(tlen, tarray)
        if tau == Types.NULL_TYPE:
            raise YicesException('yices_tuple_type')
        if name and not Types.set_name(tau, name):
            return None
        return tau


    @staticmethod
    def new_function_type(doms, rng, name=None):
        tau = -1
        dlen = len(doms)
        if dlen <= 0:
            raise YicesException(msg="new_function_type: len(doms) must be positive")
        if dlen == 1:
            tau = yapi.yices_function_type1(doms[0], rng)
        elif dlen == 2:
            tau = yapi.yices_function_type2(doms[0], doms[1], rng)
        elif dlen == 3:
            tau = yapi.yices_function_type3(doms[0], doms[1], doms[2], rng)
        else:
            darray = yapi.make_type_array(doms)
            tau = yapi.yices_function_type(dlen, darray, rng)
        if tau == Types.NULL_TYPE:
            raise YicesException('yices_function_type')
        if name and not Types.set_name(tau, name):
            return None
        return tau



    @staticmethod
    def declare_enum(name, element_names):
        """Declares a new scalar type with the given element_names, which
        should all be distinct.

        It returns the yices term for the type, and the list of yices terms
        corresponding to the element with the associated name.
        """
        assert name
        assert element_names
        cardinality = len(element_names)
        tau =  yapi.yices_new_scalar_type(cardinality)
        if not Types.set_name(tau, name):
            return (None, None)
        elements = [None] * cardinality
        for i in range(0, cardinality):
            elements[i] = yapi.yices_constant(tau, i)
            ni = element_names[i]
            errcode = yapi.yices_set_term_name(elements[i], ni)
            if errcode == -1:
                raise YicesException('yices_set_term_name')
        return (tau, elements)

    # type macros and constructors
    #
    # N.B. a macro id is an int, but it is not a type: it is only meaningful to the
    # functions below. Macro ids are never reused after delete_type_macro, and the
    # types instantiated before the deletion remain valid (this needs a libyices
    # with the fixes of SRI-CSL/yices2#758).

    # new in 2.7.0
    @staticmethod
    def type_variable(index):
        """Returns the type variable with the given index (for use in the body of a type macro)."""
        tau = yapi.yices_type_variable(check_uint32(index, 'Types.type_variable: index'))
        if tau == Types.NULL_TYPE:
            raise YicesException('yices_type_variable')
        return tau

    # new in 2.7.0
    @staticmethod
    def type_constructor(name, arity):
        """Creates a type constructor with the given name and arity (arity >= 1), and returns its macro id."""
        macro = yapi.yices_type_constructor(check_name(name, 'Types.type_constructor'),
                                            check_uint32(arity, 'Types.type_constructor: arity'))
        if macro == -1:
            raise YicesException('yices_type_constructor')
        return macro

    # new in 2.7.0
    @staticmethod
    def type_macro(name, tvars, body):
        """Creates a type macro and returns its macro id.

        - tvars is a non-empty list of distinct type variables (see type_variable)
        - body is a type, usually built from the type variables
        """
        macro = yapi.yices_type_macro(check_name(name, 'Types.type_macro'), len(tvars),
                                      yapi.make_type_array(check_ids(tvars)), check_id(body))
        if macro == -1:
            raise YicesException('yices_type_macro')
        return macro

    # new in 2.7.0
    @staticmethod
    def instance_type(macro, types):
        """Instantiates the macro or constructor with the given macro id on the list of types."""
        tau = yapi.yices_instance_type(check_id(macro), len(types), yapi.make_type_array(check_ids(types)))
        if tau == Types.NULL_TYPE:
            raise YicesException('yices_instance_type')
        return tau

    # new in 2.7.0
    @staticmethod
    def get_macro_by_name(name):
        """Returns the macro id of the macro or constructor with the given name, or None if there is none."""
        macro = yapi.yices_get_macro_by_name(check_name(name, 'Types.get_macro_by_name'))
        if macro == -1:
            return None
        return macro

    # new in 2.7.0
    @staticmethod
    def delete_type_macro(macro):
        """Deletes the macro or constructor with the given macro id; its name no longer refers to it.

        Raises a YicesException if the id is not valid (for instance if it was already deleted).
        N.B. the library reports this only through its error state, so any error pending from an
        earlier call is cleared first.
        """
        macro = check_id(macro, 'Types.delete_type_macro: macro')
        yapi.yices_clear_error()
        yapi.yices_delete_type_macro(macro)
        if yapi.yices_error_code() != yapi.YICES_NO_ERROR:
            raise YicesException('yices_delete_type_macro')

    # new in 2.7.0
    @staticmethod
    def remove_type_macro_name(name):
        """Removes the name of a macro or constructor, which stays usable through its macro id (no-op for an unknown name)."""
        yapi.yices_remove_type_macro_name(check_name(name, 'Types.remove_type_macro_name'))


    # recognizers

    @staticmethod
    def is_bool(tau):
        return bool(yapi.yices_type_is_bool(tau))

    @staticmethod
    def is_int(tau):
        return bool(yapi.yices_type_is_int(tau))

    @staticmethod
    def is_real(tau):
        return bool(yapi.yices_type_is_real(tau))

    @staticmethod
    def is_arithmetic(tau):
        return bool(yapi.yices_type_is_arithmetic(tau))

    @staticmethod
    def is_bitvector(tau):
        return bool(yapi.yices_type_is_bitvector(tau))

    # new in 2.8.0 (yices_type_is_ff itself is new in libyices 2.8.1: it is not in the 2.8.0 release)
    @staticmethod
    def is_ff(tau):
        """Returns True if tau is a finite-field type.

        Raises a YicesException if the library is too old to have yices_type_is_ff (libyices 2.8.1).
        """
        tau = check_id(tau, 'Types.is_ff: tau')
        try:
            return bool(yapi.yices_type_is_ff(tau))
        except yapi.YicesAPIException as exc:
            raise YicesException(msg=str(exc)) from exc

    @staticmethod
    def is_scalar(tau):
        return bool(yapi.yices_type_is_scalar(tau))

    @staticmethod
    def is_uninterpreted(tau):
        return bool(yapi.yices_type_is_uninterpreted(tau))

    @staticmethod
    def is_tuple(tau):
        return bool(yapi.yices_type_is_tuple(tau))

    @staticmethod
    def is_function(tau):
        return bool(yapi.yices_type_is_function(tau))

    @staticmethod
    def is_subtype(tau0, tau1):
        return bool(yapi.yices_test_subtype(tau0, tau1))

    @staticmethod
    def compatible_types(tau0, tau1):
        return bool(yapi.yices_compatible_types(tau0, tau1))

    # type deconstruction

    @staticmethod
    def bvtype_size(tau):
        retval = yapi.yices_bvtype_size(tau)
        if retval == 0:
            raise YicesException('yices_bvtype_size')
        return retval

    @staticmethod
    def scalar_type_card(tau):
        retval = yapi.yices_scalar_type_card(tau)
        if retval == 0:
            raise YicesException('yices_scalar_type_card')
        return retval

    # new in 2.8.0 (yices_ff_type_order itself is new in libyices 2.8.1: it is not in the 2.8.0 release)
    @staticmethod
    def ff_type_order(tau):
        """Returns the order of the finite-field type tau, as a Python int.

        Raises a YicesException if tau is not a finite-field type, or if the library is too old
        to have yices_ff_type_order (libyices 2.8.1).
        """
        tau = check_id(tau, 'Types.ff_type_order: tau')
        with temp_mpz() as order:
            try:
                errcode = yapi.yices_ff_type_order(tau, order)
            except yapi.YicesAPIException as exc:
                raise YicesException(msg=str(exc)) from exc
            if errcode == -1:
                raise YicesException('yices_ff_type_order')
            return mpz_int(order)

    @staticmethod
    def num_children(tau):
        retval = yapi.yices_type_num_children(tau)
        if retval == -1:
            raise YicesException('yices_type_num_children')
        return retval

    @staticmethod
    def child(tau, i):
        retval = yapi.yices_type_child(tau, i)
        if retval == Types.NULL_TYPE:
            raise YicesException('yices_type_child')
        return retval

    @staticmethod
    def children(tau):
        typev = yapi.type_vector_t()
        yapi.yices_init_type_vector(typev)
        errcode = yapi.yices_type_children(tau, typev)
        if errcode == -1:
            yapi.yices_delete_type_vector(typev)
            raise YicesException('yices_type_children')
        retval = []
        for i in range(0, typev.size):
            retval.append(typev.data[i])
        yapi.yices_delete_type_vector(typev)
        return retval


   # parsing

    @staticmethod
    def parse_type(s):
        return yapi.yices_parse_type(s)


    # names

    @staticmethod
    def set_name(tau, name):
        if name is None:
            return False
        errcode = yapi.yices_set_type_name(tau, name)
        if errcode == -1:
            raise YicesException('yices_set_type_name')
        return True

    @staticmethod
    def remove_name(name):
        if name is None:
            return False
        yapi.yices_remove_type_name(name)
        return True


    @staticmethod
    def clear_name(tau):
        errcode = yapi.yices_clear_type_name(tau)
        return errcode == 0

    @staticmethod
    def get_name(tau):
        name = yapi.yices_get_type_name(tau)
        if name == 0:
            return None
        return name

    @staticmethod
    def get_by_name(name):
        return  yapi.yices_get_type_by_name(name)

    # printing

    @staticmethod
    def print_to_fd(fd, tau, width, height, offset):
        errcode = yapi.yices_pp_type_fd(fd, tau, int(width), int(height), int(offset))
        if errcode == -1:
            raise YicesException('yices_pp_type_fd')


    @staticmethod
    def to_string(tau, width, height, offset):
        retval = yapi.yices_type_to_string(tau, int(width), int(height), int(offset))
        if retval == 0:
            raise YicesException('yices_type_to_string')
        return retval
