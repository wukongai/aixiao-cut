"""Load deterministic helpers from sibling Skill folders without package aliases."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path

def load(skill, name):
    path=Path(__file__).resolve().parents[1]/'skills'/skill/'scripts'/(name+'.py')
    spec=spec_from_file_location('aixiao_'+name,path)
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
