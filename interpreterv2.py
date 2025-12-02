from intbase import InterpreterBase
from intbase import ErrorType
from brewparse import parse_program


class Interpreter(InterpreterBase):
    def __init__(self, console_output=True, inp=None, trace_output=False):
        super().__init__(console_output, inp)   # call InterpreterBase's constructor
        self.variables = {} #mapping variable names to expression in main
        self.functions = {} #map functions and args to nodes, main functions
    
    def get_main_func_node(self, ast):
        main_func_node = None
        functions = ast.dict['functions']
        if len(functions) == 0:
            super().error(ErrorType.NAME_ERROR, "No main() function found")
        for function in functions:
            self.functions[(function.dict['name'], len(function.dict['args']))] = function
            if function.dict['name'] == "main":
                main_func_node = function
        if not main_func_node:
            super().error(ErrorType.NAME_ERROR, "No main() function found")
        return main_func_node
        
    def run(self, program):
        ast = parse_program(program) #will return list of element nodes
        main = self.get_main_func_node(ast)
        self.run_main_func(main)

    def run_main_func(self, func_node):
        for statement in func_node.dict['statements']:
            returns, val = self.run_statement(statement)
            if returns:
                return
            
    def run_func(self, func_node, passed_args=None,locals=None):
        local_scope = {}
        if len(passed_args) != 0:
            arg_names = [i.dict['name'] for i in func_node.dict['args']]
            for arg_name, passed_arg in zip(arg_names, passed_args):
                local_scope[arg_name] = self.eval_expression(passed_arg, locals)
        print(local_scope)
        for statement in func_node.dict['statements']:
            returns, val = self.run_statement(statement, local_scope)
            if returns:
                return (True, val) 
        return (False, None)
                
        
    def run_statement(self, statement_node, locals = None):
        if statement_node.elem_type == "vardef":
            self.def_variable(statement_node, locals)
        elif statement_node.elem_type == "=":
            self.var_assignment(statement_node, locals)
        elif statement_node.elem_type == "fcall":
            val = self.func_call(statement_node, locals)
            return (False, val)
        elif statement_node.elem_type == "while":
            return self.while_loop(statement_node, locals)
        elif statement_node.elem_type == "if":
            return self.if_statement(statement_node, locals)
        elif statement_node.elem_type == "return":
            val = self.eval_expression(statement_node.dict['expression'], locals)
            return (True, val)
        return (False, None)
    
    def def_variable(self, statement_node, locals=None):
        variable_name = statement_node.dict['name']
        if locals is not None:
            if variable_name in locals:
                 super().error(ErrorType.NAME_ERROR, f"{variable_name} is already defined in function scope")
            else:
                locals[variable_name] = "UNASSIGNED"
        else:
            if variable_name in self.variables:
                super().error(ErrorType.NAME_ERROR, f"{variable_name} is already defined")
            else:
                self.variables[variable_name] = "UNASSIGNED"
        
    def var_assignment(self, statement_node, locals = None):
        variable_name = statement_node.dict['var']
        scope = self.variables
        if locals is not None:
            scope = locals
        if variable_name not in scope:
            super().error(ErrorType.NAME_ERROR, f"{variable_name} is not defined yet")
        expression = self.eval_expression(statement_node.dict['expression'], locals)
        scope[variable_name] = expression
        return (False, None)
            
    def eval_expression(self, expression_node, locals = None):
        if expression_node is None:
            return None
        elif expression_node.elem_type == "+":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if not (type(op1) is str and type(op2) is str) and not (type(op1) is int and type(op2) is int):
                 super().error(ErrorType.TYPE_ERROR, "Incorrect use of + operator")
            return op1 + op2
        elif expression_node.elem_type == "-":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if not type(op1) is int or not type(op2) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of - operator")
            return op1 - op2
        elif expression_node.elem_type == "*":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if not type(op1) is int or not type(op2) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of * operator")
            return op1 * op2
        elif expression_node.elem_type == "/":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if not type(op1) is int or not type(op2) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of / operator")
            return op1 // op2
        elif expression_node.elem_type == ">":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 > op2
        elif expression_node.elem_type == "<":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 < op2
        elif expression_node.elem_type == ">=":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 >= op2
        elif expression_node.elem_type == "<=":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 <= op2
        elif expression_node.elem_type == "==":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) == type(op2):
                return op1 == op2 #only runs if same type
            return False #not same type
        elif expression_node.elem_type == "!=":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) == type(op2):
                return op1 != op2 #only runs if same type
            return True #not same type
        elif expression_node.elem_type == "&&":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) is bool and type(op2) is bool:
                return op1 and op2
            super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
        elif expression_node.elem_type == "||":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            op2 = self.eval_expression(expression_node.dict['op2'], locals)
            if type(op1) is bool and type(op2) is bool:
                return op1 or op2
            super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
        elif expression_node.elem_type == "neg":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            if not type(op1) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return -op1
        elif expression_node.elem_type == "!":
            op1 = self.eval_expression(expression_node.dict['op1'], locals)
            if not type(op1) is bool:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return not op1
        elif expression_node.elem_type == "fcall":
            return self.func_call(expression_node, locals)
        elif expression_node.elem_type == "qname":
            scope = self.variables
            var = expression_node.dict['name']
            if locals is not None:
                scope = locals
            if var not in scope:
                super().error(ErrorType.NAME_ERROR, f"{var} is not defined yet")
            if scope[var] == "UNASSIGNED":
                super().error(ErrorType.NAME_ERROR, f"{var} hasn't been assigned a value yet")
            return scope[var]
        elif expression_node.elem_type == "int":
            return int(expression_node.dict['val'])
        elif expression_node.elem_type == "string":
            return str(expression_node.dict['val'])  
        elif expression_node.elem_type == "bool":
            if expression_node.dict['val']:
                return True 
            else:
                return False

    def func_call(self, node, locals = None):
        func_name = node.dict['name']
        args = node.dict['args']
        if func_name == "print":
            string_to_output = ""
            for expression in args:
                eval = self.eval_expression(expression, locals)
                if type(eval) is bool:
                    if eval:
                        string_to_output+="true"
                    else:
                        string_to_output+="false"
                else:
                    string_to_output += str(eval)
            super().output(string_to_output)
            return None
        elif func_name == "inputi":
            if len(args) == 1:
                super().output(self.eval_expression(args[0], locals))
                user_input = int(super().get_input())
                return user_input
            elif len(args) == 0:
                user_input = int(super().get_input())
                return user_input
            else:
                super().error(ErrorType.NAME_ERROR, f"No inputi() function found that takes > 1 parameter")
        elif func_name == "inputs":
            if len(args) == 1:
                super().output(self.eval_expression(args[0], locals))
                user_input = str(super().get_input())
                return user_input
            elif len(args) == 0:
                user_input = str(super().get_input())
                return user_input
            else:
                super().error(ErrorType.NAME_ERROR, f"No inputi() function found that takes > 1 parameter")
        else:
            found = False
            for function_name, len_arg in self.functions.keys():
                if function_name == func_name and len(args) == len_arg:
                    found = True
                    returns, val = self.run_func(self.functions[(function_name, len_arg)], args, locals)
                    return val
            if not found: #basically means function wasn't defined or wrong number of args
                super().error(ErrorType.NAME_ERROR, f"Function {func_name} has not been defined")
        
    def if_statement(self, node, locals=None):
        condition = self.eval_expression(node.dict['condition'], locals)
        if not type(condition) is bool:
            super().error(ErrorType.TYPE_ERROR, "If statement condition doesn't evaluate to type bool")
        statements = node.dict['statements']
        else_statements = node.dict['else_statements']
        if condition:
            for i in statements:
                returns, val = self.run_statement(i, locals)
                if returns:
                    return (True, val) 
        else:
             if else_statements:
                for i in else_statements:
                    returns, val = self.run_statement(i, locals)
                    if returns:
                        return (True, val) 
        return (False, None)
   
    def while_loop(self, node, locals=None):
        condition = self.eval_expression(node.dict['condition'], locals)
        print(condition)
        if not type(condition) is bool:
            super().error(ErrorType.TYPE_ERROR, "While loop condition doesn't evaluate to type bool")
        statements = node.dict['statements']
        while condition:
            for i in statements:
                returns, val = self.run_statement(i, locals)
                if returns:
                    return (True, val) 
            condition = self.eval_expression(node.dict['condition'], locals)
        return (False, None)
        
    def interpret_statement(self, statement):
        if self.trace_output == True:
    	    print(statement)
