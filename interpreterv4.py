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
    INTERFACE = 7

class Value:
    def __init__(self, t=None, v=None,interface=None):
        if t is None:
            self.t = Type.NIL
            self.v = None
            self.interface=None
        else:
            self.t = t
            self.v = v
            self.interface = interface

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
        top_env = self.env[-1]
        for block in reversed(top_env):
            if varname in block:
                return True
        return False

    def get(self, varname):
        top_env = self.env[-1]
        for block in reversed(top_env):
            if varname in block:
                stored = block[varname]
                if type(stored) is tuple and stored[0] == "REF":
                    a, container, name = stored 
                    return container[name]
                return stored
        return None

    def set(self, varname, value, ref=False):
        if not self.exists(varname):
            return False
        top_env = self.env[-1]
        for block in reversed(top_env):
            if varname in block:
                stored = block[varname]
                if ref:
                    block[varname] = value
                    return True
                if type(stored) is tuple and stored[0] == "REF":
                    sig, container, name = stored
                    target = container[name]
                    if isinstance(target, Value):
                        target.v = value.v
                        target.t = value.t
                        target.interface = value.interface
                    else:
                        container[name] = value
                    return True
                if isinstance(stored, Value):
                    stored.v = value.v
                    stored.t = value.t
                    stored.interface = value.interface
                else:
                    block[varname] = value
                return True
        return False

