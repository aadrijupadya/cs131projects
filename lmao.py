from interpreterv4 import Interpreter
with open("/Users/aadrijupadya/CS131/play.br") as f:
    program = f.read()
i = Interpreter()
i.run(program)

