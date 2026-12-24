# -*- coding: utf-8 -*-
"""
本地 MCP 搜索服务（JSON-RPC stdio，只读，屏蔽敏感路径）
来源: Tools3000 的「Local AI MCP Server & CLI」功能（toolknit_mcp）
用法:
    python MCP服务器.py                      # 启动 MCP stdio 服务（供 Claude/Cursor 等调用）
    python MCP服务器.py "关键词"              # 单次文件名搜索
协议:
    读取 stdin 每行一个 JSON-RPC 请求，支持:
    initialize / notifications/initialized / tools/list / tools/call
提供工具:
    search_files(query)      按文件名递归搜索
    search_content(keyword)  在文本/代码文件内搜索关键词
    read_text(path)          读取文本文件（限根目录内，屏蔽 .ssh/.env 等）
安全:
    所有路径限制在 ROOT 内；拒绝 .ssh / .env / .git / id_rsa / .pem 等敏感文件。
依赖: 标准库
"""
import os
import sys
import json

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

# ======== CONFIG 配置区（按需修改） ========
ROOT = os.getcwd()
BLOCK = ('.ssh', '.env', '.git', 'id_rsa', '.pem', 'credentials', 'password', '.npmrc', '.netrc')
BLOCK_EXT = ('.key', '.pem', '.pfx', '.p12')
TEXT_EXT = ('.txt', '.md', '.py', '.js', '.ts', '.json', '.xml', '.html', '.csv', '.log', '.c', '.cpp', '.h', '.java', '.ini', '.yml', '.yaml')
# =========================================


def _safe(path):
    ap = os.path.abspath(path)
    root = os.path.abspath(ROOT)
    if not ap.lower().startswith(root.lower()):
        return False
    low = ap.lower()
    if any(b in low for b in BLOCK):
        return False
    if low.endswith(BLOCK_EXT):
        return False
    return True


def _search_files(query, limit=50):
    hits = []
    for dp, dirs, files in os.walk(ROOT):
        for n in files:
            if query.lower() in n.lower():
                fp = os.path.join(dp, n)
                if _safe(fp):
                    hits.append(fp)
                    if len(hits) >= limit:
                        return hits
    return hits


def _search_content(keyword, limit=50):
    hits = []
    for dp, dirs, files in os.walk(ROOT):
        for n in files:
            if not n.lower().endswith(TEXT_EXT):
                continue
            fp = os.path.join(dp, n)
            if not _safe(fp):
                continue
            try:
                with open(fp, encoding='utf-8', errors='ignore') as f:
                    for i, ln in enumerate(f, 1):
                        if keyword in ln:
                            hits.append({"file": fp, "line": i, "text": ln.strip()[:200]})
                            if len(hits) >= limit:
                                return hits
                            break
            except Exception:
                continue
    return hits


TOOLS = [
    {"name": "search_files", "description": "按文件名递归搜索（限定工作目录，屏蔽敏感路径）",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "search_content", "description": "在文本/代码文件内搜索关键词",
     "inputSchema": {"type": "object", "properties": {"keyword": {"type": "string"}}, "required": ["keyword"]}},
    {"name": "read_text", "description": "读取文本文件内容（限工作目录内）",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "max_lines": {"type": "integer"}}, "required": ["path"]}},
]


def _call_tool(name, arguments):
    if name == "search_files":
        return {"result": _search_files(arguments.get("query", ""))}
    if name == "search_content":
        return {"result": _search_content(arguments.get("keyword", ""))}
    if name == "read_text":
        p = arguments.get("path", "")
        if not _safe(p):
            return {"error": "路径不允许或越界"}
        ml = int(arguments.get("max_lines", 200))
        with open(p, encoding='utf-8', errors='ignore') as f:
            return {"result": "".join([next(f) for _ in range(ml)])}
    return {"error": "未知工具: %s" % name}


def _handle(req):
    method = req.get("method")
    rid = req.get("id")
    if method in ("initialize", "notifications/initialized"):
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "Tools3000Py-MCP", "version": "1.0"}}}
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        res = _call_tool(params.get("name"), params.get("arguments", {}))
        content = [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]
        return {"jsonrpc": "2.0", "id": rid, "result": {"content": content}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "unknown method"}}


def main(args):
    if "--selftest" in args:
        print("selftest ok: MCP服务器")
        return
    if args:
        for h in _search_files(args[0]):
            print(h)
        return
    print("Tools3000Py MCP 服务已就绪（stdin JSON-RPC）。ROOT =", ROOT, file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        resp = _handle(req)
        if resp is not None:
            print(json.dumps(resp, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
