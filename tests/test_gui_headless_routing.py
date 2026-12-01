"""Pencere testleri ekransız aşamada atlanmalı, sanal ekranda çalışmalı."""
import ast
from pathlib import Path


def test_setup_app_callers_explicitly_guard_headless_runs():
    """Yeni setup_app testleri GUI işareti veya önceki DISPLAY denetimi taşısın."""
    errors = []
    for path in sorted(Path(__file__).parent.glob('test_*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        module_gui = any(isinstance(node, ast.Assign) and
                         any(isinstance(t, ast.Name) and t.id == 'pytestmark' for t in node.targets) and
                         'DISPLAY' in ast.unparse(node.value) for node in tree.body)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith('test_'):
                continue
            calls = [c for c in ast.walk(node) if isinstance(c, ast.Call) and
                     isinstance(c.func, ast.Name) and c.func.id == 'setup_app']
            if not calls:
                continue
            marked = module_gui or any(isinstance(d, ast.Name) and d.id == 'GUI' or
                                       'skipif' in ast.unparse(d) and 'DISPLAY' in ast.unparse(d)
                                       for d in node.decorator_list)
            before = min(c.lineno for c in calls)
            guarded = any(isinstance(stmt, ast.If) and stmt.lineno < before and
                          'DISPLAY' in ast.unparse(stmt.test) and
                          any(isinstance(c, ast.Call) and ast.unparse(c.func) == 'pytest.skip'
                              for c in ast.walk(stmt)) for stmt in node.body)
            if not (marked or guarded):
                errors.append(f'{path.name}:{node.lineno} {node.name}')
    assert not errors, 'Ekransız çalışmada setup_app çağrısı: ' + ', '.join(errors)