class Interpreter(InterpreterBase):
    def __init__(self, console_output=True, inp=None, trace_output=False):
        super().__init__(console_output, inp)
        self.funcs = {}
        self.env = Environment()
        self.bops = {"+", "-", "*", "/", "==", "!=", ">", ">=", "<", "<=", "||", "&&"}
        self.interfaces = {}

    def run(self, program):
        ast = parse_program(program)
        if ast.get("interfaces"):
            self.__handle_interface(ast)
        self.__create_function_table(ast)
    
        self.__run_fcall(self.__get_function("main", tuple()))
        
    def __check_interface(self, interface, val_obj):
        if val_obj.t == Type.NIL:
            return 
        if val_obj.t != Type.OBJECT:
             super().error(ErrorType.TYPE_ERROR, "interface mismatch")
        if val_obj.v is None:
             return
             
        int_dict = self.interfaces[interface]
        obj_values = val_obj.v
        
        for var in int_dict["vars"]:
            if var not in obj_values:
                super().error(ErrorType.TYPE_ERROR, "object missing interface variable")
        
        for func, param_dict in int_dict["funcs"].items():
            if func not in obj_values:
                super().error(ErrorType.TYPE_ERROR, "object missing interface function")
            
            obj_func = obj_values[func]
            if obj_func.t != Type.FUNCTION or obj_func.v is None:
                super().error(ErrorType.TYPE_ERROR, "interface member is not a function")
            
            f_ast = obj_func.v
            if isinstance(f_ast, dict) and "func" in f_ast:
                f_ast = f_ast["func"]
            
            obj_params = f_ast.get("args")
            if len(param_dict) != len(obj_params):
                super().error(ErrorType.TYPE_ERROR, "interface function arg count mismatch")
                
            for p, op in zip(param_dict, obj_params):
                if p.get("ref") != op.get("ref"):
                    super().error(ErrorType.TYPE_ERROR, "interface function ref mismatch")
                
                p_type = p.get("name")[-1]
                op_type = op.get("name")[-1]
                
                if p_type == "o":
                    if not (op_type == "o" or op_type.isupper()):
                        super().error(ErrorType.TYPE_ERROR, "interface param mismatch")
                elif p_type.isupper():
                    if p_type != op_type:
                        super().error(ErrorType.TYPE_ERROR, "interface param mismatch")
                elif p_type in ["i", "s", "b", "f"]:
                    if p_type != op_type:
                        super().error(ErrorType.TYPE_ERROR, "interface param mismatch")
                        
    def __handle_interface(self, ast):
        for interface in ast.get("interfaces"):
            name = interface.get("name")
            if name in self.interfaces:
                super().error(ErrorType.NAME_ERROR, "duplicate interface name")
            if len(name) != 1 or not name.isupper():
                super().error(ErrorType.NAME_ERROR, "Interface has invalid name")
            fields = interface.get("fields")
            self.interfaces[name] = {"vars":[], "funcs":{}}
            seen_methods = set()
            seen_vars = set()
            for field in fields:
                field_name = field.get("name")
                base = field_name[:-1]
                ret_type = field_name[-1]
                if field.elem_type  == "field_func":
                    if base in seen_methods:                      
                        super().error(ErrorType.NAME_ERROR, "interface func has duplicate methods")
                    seen_methods.add(base)
                    if ret_type not in {"i","s","b","o","v","f"} and not ret_type.isupper():
                        super().error(ErrorType.TYPE_ERROR, "interface func has invalid return type")
                    params = field.get("params")
                    seen = set()
                    for p in params:
                        if p.get("name")[-1] not in {"i","s","b","o","f","v"} and not p.get("name")[-1].isupper():
                            super().error(ErrorType.TYPE_ERROR, "interface func has invalid param type")
                        if p.get("name") in seen:
                            super().error(ErrorType.NAME_ERROR, "interface func has duplicate params")
                        seen.add(p.get("name"))
                    self.interfaces[name]["funcs"][field_name] = params
                else:
                    if field_name in seen_vars:
                        super().error(ErrorType.NAME_ERROR, "interface func has duplicate variable names")
                    seen_vars.add(base)
                    
                    self.interfaces[name]["vars"].append(field_name)
        
    
    #switching from length of arguments to actual argument types approach
    def __create_function_table(self, ast):
        for func in ast.get("functions"):
            name = func.get("name")
            ret_type = ""
            if name != "main":
                ret_type = name[-1]
            else:
                ret_type = "v"
            valid_rt = {"i", "o", "b", "s", "v", "f"}
            if ret_type not in valid_rt and not ret_type.isupper():
                super().error(ErrorType.TYPE_ERROR, "Yo. Funciton has invalid return type")
            if ret_type.isupper():
                if ret_type not in self.interfaces:
                    super().error(ErrorType.NAME_ERROR, "Yo. passed in uncrecognized interface type")
            args = func.get("args")
            valid_types = {"i", "o", "b", "s", "f"}
            arg_types = []
            for arg in args:
                t = arg.get("name")[-1]
                if t not in valid_types and not t.isupper():
                    super().error(ErrorType.TYPE_ERROR, "Yo. Parameters have unrecognized types.")
                if t.isupper():
                    if t not in self.interfaces:
                        super().error(ErrorType.NAME_ERROR, "Yo. passed in uncrecognized interface type")
                    arg_types.append("o")                    
                    continue
                arg_types.append(t)
            k = (name, tuple(arg_types))
            if k in self.funcs:
                super().error(ErrorType.NAME_ERROR, "Duplicate function error!")
            self.funcs[k] = func 

    def __get_function(self, name, arg_types):
        all_sig_types = [sig for (fname, sig) in self.funcs if fname == name]

        if not all_sig_types:
            super().error(ErrorType.NAME_ERROR, "function not found")

        if len(arg_types) not in {len(sig) for sig in all_sig_types}:
            super().error(ErrorType.TYPE_ERROR, "wrong number of args")

        if arg_types not in all_sig_types:
            super().error(ErrorType.TYPE_ERROR, "incorrect type of args")

        return self.funcs[(name, arg_types)]

    def __run_vardef(self, statement):
        name = statement.get("name")
        defaults = {"i":Value(Type.INT, 0), "s":Value(Type.STRING, ""), "b":Value(Type.BOOL, False), "o":Value(Type.OBJECT, None), "f":Value(Type.FUNCTION, None)}
        last = name[-1]
        
        function_scope = self.env.env[-1][0]
        if name in function_scope:
            super().error(ErrorType.NAME_ERROR, "variable already defined")

        if last.isupper():
            self.env.env[-1][0][name] = Value(Type.OBJECT, None, interface=last)
            return

        if last not in defaults:
            super().error(ErrorType.TYPE_ERROR, "Unrecognized variable type")
       
        self.env.env[-1][0][name] = self.default_generator(last)


    def __run_bvardef(self, statement):
        name = statement.get("name")
        defaults = {"i":Value(Type.INT, 0), "s":Value(Type.STRING, ""), "b":Value(Type.BOOL, False), "o":Value(Type.OBJECT, None), "f":Value(Type.FUNCTION, None)}
        last = name[-1]
        frame = self.env.env[-1]
        cur_block = frame[-1]
        if last.isupper():
            if name in cur_block:
                super().error(ErrorType.NAME_ERROR, "variable already defined")
            cur_block[name] = Value(Type.OBJECT, None,interface=last)
            return
        if last not in defaults:
            super().error(ErrorType.TYPE_ERROR, "Unrecognized variable type")
        if name in cur_block:
            super().error(ErrorType.NAME_ERROR, "variable already defined")
        cur_block[name] = self.default_generator(last)
    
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
        t = name[-1]
        if t not in self.interfaces:
            super().error(ErrorType.NAME_ERROR, "interface doesn't exist")
        obj = self.__eval_expr(statement.get("expression"))
        self.__check_interface(t, obj)
                          
        self.env.set(name, Value(Type.OBJECT, obj.v,interface=t))
    def default_generator(self, t):
        if t == "i":
            return Value(Type.INT, 0)
        if t == "s":
            return Value(Type.STRING, "")
        if t == "b":
            return Value(Type.BOOL, False)
        if t == "o":
            return Value(Type.OBJECT, None)
        if t == "f":
            return Value(Type.FUNCTION, None)
        if t == "v": 
            return Value(Type.VOID, None)
        if t.isupper(): 
            return Value(Type.OBJECT, None, interface=t)
        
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
        expected = type_map[last]
        if value.t == Type.NIL:
            if expected == Type.FUNCTION:
                self.env.set(name, Value(Type.FUNCTION, None))
                return
            if expected == Type.OBJECT:
                self.env.set(name, Value(Type.OBJECT, None))
                return
            super().error(ErrorType.TYPE_ERROR, "Incompatible type and value")

        if value.t != expected:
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
        type_map = {"i": Type.INT, "s": Type.STRING, "b": Type.BOOL, "o": Type.OBJECT, "f":Type.FUNCTION}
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
        parts = path.split(".")
        root = parts[0]
        for frame in reversed(self.env.env):
            for block in reversed(frame):
                if root in block:
                    container = block
                    name = root
                    val = block[name]
                    while type(val) is tuple and val[0] == "REF":
                        container, name = val[1], val[2]
                        val = container[name]
                    if len(parts) == 1:
                        return (container, name)
                    if val.t != Type.OBJECT or val.v is None:
                        super().error(ErrorType.FAULT_ERROR, "nil dereference")
                    obj = val.v
                    for field in parts[1:-1]:
                        if field not in obj:
                            super().error(ErrorType.NAME_ERROR, "field does not exist")
                        fv = obj[field]
                        if fv.t != Type.OBJECT or fv.v is None:
                            super().error(ErrorType.FAULT_ERROR, "nil dereference")
                        obj = fv.v
                    return (obj, parts[-1])

        super().error(ErrorType.NAME_ERROR, "couldn't find ref variable anywhere")


    def __run_func_var_call(self, expr):
        f_name = expr.get("name")
        if not self.env.exists(f_name):
            super().error(ErrorType.NAME_ERROR, "function variable not defined")

        f_val = self.env.get(f_name)
        if f_val.t != Type.FUNCTION:
            super().error(ErrorType.TYPE_ERROR, "attempted to call non function value")
        if f_val.v is None:
            super().error(ErrorType.FAULT_ERROR, "attempted to call nil function value")
        
        decider = f_val.v         
        nodes = expr.get("args")
        actual_vals = [self.__eval_expr(a) for a in nodes]

        if isinstance(decider, dict) and "closure" in decider:
            return self.__run_fcall({
                "func": decider["func"],
                "closure": decider["closure"],
                "args": actual_vals,
                "arg_nodes": nodes,
            }, lamb=True)

        return self.__run_fcall((decider, actual_vals, nodes), from_var=True)

    def __run_fcall(self, func_call_ast, from_var=False, lamb=False):
        defaults = {
            Type.INT:Value(Type.INT,0),
            Type.STRING:Value(Type.STRING,""),
            Type.BOOL:Value(Type.BOOL,False),
            Type.OBJECT:Value(Type.OBJECT,None),
            Type.VOID:Value(Type.VOID,None),
            Type.FUNCTION:Value(Type.FUNCTION,None)
        }
        type_to_sig = {Type.INT:"i", Type.BOOL:"b", Type.OBJECT:"o", Type.STRING:"s", Type.NIL:"o", Type.FUNCTION:"f"}
        type_map = {"i":Type.INT, "s":Type.STRING, "b":Type.BOOL, "o":Type.OBJECT, "v":Type.VOID, "f":Type.FUNCTION}

        if lamb:
            func_def = func_call_ast["func"]
            closure = func_call_ast["closure"]
            actual_args = func_call_ast["args"]
            arg_nodes = func_call_ast.get("arg_nodes", [])
            self_obj = func_call_ast.get("self")
        elif from_var:
            func_obj_data, actual_args, arg_nodes = func_call_ast
            if isinstance(func_obj_data, dict):
                func_def = func_obj_data["ast"]
                self_obj = func_obj_data["self"]
            else:
                func_def = func_obj_data
                self_obj = None
            closure = None
        else:
            fcall_name = func_call_ast.get("name")
            arg_nodes = func_call_ast.get("args")
            
            if fcall_name in ["inputi", "inputs"]: return self.__handle_input(fcall_name, arg_nodes)
            if fcall_name == "print": return self.__handle_print(arg_nodes)

            actual_args = [self.__eval_expr(a) for a in arg_nodes]
            for val in actual_args:
                if val.t == Type.VOID: super().error(ErrorType.TYPE_ERROR, "void arg")

            sig = tuple(type_to_sig[arg.t] for arg in actual_args)
            func_def = self.__get_function(fcall_name, sig)
            closure = None
            self_obj = None

        formal_param_nodes = func_def.get("args")
        if len(formal_param_nodes) != len(actual_args):
            super().error(ErrorType.TYPE_ERROR, "Argument count mismatch")

        for formal_node, actual_val in zip(formal_param_nodes, actual_args):
            fname = formal_node.get("name")
            ftype = fname[-1]
            if ftype.isupper():
                self.__check_interface(ftype, actual_val)
            elif ftype == "f":
                if actual_val.t != Type.FUNCTION and actual_val.t != Type.NIL:
                     super().error(ErrorType.TYPE_ERROR, "Expected function type")

        bindings = []
        for formal_node, actual_val, actual_node in zip(formal_param_nodes, actual_args, arg_nodes):
            name = formal_node.get("name")
            if formal_node.get("ref"):
                container, var_name = self.__find_ref(actual_node)
                
                p_type = name[-1]
                v_type = var_name[-1]
                if p_type == "o" and v_type.isupper():
                     super().error(ErrorType.TYPE_ERROR, "Cannot pass interface ref to object ref param")
                if p_type.isupper() and v_type.isupper() and p_type != v_type:
                     super().error(ErrorType.TYPE_ERROR, "Ref interface mismatch")
                
                bindings.append((name, ("REF", container, var_name), True))
            else:
                bindings.append((name, actual_val, False))

        self.env.enter_func()
        
        if closure:
            for name, val in closure.items():
                self.env.fdef(name)
                self.env.set(name, val)
        
        if self_obj:
            self.env.fdef("selfo")
            self.env.set("selfo", self_obj)

        top_block = self.env.env[-1][0]
        for name, val, is_ref in bindings:
            top_block[name] = val

        func_name = func_def.get("name")
        ret_char = func_name[-1]
        
        if func_name == "main": 
            ret_type = Type.VOID
            interface = None
        elif ret_char.isupper():
            ret_type = Type.OBJECT
            interface = ret_char
        else:
            ret_type = type_map[ret_char]
            interface = None

        res, ret = self.__run_statements(func_def.get("statements"), ret_type, interface)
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
    
    def __handle_interface_return(self, ret_type, val):
        if val.v is None:
            return
        intf = self.interfaces[ret_type]
        obj = val.v
        for field in intf["vars"]:
            if field not in obj:
                super().error(ErrorType.TYPE_ERROR, "Interface not found")
        for funcname, params in intf["funcs"].items():
            if funcname not in obj:
                super().error(ErrorType.TYPE_ERROR, "Interface not found")
            fv = obj[funcname]
            if fv.t != Type.FUNCTION or fv.v is None:
                super().error(ErrorType.TYPE_ERROR, "Interface of wrong type")
            f_ast = fv.v
            f_args = f_ast.get("args")
            if len(f_args) != len(params):
                super().error(ErrorType.TYPE_ERROR, "Incompatible parameters")
            for p, q in zip(params, f_args):
                pn = p.dict["name"][-1]
                qn = q.dict["name"][-1]
                if p.dict["ref"] != q.dict["ref"]:
                    super().error(ErrorType.TYPE_ERROR, "reference doesn't match for return")
                if pn in "isbf":
                    if pn != qn:
                        super().error(ErrorType.TYPE_ERROR, "return issue")
                elif pn == "o":
                    if not (qn == "o" or qn.isupper()):
                        super().error(ErrorType.TYPE_ERROR, "object return issue")
                elif pn.isupper():
                    if pn != qn:
                        super().error(ErrorType.TYPE_ERROR, "interface return issue")

    def __run_return(self, statement, ret_type, interface=None):
        expr = statement.get("expression")
        defaults = {Type.INT:Value(Type.INT, 0), 
                    Type.STRING:Value(Type.STRING, ""), 
                    Type.BOOL:Value(Type.BOOL, False), 
                    Type.OBJECT:Value(Type.OBJECT, None), 
                    Type.VOID:Value(Type.VOID, None), 
                    Type.FUNCTION:Value(Type.FUNCTION, None)}
        if expr is None:
            return (defaults[ret_type], True)
        
        val = self.__eval_expr(expr)
        if interface is not None:
            if val.t != Type.OBJECT and val.t != Type.NIL:
                super().error(ErrorType.TYPE_ERROR, "returned value doesn't match return type")
            self.__check_interface(interface, val)
            return (val, True)
        if val.t != ret_type:
            super().error(ErrorType.TYPE_ERROR, "returned value doesn't match return type")
        
        return (val, True)

    def __run_statements(self, statements, ret_type=None, interface=None):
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
                f_name = statement.get("name")
                if "." in f_name:
                    self.__eval_expr(statement)
                    continue
                if f_name not in self.funcs and self.env.exists(f_name):
                    f_val = self.env.get(f_name)
                    if f_val.t == Type.FUNCTION:
                        self.__run_func_var_call(statement)
                        continue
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
                res, ret = self.__run_return(statement, ret_type, interface)
                break

        return res, ret

    def __eval_binary_op(self, kind, vl, vr):
        """Evaluate binary operations"""
        tl, tr = vl.t, vr.t
        vl_val, vr_val = vl.v, vr.v

        if kind == "==":
            if vl.v is None and vr.v is None:
                return Value(Type.BOOL, True)
            if vl.t == Type.OBJECT and vr.t == Type.OBJECT:
                return Value(Type.BOOL, vl.v is vr.v)
            if vl.t == Type.FUNCTION and vr.t == Type.FUNCTION:
                return Value(Type.BOOL, vl.v is vr.v)
            if vl.t == Type.OBJECT and vl.v is None and vr.t == Type.OBJECT and vr.v is None:
                return Value(Type.BOOL, True)
            if vl.t == Type.OBJECT and vl.v is None:
                return Value(Type.BOOL, False)
            if vr.t == Type.OBJECT and vr.v is None:
                return Value(Type.BOOL, False)
            return Value(Type.BOOL, vl.v == vr.v)

        if kind == "!=":
            eq = self.__eval_binary_op("==", vl, vr)
            return Value(Type.BOOL, not eq.v)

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
        
    def __eval_lambda(self, expr):
        captured = {}
        for frame in reversed(self.env.env):
            for block in reversed(frame):
                for name, value in block.items():
                    if name not in captured:
                        if value.t in (Type.INT, Type.STRING, Type.BOOL):
                            captured[name] = Value(value.t, value.v) #by value
                        else:
                            captured[name] = value #by objref
        lamb = {"func":expr, "closure":captured}
        return Value(Type.FUNCTION, lamb)
                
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
            return Value(Type.NIL, None)

        if kind ==  "@":
                return Value(Type.OBJECT, {})
        
        if kind == self.QUALIFIED_NAME_NODE:
            var_name = expr.get("name")
                      
            if "." not in var_name:
                if self.env.env and self.env.exists(var_name):
                    return self.env.get(var_name)
                func = None 
                for (f_name, sig), func_ast in self.funcs.items():
                    if f_name == var_name:
                        func = func_ast
                        break
                if func is not None:
                    return Value(Type.FUNCTION, func)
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
            curr_obj = obj
            for i, field in enumerate(names_by_dot[1:]):
                if curr_obj is None:
                    super().error(ErrorType.FAULT_ERROR, "nil dereference")
                if field not in curr_obj:
                    super().error(ErrorType.NAME_ERROR, "field does not exist")
                val = curr_obj[field]  
                if i < len(names_by_dot) - 2:
                    if val.t != Type.OBJECT:
                        super().error(ErrorType.TYPE_ERROR, "root must be obj")
                    curr_obj = val.v
                    continue
                if val.t == Type.OBJECT or val.t == Type.FUNCTION:
                    return val
                return val
            if type(obj) is Value:
                return obj
            return (Value(Type.OBJECT, obj))
        if kind == "func":
            f_name = expr.get("name")
            if f_name.startswith("lambda"):
                return self.__eval_lambda(expr)      
        if kind == self.FCALL_NODE:
            args = expr.get("args")
            type_to_sig = {Type.INT:"i", Type.BOOL:"b", Type.OBJECT:"o", Type.STRING:"s", Type.NIL:"o", Type.FUNCTION:"f"}
            f_name = expr.get("name")
            if self.env.exists(f_name) and f_name not in self.funcs:
                f_val = self.env.get(f_name)
                if f_val.t == Type.FUNCTION:
                    return self.__run_func_var_call(expr)
            if "." in f_name:
                parts = f_name.split(".")
                root = parts[0]
                if not self.env.exists(root):
                    super().error(ErrorType.NAME_ERROR, "variable not defined")
                v = self.env.get(root)
                if v.t != Type.OBJECT:
                    super().error(ErrorType.TYPE_ERROR, "root must be obj")
                curr = v.v
                for p in parts[1:-1]:
                    if curr is None:
                        super().error(ErrorType.FAULT_ERROR, "nil dereference")
                    if p not in curr:
                        super().error(ErrorType.NAME_ERROR, "variable not defined")
                    part = curr[p]
                    if part.t != Type.OBJECT:
                        super().error(ErrorType.TYPE_ERROR, "intermediate field must be object")
                    curr = part.v
                final = parts[-1]
                if final not in curr:
                    super().error(ErrorType.NAME_ERROR, "field does not exist")

                fval = curr[final]
                if fval.t != Type.FUNCTION:
                    super().error(ErrorType.TYPE_ERROR, "attempted to call non-function field")
                if fval.v is None:
                    super().error(ErrorType.FAULT_ERROR, "nil function")
                actuals = [self.__eval_expr(a) for a in args]
                decider = fval.v
                obj = Value(Type.OBJECT, curr)
                if type(decider) == dict and "closure" in decider:
                    return self.__run_fcall({
                        "func":decider["func"],
                        "closure":decider["closure"],
                        "args":actuals,
                        "arg_nodes": args, 
                        "self":obj
                    },lamb=True)
                return self.__run_fcall(({"ast": decider, "self": obj}, actuals, args), from_var=True)
            
            all_fnames = set()
            for frame in self.env.env:
                for block in frame:
                    all_fnames.update(block.keys())
            if f_name in all_fnames:
                f_val = self.env.get(f_name)
                if f_val.t == Type.FUNCTION:
                    return self.__run_func_var_call(expr)
    
            actuals = [self.__eval_expr(a) for a in args]
            sig = tuple(type_to_sig[a.t] for a in actuals)
            func_def = self.__get_function(f_name, sig)
            return self.__run_fcall((func_def, actuals, args), from_var=True)
        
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