// interpreters/nodejs/runner.js
/**
 * Безопасный JavaScript интерпретатор
 * Работает как HTTP-сервер
 */

const http = require('http');
const vm = require('vm');
const url = require('url');

const PORT = process.env.PORT || 9002;
const EXECUTION_TIMEOUT = 5000; // 5 секунд
const MAX_CODE_LENGTH = 10000;

// Безопасное окружение
function createSandbox() {
    const sandbox = {
        console: {
            log: (...args) => {
                sandbox._output += args.map(a => 
                    typeof a === 'object' ? JSON.stringify(a, null, 2) : String(a)
                ).join(' ') + '\n';
            },
            error: (...args) => {
                sandbox._output += 'Error: ' + args.map(a => String(a)).join(' ') + '\n';
            }
        },
        setTimeout: () => { throw new Error('setTimeout запрещён'); },
        setInterval: () => { throw new Error('setInterval запрещён'); },
        _output: '',
    };
    
    // Добавляем полезные глобальные объекты
    sandbox.Math = Math;
    sandbox.Array = Array;
    sandbox.Object = Object;
    sandbox.String = String;
    sandbox.Number = Number;
    sandbox.Boolean = Boolean;
    sandbox.Date = Date;
    sandbox.JSON = JSON;
    sandbox.parseInt = parseInt;
    sandbox.parseFloat = parseFloat;
    sandbox.isNaN = isNaN;
    sandbox.isFinite = isFinite;
    
    return sandbox;
}

function executeCode(code) {
    // Проверка длины
    if (code.length > MAX_CODE_LENGTH) {
        return {
            output: '',
            success: false,
            error: `Код слишком длинный (макс. ${MAX_CODE_LENGTH} символов)`
        };
    }
    
    const sandbox = createSandbox();
    const context = vm.createContext(sandbox);
    
    // Добавляем обёртку для захвата возвращаемого значения
    const wrappedCode = `
        try {
            const __result = (function() {
                ${code}
            })();
            if (__result !== undefined && !sandbox._output) {
                console.log(__result);
            }
        } catch (error) {
            console.error(error.message);
            throw error;
        }
    `;
    
    try {
        // Выполняем с таймаутом
        const script = new vm.Script(wrappedCode);
        script.runInContext(context, { timeout: EXECUTION_TIMEOUT / 1000 });
        
        const output = sandbox._output || '(пустой вывод)';
        return {
            output: output.trim(),
            success: true,
            error: null
        };
    } catch (error) {
        return {
            output: sandbox._output || '',
            success: false,
            error: error.message || 'Ошибка выполнения'
        };
    }
}

const server = http.createServer((req, res) => {
    // CORS для локальной разработки
    res.setHeader('Access-Control-Allow-Origin', '*');
    res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
    
    if (req.method === 'OPTIONS') {
        res.writeHead(200);
        res.end();
        return;
    }
    
    if (req.method !== 'POST' || req.url !== '/execute') {
        res.writeHead(404);
        res.end(JSON.stringify({ error: 'Not found' }));
        return;
    }
    
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
        try {
            const data = JSON.parse(body);
            const code = data.code || '';
            const language = data.language || 'javascript';
            
            if (language !== 'javascript') {
                const response = {
                    output: '',
                    success: false,
                    error: `Язык '${language}' не поддерживается`
                };
                res.writeHead(200, { 'Content-Type': 'application/json' });
                res.end(JSON.stringify(response));
                return;
            }
            
            const result = executeCode(code);
            res.writeHead(200, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify(result));
            
        } catch (error) {
            res.writeHead(400, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({
                output: '',
                success: false,
                error: error.message || 'Ошибка парсинга'
            }));
        }
    });
});

server.listen(PORT, '0.0.0.0', () => {
    console.log(`JavaScript interpreter running on port ${PORT}`);
});