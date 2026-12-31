"""Build-time AST stripping, encrypted in-memory vault, and web_ui minification for CDID Freecam."""

from __future__ import annotations

import ast
import hashlib
import hmac
import importlib.machinery
import json
import os
import re
import secrets
import shutil
import subprocess
import zlib
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "apps" / "pc-receiver"
PKG_DIR = SRC_DIR / "freecam_receiver"
DEFAULT_OUT_DIR = SRC_DIR / ".protected_build"

VAULT_MAGIC = b"LXV1"


class _DocstringStripper(ast.NodeTransformer):
    """Strip module, class, and function docstrings while preserving all runtime semantics."""

    def _strip_body(self, body: list[ast.stmt]) -> list[ast.stmt]:
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            rest = body[1:]
            return rest if rest else [ast.Pass()]
        return body

    def visit_Module(self, node: ast.Module) -> ast.AST:
        self.generic_visit(node)
        node.body = self._strip_body(node.body)
        return node

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        self.generic_visit(node)
        node.body = self._strip_body(node.body)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        self.generic_visit(node)
        node.body = self._strip_body(node.body)
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AST:
        self.generic_visit(node)
        node.body = self._strip_body(node.body)
        return node


def _xor_ctr_stream(key: bytes, salt: bytes, data: bytes) -> bytes:
    """Pure-stdlib SHA-256 CTR stream cipher."""
    out = bytearray(len(data))
    blocks = (len(data) + 31) // 32
    offset = 0
    for counter in range(blocks):
        block = hashlib.sha256(key + salt + counter.to_bytes(4, "big")).digest()
        chunk = data[offset : offset + 32]
        for i, b in enumerate(chunk):
            out[offset + i] = b ^ block[i]
        offset += len(chunk)
    return bytes(out)


