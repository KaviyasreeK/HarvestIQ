import os
import subprocess

try:
    result = subprocess.run(['node', '-c', 'frontend/app.js'], capture_output=True, text=True, cwd='c:/college/niral')
    with open('c:/college/niral/node_check.txt', 'w') as f:
        f.write("RETURNCODE: " + str(result.returncode) + "\n")
        f.write("STDOUT:\n" + result.stdout + "\n")
        f.write("STDERR:\n" + result.stderr + "\n")
except Exception as e:
    with open('c:/college/niral/node_check.txt', 'w') as f:
        f.write("EXCEPTION: " + str(e))
