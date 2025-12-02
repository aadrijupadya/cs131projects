from intbase import InterpreterBase
from intbase import ErrorType
from brewparse import parse_program

class Interpreter(InterpreterBase):
    def __init__(self, console_output=True, inp=None, trace_output=False):
        super().__init__(console_output, inp)   # call InterpreterBase's constructor
        self.variables = {} #mapping variable names to expression
    
    def get_main_func_node(self, ast):
        main_func_node = None
        functions = ast.dict['functions']
        if len(functions) == 0:
            super().error(ErrorType.NAME_ERROR, "No main() function found")
        for function in functions:
            if function.dict['name'] == "main":
                main_func_node = function
        if not main_func_node:
            super().error(ErrorType.NAME_ERROR, "No main() function found")
        return main_func_node
        
    def run(self, program):
        ast = parse_program(program) #will return list of element nodes
        main = self.get_main_func_node(ast)
        self.run_func(main)
    
    def run_func(self, func_node):
        for statement in func_node.dict['statements']:
            self.run_statement(statement)
        
    def run_statement(self, statement_node):
        if statement_node.elem_type == "vardef":
            self.def_variable(statement_node)
        elif statement_node.elem_type == "=":
            self.var_assignment(statement_node)
        elif statement_node.elem_type == "fcall":
            self.func_call(statement_node)
    
    def def_variable(self, statement_node):
        variable_name = statement_node.dict['name']
        if variable_name in self.variables:
            super().error(ErrorType.NAME_ERROR, f"{variable_name} is already defined")
        else:
            self.variables[variable_name] = None
        
    def var_assignment(self, statement_node):
        variable_name = statement_node.dict['var']
        if variable_name not in self.variables:
            super().error(ErrorType.NAME_ERROR, f"{variable_name} is not defined yet")
        else:
            expression = self.eval_expression(statement_node.dict['expression'])
            self.variables[variable_name] = expression
            
    def eval_expression(self, expression_node):
        if expression_node.elem_type == "+":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if not (type(op1) is str and type(op2) is str) or not (type(op1) is int and type(op2) is int):
                 super().error(ErrorType.TYPE_ERROR, "Incorrect use of + operator")
            return op1 + op2
        elif expression_node.elem_type == "-":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if not type(op1) is int or not type(op2) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of - operator")
            return op1 - op2
        elif expression_node.elem_type == "*":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if not type(op1) is int or not type(op2) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of * operator")
            return op1 * op2
        elif expression_node.elem_type == "/":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if not type(op1) is int or not type(op2) is int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of / operator")
            return op1 // op2
        elif expression_node.elem_type == ">":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 > op2
        elif expression_node.elem_type == "<":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 < op2
        elif expression_node.elem_type == ">=":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 >= op2
        elif expression_node.elem_type == "<=":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) is not int or type(op2) is not int:
                super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
            return op1 <= op2
        elif expression_node.elem_type == "==":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) == type(op2):
                return op1 == op2 #only runs if same type
            return False #not same type
        elif expression_node.elem_type == "!=":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) == type(op2):
                return op1 != op2 #only runs if same type
            return True #not same type
        elif expression_node.elem_type == "&&":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) is bool and type(op2) is bool:
                return op1 and op2
            super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
        elif expression_node.elem_type == "||":
            op1 = self.eval_expression(expression_node.dict['op1'])
            op2 = self.eval_expression(expression_node.dict['op2'])
            if type(op1) is bool and type(op2) is bool:
                return op1 or op2
            super().error(ErrorType.TYPE_ERROR, "Incorrect use of operator")
        elif expression_node.elem_type == "neg":
            return self.func_call(expression_node)
        elif expression_node.elem_type == "fcall":
            return self.func_call(expression_node)
        elif expression_node.elem_type == "qname":
            var = expression_node.dict['name']
            if var not in self.variables:
                super().error(ErrorType.NAME_ERROR, f"{var} is not defined yet")
            if not self.variables[var]:
                super().error(ErrorType.NAME_ERROR, f"{var} hasn't been assigned a value yet")
            return self.variables[var]
        elif expression_node.elem_type == "int":
            return int(expression_node.dict['val'])
        elif expression_node.elem_type == "string":
            return str(expression_node.dict['val'])
    
    def func_call(self, node):
        func_name = node.dict['name']
        if func_name == "print":
            args = node.dict['args']
            string_to_output = ""
            for expression in args:
                string_to_output += str(self.eval_expression(expression))
            super().output(string_to_output)
        elif func_name == "inputi":
            if len(node.dict['args']) == 1:
                super().output(self.eval_expression(node.dict['args'][0]))
                user_input = int(super().get_input())
                return user_input
            elif len(node.dict['args']) == 0:
                user_input = int(super().get_input())
                return user_input
            else:
                super().error(ErrorType.NAME_ERROR, f"No inputi() function found that takes > 1 parameter")
                
        else:
            super().error(ErrorType.NAME_ERROR, f"Function {func_name} has not been defined")
            
    def interpret_statement(self, statement):
        if self.trace_output == True:
    	    print(statement)
