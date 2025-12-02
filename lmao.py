from interpreterv3 import Interpreter
with open("/Users/aadrijupadya/CS131/f25_starter/v3/tests/testing.br") as f:
    program = f.read()
i = Interpreter()
i.run(program)

