from intbase import InterpreterBase, ErrorType
from brewparse import parse_program
from collections import defaultdict
import enum

class Type(enum.Enum):
    NIL = 0
    INT = 1
    STRING = 2
    BOOL = 3
    OBJECT = 4
    VOID = 5
    FUNCTION = 6
    INTERFACE=7

class Value:
    def __init__(self, t=None, v=None):
        if t is None:
            self.t = Type.NIL
            self.v = None
        else:
            self.t = t
            self.v = v

class Environment:
    def __init__(self):
        self.env = []

    def enter_block(self):
        self.env[-1].append({})

    def exit_block(self):
        self.env[-1].pop()

    def enter_func(self):
        self.env.append([{}])

    def exit_func(self):
        self.env.pop()

    # define new variable at function scope
    def fdef(self, varname):
        if self.exists(varname):
            return False
        top_env = self.env[-1]
        top_env[0][varname] = Value()
        return True

    def exists(self, varname):
        for block in self.env[-1]:
            if varname in block:
                return True
        return False

    def get(self, varname):
        top_env = self.env[-1]
        for block in top_env:
            if varname in block:
                stored = block[varname]
                if type(stored) is tuple and stored[0] == "REF":
                    a, container, name = stored 
                    return container[name]
                return stored
        return None

    def set(self, varname, value,ref=False):
        if not self.exists(varname):
            return False
        top_env = self.env[-1]
        for block in top_env:
            if varname in block:
                stored = block[varname]
                if ref:
                    container, name = value
                    block[varname] = ("REF", container, name)
                    return True
                if type(stored) is tuple and stored[0] == "REF":
                    a, container, name = stored
                    container[name] = value
                    return True
                block[varname] = value
        return True


