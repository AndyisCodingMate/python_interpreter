# Demo: Python Interpreter in Python
# Supports: print, variable assignment, lists, for-in over lists,
# +, -, *, /, % arithmetic expressions,
# function definitions (def), function calls, and list indexing arr[0].

import sys
import re
from typing import List, Dict, Any, Optional
import difflib

SUPPORTED_KEYWORDS = ["print", "for", "in", "def", "return"]  # extend if you add more


class Token:
    def __init__(self, type, value, line_num=0):
        self.type = type
        self.value = value
        self.line_num = line_num

    def __repr__(self):
        return f"Token({self.type}, {self.value}, line={self.line_num})"


class Lexer:
    """Tokenizes a small subset of Python code."""

    TOKEN_PATTERNS = [
        ('NUMBER',    r'\d+(\.\d+)?'),
        ('STRING',    r'["\']([^"\'\\]|\\.)*["\']'),
        ('KEYWORD',   r'\b(print|for|in|if|else|elif|while|def|return|import|from|as|class)\b'),
        ('IDENTIFIER', r'[a-zA-Z_][a-zA-Z0-9_]*'),
        ('OPERATOR',  r'[+\-*/%=<>!]+'),
        ('LPAREN',    r'\('),
        ('RPAREN',    r'\)'),
        ('LBRACKET',  r'\['),
        ('RBRACKET',  r'\]'),
        ('COMMA',     r','),
        ('COLON',     r':'),
        ('NEWLINE',   r'\n'),
        ('WHITESPACE', r'[ \t]+'),
    ]

    def __init__(self, code: str):
        self.code = code
        self.tokens: List[Token] = []
        self.errors: List[str] = []

    def tokenize(self) -> List[Token]:
        lines = self.code.split('\n')

        for line_num, line in enumerate(lines, 1):
            pos = 0
            while pos < len(line):
                matched = False

                for token_type, pattern in self.TOKEN_PATTERNS:
                    regex = re.compile(pattern)
                    match = regex.match(line, pos)

                    if match:
                        value = match.group(0)
                        if token_type != 'WHITESPACE':
                        # If it's a keyword, ensure it is one we support
                            if token_type == 'KEYWORD' and value not in SUPPORTED_KEYWORDS:
                                # Treat as a hard error: unsupported keyword
                                from difflib import get_close_matches
                                suggestion = ""
                                close = get_close_matches(value, SUPPORTED_KEYWORDS, n=1, cutoff=0.6)
                                if close:
                                    suggestion = f" Did you mean '{close[0]}'?"
                                self.errors.append(
                                    f"Line {line_num}: Unsupported keyword '{value}'.{suggestion}"
                                )
                            self.tokens.append(Token(token_type, value, line_num))

                        pos = match.end()
                        matched = True
                        break

                if not matched:
                    self.errors.append(
                        f"Line {line_num}: Unrecognized character '{line[pos]}'"
                    )
                    pos += 1

            # add NEWLINE token for non-empty logical lines
            if line.strip():
                self.tokens.append(Token('NEWLINE', '\\n', line_num))

        return self.tokens


