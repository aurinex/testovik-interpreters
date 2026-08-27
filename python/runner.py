# interpreters/python/runner.py
#!/usr/bin/env python3
"""
Безопасный Python интерпретатор для выполнения кода.
Работает как HTTP-сервер, принимает код и возвращает результат.
"""

import sys
import io
import json
import ast
import builtins
import signal
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, Any

# ==================== БЕЗОПАСНОСТЬ ====================

# Разрешённые встроенные функции
SAFE_BUILTINS = {
    'print': print,
    'range': range,
    'len': len,
    'int': int,
    'str': str,
    'float': float,
    'bool': bool,
    'list': list,
    'dict': dict,
    'tuple': tuple,
    'set': set,
    'sum': sum,
    'max': max,
    'min': min,
    'abs': abs,
    'round': round,
    'enumerate': enumerate,
    'zip': zip,
    'map': map,
    'filter': filter,
    'any': any,
    'all': all,
    'sorted': sorted,
    'reversed': reversed,
    'isinstance': isinstance,
    'type': type,
    'range': range,
    'len': len,
    'str': str,
    'int': int,
    'float': float,
    'bool': bool,
}

# ЗАПРЕЩЁННЫЕ модули
FORBIDDEN_MODULES = [
    'os', 'sys', 'subprocess', 'socket', 'requests',
    'urllib', 'http', 'ftplib', 'telnetlib', 'pickle',
    'marshal', 'imp', 'importlib', '__import__',
    'ctypes', 'posix', 'pwd', 'grp', 'resource'
]

# Таймаут выполнения (секунды)
EXECUTION_TIMEOUT = 5
MAX_CODE_LENGTH = 10000


def validate_code(code: str) -> Optional[str]:
    """Проверяет код на опасные конструкции"""
    if len(code) > MAX_CODE_LENGTH:
        return f"Код слишком длинный (макс. {MAX_CODE_LENGTH} символов)"
    
    try:
        tree = ast.parse(code)
        
        # Запрещаем импорты
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module = alias.name.split('.')[0]
                    if module in FORBIDDEN_MODULES:
                        return f"Импорт модуля '{module}' запрещён"
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    module = node.module.split('.')[0]
                    if module in FORBIDDEN_MODULES:
                        return f"Импорт модуля '{module}' запрещён"
            
            # Запрещаем exec/eval/compile
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id in ['exec', 'eval', 'compile', '__import__']:
                        return f"Использование '{node.func.id}' запрещено"
        
        return None
    except SyntaxError as e:
        return f"Синтаксическая ошибка: {e}"
    except Exception as e:
        return f"Ошибка валидации: {e}"


def timeout_handler(signum, frame):
    raise TimeoutError("Превышено время выполнения")


def execute_code(code: str) -> dict:
    """Выполняет код и возвращает результат"""
    
    # Валидация
    error = validate_code(code)
    if error:
        return {"output": "", "success": False, "error": error}
    
    # Перехватываем вывод
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    sys.stdout = io.StringIO()
    sys.stderr = io.StringIO()
    
    # Безопасное окружение
    safe_globals = {
        '__builtins__': SAFE_BUILTINS,
        '__name__': '__main__',
        '__doc__': None,
    }
    
    # Устанавливаем таймаут
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(EXECUTION_TIMEOUT)
    
    try:
        exec(code, safe_globals)
        output = sys.stdout.getvalue()
        stderr = sys.stderr.getvalue()
        
        # Если есть вывод в stderr, добавляем его
        if stderr:
            output += '\n' + stderr if output else stderr
        
        success = True
        error = None
        
    except TimeoutError as e:
        output = ""
        success = False
        error = str(e)
    except Exception as e:
        output = sys.stdout.getvalue()
        stderr = sys.stderr.getvalue()
        if stderr:
            output += '\n' + stderr if output else stderr
        success = False
        error = str(e)
    finally:
        signal.alarm(0)
        sys.stdout = old_stdout
        sys.stderr = old_stderr
    
    return {
        "output": output.strip() or "(пустой вывод)",
        "success": success,
        "error": error
    }


class CodeHandler(BaseHTTPRequestHandler):
    """HTTP-обработчик для выполнения кода"""
    
    def do_POST(self):
        if self.path != '/execute':
            self.send_response(404)
            self.end_headers()
            return
        
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        
        try:
            data = json.loads(body.decode('utf-8'))
            code = data.get('code', '')
            language = data.get('language', 'python')
            
            # Проверяем язык
            if language != 'python':
                response = {
                    "output": "",
                    "success": False,
                    "error": f"Язык '{language}' не поддерживается этим интерпретатором"
                }
            else:
                response = execute_code(code)
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode('utf-8'))
            
        except json.JSONDecodeError:
            self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                "output": "",
                "success": False,
                "error": "Неверный JSON"
            }).encode('utf-8'))


def main():
    port = int(os.environ.get('PORT', 9001))
    server = HTTPServer(('0.0.0.0', port), CodeHandler)
    print(f"Python interpreter running on port {port}")
    server.serve_forever()


if __name__ == '__main__':
    main()