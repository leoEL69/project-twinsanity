"""Reconstrói os blocos de CPU, os testes isolados e o índice da edição americana."""
from pathlib import Path
import subprocess, sys
def check():
    for job in ['ee_rust','test_ee_rust','test_ee_memory']:
        print(job,flush=True)
        subprocess.run([sys.executable,'-u',str(Path(__file__).with_name(job+'.py'))],check=True)
if __name__=='__main__':check()