class Parser:
    """Recursive‑descent parser building a simple AST with functions and indexing."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.errors: List[str] = []

    def current_token(self) -> Optional[Token]:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def advance(self):
        self.pos += 1

    def skip_newlines(self):
        while self.current_token() and self.current_token().type == 'NEWLINE':
            self.advance()

    def match(self, type_: str, value: Optional[str] = None) -> Optional[Token]:
        tok = self.current_token()
        if not tok:
            return None
        if tok.type != type_:
            return None
        if value is not None and tok.value != value:
            return None
        self.advance()
        return tok

    def expect(self, type_: str, value: Optional[str] = None):
        tok = self.current_token()
        if not tok or tok.type != type_ or (value is not None and tok.value != value):
            raise Exception(f"Syntax error: expected {type_} {value or ''} at token {tok}")
        self.advance()
        return tok

    def parse(self) -> List[Dict[str, Any]]:
        statements: List[Dict[str, Any]] = []
        self.skip_newlines()

        while self.current_token():
            try:
                stmt = self.parse_statement()
                if stmt:
                    statements.append(stmt)
                self.skip_newlines()
            except Exception as e:
                self.errors.append(str(e))
                # skip to next line
                while self.current_token() and self.current_token().type != 'NEWLINE':
                    self.advance()
                self.skip_newlines()

        return statements

    def parse_statement(self) -> Optional[Dict[str, Any]]:
        tok = self.current_token()
        if not tok:
            return None

        # def function
        if tok.type == 'KEYWORD' and tok.value == 'def':
            return self.parse_func_def()
        # print
        if tok.type == 'KEYWORD' and tok.value == 'print':
            return self.parse_print()
        # for
        if tok.type == 'KEYWORD' and tok.value == 'for':
            return self.parse_for()
        # identifier: could be assignment, function call, or expression
        if tok.type == 'IDENTIFIER':
            # need to peek to distinguish
            return self.parse_identifier_statement()

        # fallback: expression statement
        expr = self.parse_expression()
        return {'type': 'expr_stmt', 'expr': expr}

    # ----- function definition -----

    def parse_func_def(self) -> Dict[str, Any]:
        self.expect('KEYWORD', 'def')
        name_tok = self.expect('IDENTIFIER')
        func_name = name_tok.value

        self.expect('LPAREN')
        params: List[str] = []
        if self.current_token() and self.current_token().type == 'IDENTIFIER':
            params.append(self.current_token().value)
            self.advance()
            while self.match('COMMA'):
                p = self.expect('IDENTIFIER')
                params.append(p.value)
        self.expect('RPAREN')
        self.expect('COLON')

        # for this project, assume the function body is a block of one or more
        # indented logical lines (we don't parse indentation, so we treat
        # "until blank line or EOF or next def" as body)
        body: List[Dict[str, Any]] = []
        self.skip_newlines()
        while self.current_token() and self.current_token().type != 'KEYWORD':
            # stop if next keyword starts a new def or for/print at top level
            # but still allow print/for inside function
            tok = self.current_token()
            if tok.type == 'KEYWORD' and tok.value == 'def':
                break
            stmt = self.parse_statement()
            if stmt:
                body.append(stmt)
            self.skip_newlines()

        return {
            'type': 'func_def',
            'name': func_name,
            'params': params,
            'body': body
        }

    # ----- identifier-based statements -----

    def parse_identifier_statement(self) -> Dict[str, Any]:
        # Look ahead to see if this is:
        #   name '(' ... ')' -> function call statement
        #   name '[' ... ']' '=' ... -> index assignment
        #   name '=' expr -> simple assignment
        #   otherwise, expression statement
        tok = self.current_token()
        assert tok.type == 'IDENTIFIER'
        ident_name = tok.value
        self.advance()

        # function call as statement: name(...)
        if self.current_token() and self.current_token().type == 'LPAREN':
            call_expr = self.finish_call({'type': 'identifier', 'value': ident_name})
            return {'type': 'expr_stmt', 'expr': call_expr}

        # index or assignment
        target: Dict[str, Any] = {'type': 'identifier', 'value': ident_name}

        # index: arr[expr]
        while self.current_token() and self.current_token().type == 'LBRACKET':
            self.advance()  # skip '['
            index_expr = self.parse_expression()
            self.expect('RBRACKET')
            target = {
                'type': 'index',
                'target': target,
                'index': index_expr
            }

        # if '=' then assignment (possibly to index)
        if self.current_token() and self.current_token().type == 'OPERATOR' and self.current_token().value == '=':
            self.advance()  # skip '='
            value = self.parse_expression()
            return {'type': 'assignment', 'target': target, 'value': value}

        # otherwise, pure expression starting with identifier
        expr = target
        return {'type': 'expr_stmt', 'expr': expr}

    # ----- print -----

    def parse_print(self) -> Dict[str, Any]:
        self.expect('KEYWORD', 'print')

        if self.current_token() and self.current_token().type == 'LPAREN':
            self.advance()  # '('
            args: List[Dict[str, Any]] = []

            while self.current_token() and self.current_token().type != 'RPAREN':
                args.append(self.parse_expression())
                if self.current_token() and self.current_token().type == 'COMMA':
                    self.advance()

            self.expect('RPAREN')
            return {'type': 'print', 'args': args}

        return {'type': 'print', 'args': []}

    # ----- for -----

    def parse_for(self) -> Dict[str, Any]:
        self.expect('KEYWORD', 'for')
        var_tok = self.expect('IDENTIFIER')
        var_name = var_tok.value

        self.expect('KEYWORD', 'in')
        iterable = self.parse_expression()
        self.expect('COLON')
        self.skip_newlines()

        # single-statement body (sufficient for your tests)
        body: List[Dict[str, Any]] = []
        stmt = self.parse_statement()
        if stmt:
            body.append(stmt)

        return {
            'type': 'for',
            'var': var_name,
            'iterable': iterable,
            'body': body
        }

    # ----- expressions -----

    def parse_expression(self) -> Dict[str, Any]:
        return self.parse_additive()

    def parse_additive(self) -> Dict[str, Any]:
        left = self.parse_multiplicative()

        while (self.current_token() and
               self.current_token().type == 'OPERATOR' and
               self.current_token().value in ['+', '-']):
            op = self.current_token().value
            self.advance()
            right = self.parse_multiplicative()
            left = {'type': 'binary_op', 'op': op, 'left': left, 'right': right}

        return left

    def parse_multiplicative(self) -> Dict[str, Any]:
        left = self.parse_postfix()

        while (self.current_token() and
               self.current_token().type == 'OPERATOR' and
               self.current_token().value in ['*', '/', '%']):
            op = self.current_token().value
            self.advance()
            right = self.parse_postfix()
            left = {'type': 'binary_op', 'op': op, 'left': left, 'right': right}

        return left

    def parse_postfix(self) -> Dict[str, Any]:
        # primary, then handle calls and indexing
        expr = self.parse_primary()

        while True:
            tok = self.current_token()
            if tok and tok.type == 'LPAREN':
                expr = self.finish_call(expr)
            elif tok and tok.type == 'LBRACKET':
                # index: expr[...]
                self.advance()  # '['
                index_expr = self.parse_expression()
                self.expect('RBRACKET')
                expr = {
                    'type': 'index',
                    'target': expr,
                    'index': index_expr
                }
            else:
                break

        return expr

    def finish_call(self, func_expr: Dict[str, Any]) -> Dict[str, Any]:
        # current token is '('
        self.expect('LPAREN')
        args: List[Dict[str, Any]] = []
        if self.current_token() and self.current_token().type != 'RPAREN':
            args.append(self.parse_expression())
            while self.current_token() and self.current_token().type == 'COMMA':
                self.advance()
                args.append(self.parse_expression())
        self.expect('RPAREN')
        return {'type': 'call', 'func': func_expr, 'args': args}

    def parse_primary(self) -> Dict[str, Any]:
        tok = self.current_token()
        if not tok:
            raise Exception("Unexpected end of input")

        if tok.type == 'NUMBER':
            self.advance()
            value = float(tok.value) if '.' in tok.value else int(tok.value)
            return {'type': 'number', 'value': value}

        if tok.type == 'STRING':
            self.advance()
            return {'type': 'string', 'value': tok.value[1:-1]}  # strip quotes

        if tok.type == 'IDENTIFIER':
            self.advance()
            return {'type': 'identifier', 'value': tok.value}

        if tok.type == 'LBRACKET':
            return self.parse_list()

        if tok.type == 'LPAREN':
            self.advance()
            expr = self.parse_expression()
            self.expect('RPAREN')
            return expr

        raise Exception(f"Unexpected token {tok}")

    def parse_list(self) -> Dict[str, Any]:
        self.expect('LBRACKET')
        elements: List[Dict[str, Any]] = []
        if self.current_token() and self.current_token().type != 'RBRACKET':
            elements.append(self.parse_expression())
            while self.current_token() and self.current_token().type == 'COMMA':
                self.advance()
                elements.append(self.parse_expression())
        self.expect('RBRACKET')
        return {'type': 'list', 'elements': elements}


class Interpreter:
    """Tree‑walking interpreter for the AST with functions and indexing."""

    def __init__(self):
        self.globals: Dict[str, Any] = {}
        self.functions: Dict[str, Dict[str, Any]] = {}
        self.output: List[str] = []

    # ---- Top-level execution ----

    def execute(self, statements: List[Dict[str, Any]]):
        for stmt in statements:
            self.execute_statement(stmt, self.globals)

    def execute_statement(self, stmt: Dict[str, Any], env: Dict[str, Any]):
        stype = stmt['type']

        if stype == 'print':
            values = [self.evaluate(arg, env) for arg in stmt['args']]
            line = ' '.join(str(v) for v in values)
            self.output.append(line)
            print(line)

        elif stype == 'assignment':
            value = self.evaluate(stmt['value'], env)
            self.assign_target(stmt['target'], value, env)

        elif stype == 'for':
            iterable = self.evaluate(stmt['iterable'], env)
            if iterable is None:
                iterable = []
            for item in iterable:
                env[stmt['var']] = item
                for body_stmt in stmt['body']:
                    self.execute_statement(body_stmt, env)

        elif stype == 'expr_stmt':
            self.evaluate(stmt['expr'], env)

        elif stype == 'func_def':
            # store function definition by name
            self.functions[stmt['name']] = stmt

    # ---- Assignment targets (var or index) ----

    def assign_target(self, target: Dict[str, Any], value: Any, env: Dict[str, Any]):
        if target['type'] == 'identifier':
            env[target['value']] = value
        elif target['type'] == 'index':
            container = self.evaluate(target['target'], env)
            idx = self.evaluate(target['index'], env)
            container[idx] = value
        else:
            raise Exception(f"Invalid assignment target {target}")

    # ---- Expression evaluation ----

    def evaluate(self, expr: Optional[Dict[str, Any]], env: Dict[str, Any]):
        if expr is None:
            return None

        etype = expr['type']

        if etype == 'number':
            return expr['value']
        if etype == 'string':
            return expr['value']
        if etype == 'identifier':
            return env.get(expr['value'], self.globals.get(expr['value'], None))
        if etype == 'list':
            return [self.evaluate(e, env) for e in expr['elements']]
        if etype == 'binary_op':
            left = self.evaluate(expr['left'], env)
            right = self.evaluate(expr['right'], env)
            op = expr['op']
            if op == '+':
                return left + right
            if op == '-':
                return left - right
            if op == '*':
                return left * right
            if op == '/':
                return left / right
            if op == '%':
                return left % right
        if etype == 'index':
            container = self.evaluate(expr['target'], env)
            idx = self.evaluate(expr['index'], env)
            return container[idx]
        if etype == 'call':
            return self.evaluate_call(expr, env)

        return None

    # ---- Function calls ----

    def evaluate_call(self, call_expr: Dict[str, Any], env: Dict[str, Any]):
        # Only support calling named functions: identifier(...)
        func_expr = call_expr['func']
        if func_expr['type'] != 'identifier':
            raise Exception("Only simple named function calls are supported")

        func_name = func_expr['value']
        if func_name not in self.functions:
            raise Exception(f"Undefined function '{func_name}'")

        func_def = self.functions[func_name]
        params = func_def['params']
        body = func_def['body']

        args_vals = [self.evaluate(a, env) for a in call_expr['args']]
        if len(args_vals) != len(params):
            raise Exception(f"Function '{func_name}' expected {len(params)} args, got {len(args_vals)}")

        # New local environment, but share mutable objects passed as args
        local_env: Dict[str, Any] = {}

        # allow reading globals if not in locals
        # (simple chain: locals -> globals)
        class EnvProxy(dict):
            def __getitem__(self, k):
                if k in self:
                    return dict.__getitem__(self, k)
                if k in self._globals:
                    return self._globals[k]
                raise KeyError(k)

        local = EnvProxy()
        local._globals = self.globals  # type: ignore

        for name, val in zip(params, args_vals):
            local[name] = val

        # execute body
        for stmt in body:
            self.execute_statement(stmt, local)

        # no return expression implemented (void functions)
        return None


def run_interpreter(code: str):
    print("=" * 60)
    print("SOURCE CODE:")
    print("=" * 60)
    print(code)
    print("\n" + "=" * 60)
    print("COMPILATION PROCESS:")
    print("=" * 60)

    # 1. Lexical analysis
    lexer = Lexer(code)
    tokens = lexer.tokenize()

    print("\n1. TOKENS GENERATED:")
    for t in tokens:
        if t.type != 'NEWLINE':
            print("  ", t)

    if lexer.errors:
        print("\nLEXICAL ERRORS:")
        for e in lexer.errors:
            print("  ", e)
        return

    # 2. Parsing
    parser = Parser(tokens)
    ast = parser.parse()

    print("\n2. ABSTRACT SYNTAX TREE:")
    for i, stmt in enumerate(ast, 1):
        print(f"   Statement {i}: {stmt}")

    if parser.errors:
        print("\nSYNTAX ERRORS:")
        for e in parser.errors:
            print("  ", e)
        return

    # 3. Execution
    print("\n" + "=" * 60)
    print("EXECUTION OUTPUT:")
    print("=" * 60)
    interp = Interpreter()
    interp.execute(ast)
    print("=" * 60)


def run_file(path: str):
    with open(path, "r", encoding="utf-8") as f:
        code = f.read()
    run_interpreter(code)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python interpreter.py <source.py|source.txt>")
        sys.exit(1)
    run_file(sys.argv[1])
