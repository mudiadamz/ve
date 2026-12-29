"""A language server for the tests: it knows a few words and no language.

    BAD        in the text is a problem (a warning when it is WARN)
    ask "crash" as a file's text, and it stops
"""
import json
import re
import sys

TEXTS, SAID = {}, []


def send(message):
    data = json.dumps(dict(message, jsonrpc="2.0")).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
    sys.stdout.buffer.flush()


def problems(uri):
    found = []
    for r, line in enumerate(TEXTS[uri].split("\n")):
        for m in re.finditer("BAD|WARN|HINT", line):
            a, b = (len(line[:i].encode("utf-16-le")) // 2 for i in m.span())
            found.append({"range": {"start": {"line": r, "character": a}, "end": {"line": r, "character": b}},
                          "severity": {"BAD": 1, "WARN": 2, "HINT": 4}[m.group()], "message": m.group() + " is wrong\nmore of it"})
    send({"method": "textDocument/publishDiagnostics", "params": {"uri": uri, "diagnostics": found}})


def answer(method, params):
    uri = params["textDocument"]["uri"]
    at = params["position"]
    if method == "textDocument/hover":
        return {"contents": {"kind": "markdown", "value": "```x\nword at %d\n```\n**bold** `code`" % at["character"]}}
    if method == "textDocument/definition":
        target = uri.rsplit("/", 1)[0] + "/other.zz"
        spot = {"start": {"line": 1, "character": 2}, "end": {"line": 1, "character": 3}}
        return [{"targetUri": target, "targetRange": spot, "targetSelectionRange": spot}]
    words = ["apple", "apply", "Apricot", "banana"]
    return {"isIncomplete": False, "items": [{"label": w, "kind": 3, "sortText": str(i)} for i, w in enumerate(words)] + [
        {"label": "appform", "insertText": "app(${1:x})", "insertTextFormat": 2}]}


while True:
    size = 0
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            sys.exit(0)
        if not line.strip():
            break
        if line.lower().startswith(b"content-length:"):
            size = int(line.split(b":")[1])
    m = json.loads(sys.stdin.buffer.read(size))
    method, params = m.get("method"), m.get("params") or {}
    if method == "initialize":
        send({"id": m["id"], "result": {"capabilities": {"hoverProvider": True, "definitionProvider": True,
                                                         "completionProvider": {"triggerCharacters": ["."]}}}})
        send({"id": "q1", "method": "workspace/configuration", "params": {"items": [{"section": "python.analysis"}, {"section": "no"}]}})
        send({"id": "q2", "method": "workspace/applyEdit", "params": {}})
    elif method == "exit":
        sys.exit(0)
    elif method in ("textDocument/didOpen", "textDocument/didChange"):
        uri = params["textDocument"]["uri"]
        TEXTS[uri] = params["textDocument"].get("text") if "text" in params["textDocument"] else params["contentChanges"][0]["text"]
        if TEXTS[uri].startswith("crash"):
            sys.exit(1)
        problems(uri)
    elif "id" in m and method:
        send({"id": m["id"], "result": answer(method, params) if "position" in params else None})