def _extract_version() -> str:
    init_text = (PKG_DIR / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', init_text)
    return m.group(1) if m else "3.2.2"


def _strip_module_source(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    tree = ast.parse(raw, filename=path.name)
    cleaned = _DocstringStripper().visit(tree)
    ast.fix_missing_locations(cleaned)
    return ast.unparse(cleaned)


def _make_loader_source(version: str, shard_a: list[int], shard_b: list[int]) -> str:
    return f'''import hashlib as _hl, hmac as _hm, importlib.abc as _ia, importlib.machinery as _im, json as _js, os as _os, pathlib as _pl, sys as _sy, zlib as _zl
__version__ = {version!r}
_KA = {shard_a!r}
_KB = {shard_b!r}
_MG = b"LXV1"
if _sy.gettrace() is not None:
    raise SystemExit(1)
_os.environ.pop("PYTHONINSPECT", None)
_os.environ.pop("PYTHONBREAKPOINT", None)
_BASE = _pl.Path(getattr(_sy, "_MEIPASS", _pl.Path(__file__).resolve().parent.parent))
_PKG = _pl.Path(__file__).resolve().parent
_VPATH = _BASE / "freecam_receiver" / "_core.bin"
if not _VPATH.is_file():
    _VPATH = _PKG / "_core.bin"

def _xs(_k, _s, _d):
    _o = bytearray(len(_d))
    _n = (len(_d) + 31) // 32
    _p = 0
    for _c in range(_n):
        _b = _hl.sha256(_k + _s + _c.to_bytes(4, "big")).digest()
        _ch = _d[_p:_p + 32]
        for _i, _v in enumerate(_ch):
            _o[_p + _i] = _v ^ _b[_i]
        _p += len(_ch)
    return bytes(_o)

def _load_vault():
    _raw = _VPATH.read_bytes()
    if len(_raw) < 52 or _raw[:4] != _MG:
        raise ImportError("corrupt vault")
    _salt = _raw[4:20]
    _ct = _raw[20:-32]
    _tag = _raw[-32:]
    _key = bytes(a ^ b for a, b in zip(_KA, _KB))
    _exp = _hm.new(_key, _MG + _salt + _ct, _hl.sha256).digest()
    if not _hm.compare_digest(_tag, _exp):
        raise ImportError("vault integrity failed")
    return _js.loads(_zl.decompress(_xs(_key, _salt, _ct)).decode("utf-8"))

_MODS = _load_vault()

class _VL(_ia.Loader):
    def __init__(self, _n, _s):
        self._n = _n
        self._s = _s
    def create_module(self, _spec):
        return None
    def exec_module(self, _mod):
        _mod.__file__ = str(_PKG / "_m")
        _mod.__package__ = __name__
        _code = compile(self._s, "<core>", "exec", optimize=2)
        exec(_code, _mod.__dict__)

class _VF(_ia.MetaPathFinder):
    def find_spec(self, _fn, _path, _target=None):
        _pfx = __name__ + "."
        if not _fn.startswith(_pfx):
            return None
        _sub = _fn[len(_pfx):]
        if _sub in _MODS:
            return _im.ModuleSpec(_fn, _VL(_fn, _MODS[_sub]))
        return None

if not any(type(_f).__name__ == "_VF" for _f in _sy.meta_path):
    _sy.meta_path.insert(0, _VF())
'''


def _make_main_source() -> str:
    return (
        "import os as _os, sys as _sy\n"
        "_os.environ.pop('PYTHONINSPECT', None)\n"
        "_os.environ.pop('PYTHONBREAKPOINT', None)\n"
        "if _sy.gettrace() is not None:\n"
        "    raise SystemExit(1)\n"
        "import freecam_receiver\n"
        "from freecam_receiver.app import main\n"
        "if __name__ == '__main__':\n"
        "    raise SystemExit(main())\n"
    )


def _find_esbuild_cmd() -> list[str] | None:
    local_win = ROOT_DIR / "node_modules" / ".bin" / "esbuild.cmd"
    if local_win.is_file():
        return [str(local_win)]
    local_unix = ROOT_DIR / "node_modules" / ".bin" / "esbuild"
    if local_unix.is_file():
        return [str(local_unix)]
    found = shutil.which("esbuild")
    if found:
        return [found]
    npx = shutil.which("npx.cmd") or shutil.which("npx")
    if npx:
        return [npx, "esbuild"]
    return None


def _minify_web_file(src: Path, dst: Path, kind: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if kind == "html":
        text = src.read_text(encoding="utf-8")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        text = re.sub(r">\s+<", "><", text)
        dst.write_text(text.strip(), encoding="utf-8")
        return

    cmd = _find_esbuild_cmd()
    if cmd is not None:
        args = [*cmd, str(src), "--minify", "--legal-comments=none", f"--outfile={dst}"]
        if kind == "js":
            args.append("--drop:console")
        proc = subprocess.run(args, capture_output=True, text=True, check=False)
        if proc.returncode == 0 and dst.is_file():
            return
    shutil.copy2(src, dst)


def build_protected_staging(out_dir: Path | None = None) -> Path:
    """Create a protected staging tree with encrypted Python vault and minified web_ui."""
    target = out_dir if out_dir is not None else DEFAULT_OUT_DIR
    if target.exists():
        shutil.rmtree(target)
    pkg_out = target / "freecam_receiver"
    web_out = target / "web_ui"
    assets_out = target / "assets"
    pkg_out.mkdir(parents=True, exist_ok=True)
    web_out.mkdir(parents=True, exist_ok=True)
    assets_out.mkdir(parents=True, exist_ok=True)

    # 1. Strip AST docstrings & comments from all freecam_receiver modules.
    modules: dict[str, str] = {}
    for py_file in sorted(PKG_DIR.glob("*.py")):
        if py_file.name == "__init__.py":
            continue
        modules[py_file.stem] = _strip_module_source(py_file)

    compressed = zlib.compress(
        json.dumps(modules, separators=(",", ":")).encode("utf-8"),
        level=9,
    )
    build_key = secrets.token_bytes(32)
    salt = secrets.token_bytes(16)
    ciphertext = _xor_ctr_stream(build_key, salt, compressed)
    tag = hmac.new(build_key, VAULT_MAGIC + salt + ciphertext, hashlib.sha256).digest()
    (pkg_out / "_core.bin").write_bytes(VAULT_MAGIC + salt + ciphertext + tag)

    # 2. Split key into two XOR integer shards for the in-memory loader.
    shard_a_bytes = secrets.token_bytes(32)
    shard_a = list(shard_a_bytes)
    shard_b = [a ^ k for a, k in zip(shard_a_bytes, build_key)]
    version = _extract_version()
    (pkg_out / "__init__.py").write_text(_make_loader_source(version, shard_a, shard_b), encoding="utf-8")
    (target / "main.py").write_text(_make_main_source(), encoding="utf-8")

    # 3. Minify web_ui files.
    web_src = SRC_DIR / "web_ui"
    for item in sorted(web_src.iterdir()):
        if not item.is_file():
            continue
        dst = web_out / item.name
        if item.suffix == ".js":
            _minify_web_file(item, dst, "js")
        elif item.suffix == ".css":
            _minify_web_file(item, dst, "css")
        elif item.suffix == ".html":
            _minify_web_file(item, dst, "html")
        else:
            shutil.copy2(item, dst)

    # 4. Copy static assets.
    assets_src = SRC_DIR / "assets"
    if assets_src.is_dir():
        for item in sorted(assets_src.iterdir()):
            if item.is_file():
                shutil.copy2(item, assets_out / item.name)

    return target


def main() -> None:
    out = build_protected_staging()
    vault_size = (out / "freecam_receiver" / "_core.bin").stat().st_size
    print(f"[protect] Protected staging ready at {out} (vault={vault_size} bytes)")


if __name__ == "__main__":
    main()
