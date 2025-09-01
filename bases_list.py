from __future__ import annotations
import os, re, json, yaml, argparse
from pathlib import Path
from datetime import datetime
from typing import Any, Tuple

# ---------- Helpers to read vault notes ----------
TAG_RE = re.compile(r'(?<!\w)#([A-Za-z0-9/_-]+)')
WIKILINK_RE = re.compile(r'\[\[([^\]]+)\]\]')

def read_frontmatter_and_body(path: Path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    fm = {}
    body = text
    if text.startswith('---'):
        parts = text.split('---', 2)
        if len(parts) >= 3:
            _, fm_raw, body = parts[0], parts[1], parts[2]
            try:
                fm = yaml.safe_load(fm_raw) or {}
            except Exception:
                fm = {}
    return fm if isinstance(fm, dict) else {}, body

def collect_file_props(root: Path, path: Path):
    stat = path.stat()
    rel = path.relative_to(root)
    fm, body = ( {}, "" )
    tags = []
    links = []
    embeds = []
    if path.suffix.lower() == ".md":
        fm, body = read_frontmatter_and_body(path)
        tags = set(fm.get("tags", []) if isinstance(fm.get("tags"), list) else ([] if fm.get("tags") in (None, "", False) else [fm.get("tags")]))
        tags |= set(TAG_RE.findall(body))
        links = [m.strip() for m in WIKILINK_RE.findall(body)]
        embeds = [s[1:] for s in re.findall(r'!\[\[([^\]]+)\]\]', body)]
    return {
        "note": fm,  # frontmatter
        "file": {
            "name": path.stem,            # basename without extension
            "ext": path.suffix[1:],       # without dot
            "path": str(rel).replace("\\","/"),
            "folder": str(rel.parent).replace("\\","/"),
            "size": stat.st_size,
            "ctime": datetime.fromtimestamp(stat.st_ctime),
            "mtime": datetime.fromtimestamp(stat.st_mtime),
            "tags": sorted(tags),
            "links": links,
            "embeds": embeds,
        },
        "raw_path": str(path),
    }

# ---------- Bases-like functions ----------
def file_has_tag(ctx, tag: str) -> bool:
    t = tag.lstrip("#")
    return t in ctx["file"]["tags"]

def file_in_folder(ctx, folder: str) -> bool:
    f = folder.strip("/").strip()
    return ctx["file"]["folder"].startswith(f)

def file_has_link(ctx, target: str) -> bool:
    t = target.strip()
    stem = Path(t).stem
    return (stem in ctx["file"]["links"]) or (t in ctx["file"]["links"])

SUPPORTED_FUNCTIONS = {
    "file.hasTag": file_has_tag,
    "file.inFolder": file_in_folder,
    "file.hasLink": file_has_link,
}

# ---------- Filter expression parsing ----------
OP_RE = re.compile(r'\s*(==|!=|>=|<=|>|<)\s*')

def coerce_literal(s: str):
    s = s.strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    if s.lower() == "true": return True
    if s.lower() == "false": return False
    try:
        if "." in s: return float(s)
        return int(s)
    except ValueError:
        return s  # bare identifier; resolve later

def lookup_prop(ctx, identifier: str):
    identifier = identifier.strip()
    if identifier.startswith("file."):
        key = identifier.split(".", 1)[1]
        return ctx["file"].get(key)
    if identifier.startswith("note."):
        key = identifier.split(".", 1)[1]
        return ctx["note"].get(key)
    return ctx["note"].get(identifier)

def eval_comparison(ctx, left: str, op: str, right: str) -> bool:
    lv = lookup_prop(ctx, left) if not (left.startswith('"') or left.startswith("'")) else coerce_literal(left)
    rv = lookup_prop(ctx, right) if not (right.startswith('"') or right.startswith("'")) else coerce_literal(right)
    def coerce_num(x):
        try: return float(x)
        except Exception: return None
    if isinstance(lv, (int,float)) or isinstance(rv, (int,float)):
        ln = coerce_num(lv); rn = coerce_num(rv)
        if ln is not None and rn is not None:
            return {"==": ln==rn, "!=": ln!=rn, ">": ln>rn, "<": ln<rn, ">=": ln>=rn, "<=": ln<=rn}[op]
    # string compare fallback
    sl, sr = ("" if lv is None else str(lv)), ("" if rv is None else str(rv))
    return {"==": sl==sr, "!=": sl!=sr, ">": sl>sr, "<": sl<sr, ">=": sl>=sr, "<=": sl<=sr}[op]

def parse_filter_expr(expr: str):
    s = expr.strip()
    m = re.match(r'^(file\.(?:hasTag|inFolder|hasLink))\((.*)\)$', s)
    if m:
        fname, args = m.group(1), m.group(2)
        arg = args.strip()
        if arg.endswith(","): arg = arg[:-1]
        return ("func", fname, coerce_literal(arg))
    parts = OP_RE.split(s, maxsplit=1)
    if len(parts) == 3:
        left, op, right = parts
        return ("cmp", left.strip(), op, right.strip())
    raise ValueError(f"Unsupported filter expression: {expr}")

def eval_filter_expr(ctx, parsed):
    kind = parsed[0]
    if kind == "func":
        _, fname, arg = parsed
        fn = SUPPORTED_FUNCTIONS.get(fname)
        return False if not fn else fn(ctx, arg)
    if kind == "cmp":
        _, left, op, right = parsed
        return eval_comparison(ctx, left, op, right)
    return False

def eval_filters(ctx, node):
    if node is None:
        return True
    if isinstance(node, str):
        s = node.strip()
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            s = s[1:-1]
        return eval_filter_expr(ctx, parse_filter_expr(s))
    if isinstance(node, dict):
        if "and" in node: return all(eval_filters(ctx, x) for x in node["and"])
        if "or"  in node: return any(eval_filters(ctx, x) for x in node["or"])
        if "not" in node: return not all(eval_filters(ctx, x) for x in node["not"])
    return True

# ---------- Sorting / shaping ----------
def resolve_prop(ctx, prop: str):
    if prop == "file.basename":
        prop = "file.name"
    if prop.startswith("file."):
        return ctx["file"].get(prop.split(".", 1)[1])
    if prop.startswith("note."):
        return ctx["note"].get(prop.split(".", 1)[1])
    if prop in ctx["note"]:
        return ctx["note"][prop]
    return ctx["file"].get(prop)

def sort_key_for(value: Any) -> Tuple[int, Any]:
    # None last
    if value is None:
        return (1, "")
    # keep datetimes and numbers sortable as-is; strings casefolded
    if isinstance(value, (int, float, datetime)):
        return (0, value)
    return (0, str(value).casefold())

def shape_row(ctx, order_cols=None):
    base = {
        "path": ctx["file"]["path"],
        "file.name": ctx["file"]["name"],
        "file.ext": ctx["file"]["ext"],
        "tags": ctx["file"]["tags"] or ctx["note"].get("tags"),
    }
    if not order_cols:
        return base
    row = {}
    for col in order_cols:
        if "." in col:
            row[col] = resolve_prop(ctx, col)
        else:
            if col == "tags":
                row[col] = ctx["file"]["tags"] or ctx["note"].get("tags")
            else:
                row[col] = ctx["note"].get(col)
    row["_path"] = ctx["file"]["path"]
    return row

# ---------- Main selection ----------
def select_from_base(vault_dir: str, base_file: str, view_name: str | None,
                     limit: int, emit: str, link_mode: str):
    base = yaml.safe_load(Path(base_file).read_text(encoding="utf-8"))
    global_filters = base.get("filters")
    views = base.get("views", [])
    view_filters = None
    order_cols = None
    sort_spec = None

    if view_name:
        for v in views:
            if v.get("name") == view_name:
                view_filters = v.get("filters")
                order_cols = v.get("order", None)
                sort_spec = v.get("sort", None)
                break
        if view_filters is None:
            raise ValueError(f"View named '{view_name}' not found in {base_file}")

    def combined(ctx):
        return eval_filters(ctx, global_filters) and eval_filters(ctx, view_filters)

    root = Path(vault_dir)
    items = []
    for p in root.rglob("*"):
        if p.is_file():
            ctx = collect_file_props(root, p)
            if combined(ctx):
                items.append((ctx, shape_row(ctx, order_cols)))

    # Apply sort (multi-key, stable)
    if sort_spec:
        for entry in reversed(sort_spec):
            prop = entry.get("property")
            direction = entry.get("direction", "ASC").upper()
            reverse = (direction == "DESC")
            items.sort(key=lambda it: sort_key_for(resolve_prop(it[0], prop)), reverse=reverse)

    # Apply limit
    if limit is not None and limit > -1:
        items = items[:limit]

    # Emit
    if emit == "json":
        return json.dumps([row for _, row in items], indent=2, ensure_ascii=False)
    elif emit == "md":
        # Emit Obsidian wikilinks, one per line
        lines = []
        for ctx, _ in items:
            if link_mode == "basename":
                lines.append(f"[[{ctx['file']['name']}]]")
            else:  # path
                # Obsidian also supports [[path/to/note|basename]] if you prefer display text
                lines.append(f"[[{ctx['file']['path']}]]")
        return "\n".join(lines)
    elif emit == "paths":
        return "\n".join(ctx["file"]["path"] for ctx, _ in items)
    else:
        raise ValueError(f"Unknown emit mode: {emit}")

if __name__ == "__main__":
    #ap = argparse.ArgumentParser(description="Run (a subset of) Obsidian Bases selection in Python.")
    #ap.add_argument("--vault", required=True, help="Path to vault root")
    vault=r"C:\Proj\Obsidian Vault"

    #ap.add_argument("--base", required=True, help="Path to .base file")
    base=r"C:\Proj\Obsidian Vault\3- Projects\AIC\AIC Base.base"
    #ap.add_argument("--view", default=None, help="Optional view name inside the base")
    view="Table"
    #ap.add_argument("--limit", type=int, default=50, help="Max results; -1 for unlimited (default: 50)")
    limit=30
    #ap.add_argument("--emit", choices=["json","md","paths"], default="json",
           #         help="Output format: json (rows), md (wikilinks), or paths")
    emit="md"

    #ap.add_argument("--link-mode", choices=["basename","path"], default="basename",
                  #  help="When --emit md: use [[basename]] or [[path]]")
    link="basename"
    #args = ap.parse_args()
    out = select_from_base(vault, base, view, limit, emit, link)
    print(out)
