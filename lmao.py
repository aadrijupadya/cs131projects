from interpreterv4 import Interpreter
with open("/Users/aadrijupadya/CS131/f25_starter/v4/tests/test_simple_lambda_call.br") as f:
    program = f.read()
i = Interpreter()
i.run(program)

