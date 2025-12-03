from interpreterv4 import Interpreter
with open("/Users/aadrijupadya/CS131/f25_starter/v4/tests/test_function_variable.br") as f:
    program = f.read()
i = Interpreter()
i.run(program)

