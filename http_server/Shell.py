from subprocess import Popen, PIPE

class Shell(object):
    
    def __init__(self, active = True):
        self.active = active
    
    def execute(self, commands):
        p = Popen(commands, stdout=PIPE)
        return str(p.communicate()[0], 'utf-8')
        

if __name__ == "__main__":
    shell = Shell()
    print(shell.execute(["ls", "-l"]))
    a = shell.execute(["echo", "Hello, World!"])
    print(a)