class Interpreter(InterpreterBase):
    def __init__(self, console_output=True, inp=None, trace_output=False):
        super().__init__(console_output, inp)
        self.funcs = {}
        self.env = Environment()
        self.bops = {"+", "-", "*", "/", "==", "!=", ">", ">=", "<", "<=", "||", "&&"}
        self.interfaces = {}

    def run(self, program):
        ast = parse_program(program)
        self.__create_function_table(ast)
        if ast.get("interfaces"):
            self.__handle_interface(ast)
        self.__run_fcall(self.__get_function("main", tuple()))

    def __handle_interface(self, ast):
        for interface in ast.get("interfaces"):
            name = interface.get("name")
            if len(name) != 1 or not name.isupper():
                super().error(ErrorType.NAME_ERROR, "Interface has invalid name")
            fields = interface.get("fields")
            self.interfaces[name] = {"vars":[], "funcs":{}}
            for field in fields:
                field_name = field.get("name")
                ret_type = field_name[-1]
                if ret_type not in {"i","s","b","o","v","f"} and not ret_type.isupper():
                    super().error(ErrorType.TYPE_ERROR, "interface func has invalid return type")
                if field.elem_type == "field_func":
                    if field_name[-1] != "f":
                        super().error(ErrorType.NAME_ERROR, "interface func field must end in f")
                    params = field.get("params")
                    for p in params:
                        if p.get("name")[-1] not in {"i","s","b","o","f"}:
                            super().error(ErrorType.TYPE_ERROR, "interface func has invalid param type")
                    self.interfaces[name]["funcs"][field_name] = params
                else:
                    self.interfaces[name]["vars"].append(field_name)
        
    
    #switching from length of arguments to actual argument types approach
    def __create_function_table(self, ast):
        # self.funcs = {}
        for func in ast.get("functions"):
            name = func.get("name")
            ret_type = ""
            if name != "main":
                ret_type = name[-1]
            else:
                ret_type = "v"
            valid_rt = {"i", "o", "b", "s", "v", "f"}
            if ret_type not in valid_rt:
                super().error(ErrorType.TYPE_ERROR, "Yo. Funciton has invalid return type")
            args = func.get("args")
            valid_types = {"i", "o", "b", "s", "f"}
            arg_types = []
            for arg in args:
                if arg.get("name")[-1] not in valid_types and not arg.get("name")[-1].isupper():
                    super().error(ErrorType.TYPE_ERROR, "Yo. Parameters have unrecognized types.")
                if arg.get("name")[-1].isupper():
                    arg_types.append("o")
                    continue
                else:
                    arg_types.append(arg.get("name")[-1])
            k = (name, tuple(arg_types))
            if k in self.funcs:
                super().error(ErrorType.NAME_ERROR, "Duplicate function error!")
            self.funcs[k] = func 

    def __get_function(self, name, arg_types):
        if (name, arg_types) not in self.funcs:
            super().error(ErrorType.NAME_ERROR, "function not found")
        return self.funcs[(name, arg_types)]

    def __run_vardef(self, statement):
        name = statement.get("name")
        defaults = {"i":Value(Type.INT, 0), "s":Value(Type.STRING, ""), "b":Value(Type.BOOL, False), "o":Value(Type.OBJECT, None), "f":Value(Type.FUNCTION, None)}
        last = name[-1]
        if last.isupper():
            if not self.env.fdef(name):
                super().error(ErrorType.NAME_ERROR, "variable already defined")
            self.env.set(name, Value(Type.OBJECT, None))
            return
        if last not in defaults:
            super().error(ErrorType.TYPE_ERROR, "Unrecognized variable type")
        if not self.env.fdef(name):
            super().error(ErrorType.NAME_ERROR, "variable already defined")
        self.env.set(name, defaults[last])

    def __run_bvardef(self, statement):
        name = statement.get("name")
        defaults = {"i":Value(Type.INT, 0), "s":Value(Type.STRING, ""), "b":Value(Type.BOOL, False), "o":Value(Type.OBJECT, None), "f":Value(Type.FUNCTION, None)}
        last = name[-1]
        if last.isupper():
            if self.env.exists(name):
                super().error(ErrorType.NAME_ERROR, "variable already defined")
            cur_block[name] = Value(Type.OBJECT, None)
            return
        if last not in defaults:
            super().error(ErrorType.TYPE_ERROR, "Unrecognized variable type")
        if self.env.exists(name):
            super().error(ErrorType.NAME_ERROR, "variable already defined")
        frame = self.env.env[-1]
        cur_block = frame[-1]
        cur_block[name] = defaults[last]
    
    def __run_conversion(self, expression):
        type = expression.get("to_type")
        expr = self.__eval_expr(expression.get("expr"))
        if expr.t == Type.OBJECT:
            super().error(ErrorType.TYPE_ERROR, "Cannot do conversion for object")
        if type == "int":
            val = expr.v
            if expr.t == Type.INT:
                val = int(val)
            elif expr.t == Type.STRING:
                try:
                    val = int(expr.v) 
                except:
                    super().error(ErrorType.Type_ERROR, "problem parsing digits")
            elif expr.t == Type.BOOL:
                if val:
                    val = 1
                else:
                    val = 0
        
            return(Value(Type.INT, val))
        elif type == "str":
            val = expr.v
            if expr.t == Type.STRING:
                pass
            elif expr.t == Type.STRING:
                try:
                    val = str(expr.v) 
                except:
                    super().error(ErrorType.Type_ERROR, "problem parsing digits")
            elif expr.t == Type.BOOL:
                if val:
                    val = "true"
                else:
                    val = "false"  
            return(Value(Type.STRING, val))     
        elif type == "bool":
            val = expr.v
            if expr.t == Type.BOOL:
                pass
            elif expr.t == Type.INT:
                if expr.v == 0:
                    val = False 
                else:
                    val = True
            elif expr.t == Type.STRING:
                if expr.v == "":
                    val = False 
                else:
                    val = True 
            return(Value(Type.BOOL, val))     
        super().error(ErrorType.FAULT_ERROR, "shouldn't be here")
        
    def __interface_assign(self, statement):
        name = statement.get("var")
        if name[-1] not in self.interfaces:
            super().error(ErrorType.NAME_ERROR, "interface doesn't exist")
        int_dict = self.interfaces[name[-1]]
        obj = self.__eval_expr(statement.get("expression"))
        if obj.t != Type.OBJECT or obj.v == None:
            super().error(ErrorType.TYPE_ERROR, "interface must only be assigned to variables of type object that are not empty")
        obj_values = obj.v
        # print("obj: ", end="")
        # print(obj_values)
        # print("interfaces: ", end="")
        # print(int_dict["vars"])
        for var in int_dict["vars"]:
            if var not in obj_values:
                super().error(ErrorType.TYPE_ERROR, "object incompatible because it lacks an interface field variable")
        for func, param_dict in int_dict["funcs"].items():
            if func not in obj_values:
                super().error(ErrorType.TYPE_ERROR, "object incompatible because it lacks an interface func variable")
            obj_func = obj_values[func]
            if obj_func.t != Type.FUNCTION:
                super().error(ErrorType.TYPE_ERROR, "not of function type")
            obj_params = obj_func.get("args")
            if len(param_dict) != len(obj_params):
                super().error(ErrorType.TYPE_ERROR, "incorrect number of parameters")
            for p, op in zip(param_dict, obj_params):
                if p.dict["ref"] != op.dict["ref"]:
                    super().error(ErrorType.TYPE_ERROR, "incorrect parameter compatibility")
                p_type = p.dict["name"][-1]
                op_type = op.dict["name"][-1]
                if p_type in "isbf":
                   if p_type != op_type:
                        super().error(ErrorType.TYPE_ERROR, "incorrect parameter compatibility")
                elif p_type == "o":
                    if not((op_type == "o") or op_type.isupper()):
                        super().error(ErrorType.TYPE_ERROR, "incorrect parameter compatibility")     
                elif p_type.isupper():
                    if p_type != op_type:
                        super().error(ErrorType.TYPE_ERROR, "incorrect parameter compatibility")
                else:
                    super().error(ErrorType.TYPE_ERROR, "incorrect parameter compatibility")
                          
        self.env.set(name, Value(Type.OBJECT, obj.v))
                
        
    def __run_assign(self, statement):
        name = statement.get("var")
        if name is None:
            name = statement.get("name")  
        value = self.__eval_expr(statement.get("expression"))
        last = name[-1]
        type_map = {"i":Type.INT, "s":Type.STRING, "b":Type.BOOL, "o":Type.OBJECT, "f":Type.FUNCTION}
        if "." in name:
            return self.__obj_assign(statement)
        if last.isupper():
            return self.__interface_assign(statement)
        if value.t == Type.VOID:
            super().error(ErrorType.TYPE_ERROR, "Cannot assign void to variable")
       
        if not self.env.exists(name):
            super().error(ErrorType.NAME_ERROR, "variable not defined")
        if last not in type_map:
            super().error(ErrorType.TYPE_ERROR, "Unrecognized variable type")
        if value.t != type_map[last]:
            super().error(ErrorType.TYPE_ERROR, "Incompatible type and value")
        self.env.set(name, value)
        
    def __obj_assign(self, statement):
        name = statement.get("var")
        value = self.__eval_expr(statement.get("expression"))
        names_by_dot = name.split('.')
        first_name = names_by_dot[0]
        if not self.env.exists(first_name):
            super().error(ErrorType.NAME_ERROR, "variable not defined")
        if first_name[-1] != "o" and not first_name[-1].isupper():
            super().error(ErrorType.TYPE_ERROR, "cannot use . with non-objects")
        first_val = self.env.get(first_name)
        if first_val.t != Type.OBJECT:
            super().error(ErrorType.TYPE_ERROR, "var is not an object")
        if first_val.v is None:
            super().error(ErrorType.FAULT_ERROR, "cannot assign fields to nils")
        obj = first_val.v 
        n = len(names_by_dot)
        for field in names_by_dot[1:n-1]:
            if field not in obj:
                super().error(ErrorType.NAME_ERROR, "field does not exist")
            field_val = obj[field]
            if field_val.t != Type.OBJECT:
                super().error(ErrorType.TYPE_ERROR, "root obj must be object-typed to add val")
            if field_val.v is None:
                super().error(ErrorType.FAULT_ERROR, "nil dereference")
            obj = obj[field].v
        last_name = names_by_dot[-1]
        type_map = {"i": Type.INT, "s": Type.STRING, "b": Type.BOOL, "o": Type.OBJECT}
        if last_name[-1] in type_map:
            expected_type = type_map[last_name[-1]]
        elif last_name[-1].isupper():
            expected_type = Type.OBJECT
        else:
            super().error(ErrorType.TYPE_ERROR, "unrecognized type")
        if value.t != expected_type:
            super().error(ErrorType.TYPE_ERROR, "Incompatible types")
        obj[last_name] = value
        
    def __handle_input(self, fcall_name, args):
        """Handle inputi and inputs function calls"""
        if len(args) > 1:
            super().error(ErrorType.NAME_ERROR, "too many arguments for input function")

        if args:
            self.__handle_print(args)

        res = super().get_input()

        return (
            Value(Type.INT, int(res))
            if fcall_name == "inputi"
            else Value(Type.STRING, res)
        )

    def __handle_print(self, args):
        """Handle print function calls"""
        out = ""

        for arg in args:
            c_out = self.__eval_expr(arg)
            if c_out.t == Type.BOOL:
                out += str(c_out.v).lower()
            else:
                out += str(c_out.v)

        super().output(out)

        return Value(Type.VOID, None)
    
    def __find_ref(self, node):
        path = node.get("name")
        fields = path.split(".")
        ref_0 = fields[0]
        caller_frame = self.env.env[-2]
        boi = None
        for block in caller_frame:
            if ref_0 in block:
                boi = block
                break
        if not boi:
            super().error(ErrorType.NAME_ERROR, "couldn't find ref variable anywhere")
        if "." not in path:
            container = boi
            name = ref_0
            stored = container[name]
            while type(stored) is tuple and stored[0] == "REF":
                container, name = stored[1], stored[2]
                stored = container[name]
            return (container, name)
        stored = boi[ref_0]
        while type(stored) is tuple and stored[0] == "REF":
            container, name = stored[1], stored[2]
            stored = container[name]
        first_val = stored
        if first_val.t != Type.OBJECT:
            super().error(ErrorType.TYPE_ERROR, "root obj must be object-typed to add val")
        if first_val.v is None:
            super().error(ErrorType.FAULT_ERROR, "nil dereference")
        obj = first_val.v
        n = len(fields)
        for field in fields[1:n-1]: 
            if field not in obj:
                super().error(ErrorType.NAME_ERROR, "field does not exist")
            val = obj[field]
            if val.t != Type.OBJECT:
                super().error(ErrorType.TYPE_ERROR, "root obj must be object-typed to add val")
            if val.v is None:
                super().error(ErrorType.FAULT_ERROR, "nil dereference")
            obj = val.v
        last_name = fields[-1]
        return(obj, last_name)


    def __run_fcall(self, func_call_ast):
        fcall_name, args = func_call_ast.get("name"), func_call_ast.get("args")
        
        if fcall_name == "inputi" or fcall_name == "inputs":
            return self.__handle_input(fcall_name, args)

        if fcall_name == "print":
            return self.__handle_print(args)
        
        type_to_sig = {Type.INT:"i", Type.BOOL:"b", Type.OBJECT:"o", Type.STRING:"s", Type.NIL:"o", Type.FUNCTION:"f"}
        type_map = {"i":Type.INT, "s":Type.STRING, "b":Type.BOOL, "o":Type.OBJECT, "v":Type.VOID, "f":Type.FUNCTION}
        defaults = {Type.INT:Value(Type.INT, 0), 
                    Type.STRING:Value(Type.STRING, ""), 
                    Type.BOOL:Value(Type.BOOL, False), 
                    Type.OBJECT:Value(Type.OBJECT, None), 
                    Type.VOID:Value(Type.VOID, None),
                    Type.FUNCTION:Value(Type.FUNCTION, None)}
                    
        actual_args = [self.__eval_expr(a) for a in args] #actual values
        for val in actual_args:
            if val.t == Type.VOID:
                super().error(ErrorType.TYPE_ERROR, "void can't be passed in as arg")
        sig = tuple(type_to_sig[arg.t] for arg in actual_args)
        func_def = self.__get_function(fcall_name, sig)

        formal_args = [a.get("name") for a in func_def.get("args")] #names of passed in args
        fa_nodes = func_def.get("args")
        self.env.enter_func()
        for formal, actual, node, arg_node in zip(formal_args, actual_args, fa_nodes, args):
            if node.get("ref"):
                ref_arg = self.__find_ref(arg_node)
                self.env.fdef(formal)
                self.env.set(formal, ref_arg, ref=True)
            else:
                self.env.fdef(formal)
                self.env.set(formal, actual)
        ret_c = func_def.get("name")[-1]
        if fcall_name == "main":
            ret_c = "v"
        ret_type = type_map[ret_c]
        res, ret = self.__run_statements(func_def.get("statements"), ret_type)
        self.env.exit_func()
        if not ret:
            res = defaults[ret_type]
        return res

    def __run_if(self, statement, ret_type=None):
        cond = self.__eval_expr(statement.get("condition"))

        if cond.t != Type.BOOL:
            super().error(ErrorType.TYPE_ERROR, "condition must be boolean")

        self.env.enter_block()

        res, ret = None, False

        if cond.v:
            res, ret = self.__run_statements(statement.get("statements"), ret_type)
        elif statement.get("else_statements"):
            res, ret = self.__run_statements(statement.get("else_statements"), ret_type)

        self.env.exit_block()

        return res, ret

    def __run_while(self, statement, ret_type):
        res, ret = Value(), False
        while True:
            cond = self.__eval_expr(statement.get("condition"))

            if cond.t != Type.BOOL:
                super().error(ErrorType.TYPE_ERROR, "condition must be boolean")

            if not cond.v:
                break

            self.env.enter_block()
            res, ret = self.__run_statements(statement.get("statements"), ret_type)
            self.env.exit_block()
            
            if ret:
                break
        return res, ret

    def __run_return(self, statement, ret_type):
        expr = statement.get("expression")
        defaults = {Type.INT:Value(Type.INT, 0), 
                    Type.STRING:Value(Type.STRING, ""), 
                    Type.BOOL:Value(Type.BOOL, False), 
                    Type.OBJECT:Value(Type.OBJECT, None), 
                    Type.VOID:Value(Type.VOID, None)}
        if expr is None:
            return (defaults[ret_type], True)
            
        val = self.__eval_expr(expr)
        if val.t != ret_type:
            super().error(ErrorType.TYPE_ERROR, "returned value doesn't match return type")
        return (val, True)

    def __run_statements(self, statements, ret_type=None):
        res, ret = Value(), False

        for statement in statements:
            kind = statement.elem_type
            if kind == self.VAR_DEF_NODE:
                self.__run_vardef(statement)
            elif kind == "bvardef":
                self.__run_bvardef(statement)
            elif kind == "=":
                self.__run_assign(statement)
            elif kind == self.FCALL_NODE:
                self.__run_fcall(statement)
            elif kind == self.IF_NODE:
                res, ret = self.__run_if(statement, ret_type)
                if ret:
                    break
            elif kind == self.WHILE_NODE:
                res, ret = self.__run_while(statement, ret_type)
                if ret:
                    break
            elif kind == self.RETURN_NODE:
                res, ret = self.__run_return(statement, ret_type)
                break

        return res, ret

    def __eval_binary_op(self, kind, vl, vr):
        """Evaluate binary operations"""
        tl, tr = vl.t, vr.t
        vl_val, vr_val = vl.v, vr.v

        if kind == "==":
            return Value(Type.BOOL, tl == tr and vl_val == vr_val)
        if kind == "!=":
            return Value(Type.BOOL, not (tl == tr and vl_val == vr_val))

        if tl == Type.STRING and tr == Type.STRING:
            if kind == "+":
                return Value(Type.STRING, vl_val + vr_val)

        if tl == Type.INT and tr == Type.INT:
            if kind == "+":
                return Value(Type.INT, vl_val + vr_val)
            if kind == "-":
                return Value(Type.INT, vl_val - vr_val)
            if kind == "*":
                return Value(Type.INT, vl_val * vr_val)
            if kind == "/":
                return Value(Type.INT, vl_val // vr_val)
            if kind == "<":
                return Value(Type.BOOL, vl_val < vr_val)
            if kind == "<=":
                return Value(Type.BOOL, vl_val <= vr_val)
            if kind == ">":
                return Value(Type.BOOL, vl_val > vr_val)
            if kind == ">=":
                return Value(Type.BOOL, vl_val >= vr_val)

        if tl == Type.BOOL and tr == Type.BOOL:
            if kind == "&&":
                return Value(Type.BOOL, vl_val and vr_val)
            if kind == "||":
                return Value(Type.BOOL, vl_val or vr_val)

        super().error(ErrorType.TYPE_ERROR, "invalid binary operation")

    def __eval_expr(self, expr):
        kind = expr.elem_type

        if kind == self.INT_NODE:
            return Value(Type.INT, expr.get("val"))
        if kind == "convert":
            return self.__run_conversion(expr)
        if kind == self.STRING_NODE:
            return Value(Type.STRING, expr.get("val"))

        if kind == self.BOOL_NODE:
            return Value(Type.BOOL, expr.get("val"))

        if kind == self.NIL_NODE:
            return Value(Type.OBJECT, None)

        if kind ==  "@":
                return Value(Type.OBJECT, {})
        
        if kind == self.QUALIFIED_NAME_NODE:
            var_name = expr.get("name")
            if "." not in var_name:
                if not self.env.exists(var_name):
                    super().error(ErrorType.NAME_ERROR, "variable not defined")
                return self.env.get(var_name)
            names_by_dot = var_name.split('.')
            first_name = names_by_dot[0]
            if not self.env.exists(first_name):
                super().error(ErrorType.NAME_ERROR, "variable not defined")
            first_val = self.env.get(first_name)
            if first_val.t != Type.OBJECT:
                super().error(ErrorType.TYPE_ERROR, "root must be obj")
           
            obj = first_val.v 
            for field in names_by_dot[1:]:
                if obj is None:
                    super().error(ErrorType.FAULT_ERROR, "nil dereference")
                if field not in obj:
                    super().error(ErrorType.NAME_ERROR, "field does not exist")
                val = obj[field]  
                if val.t == Type.OBJECT:
                    obj = val.v
                else:
                    return val
            if type(obj) is Value:
                return obj
            return (Value(Type.OBJECT, obj))
        
        if kind == self.FCALL_NODE:
            return self.__run_fcall(expr)
        
        if kind in self.bops:
            l, r = self.__eval_expr(expr.get("op1")), self.__eval_expr(expr.get("op2"))
            return self.__eval_binary_op(kind, l, r)

        if kind == self.NEG_NODE:
            o = self.__eval_expr(expr.get("op1"))
            if o.t == Type.INT:
                return Value(Type.INT, -o.v)

            super().error(ErrorType.TYPE_ERROR, "cannot negate non-integer")

        if kind == self.NOT_NODE:
            o = self.__eval_expr(expr.get("op1"))
            if o.t == Type.BOOL:
                return Value(Type.BOOL, not o.v)

            super().error(ErrorType.TYPE_ERROR, "cannot apply NOT to non-boolean")

        raise Exception("should not get here!")


def main():
    interpreter = Interpreter()

    # To test your own Brewin program, place it in `test.br` and run this main function.
    with open("./test.br", "r") as f:
        program = f.read()

    interpreter.run(program)


if __name__ == "__main__":
    main()