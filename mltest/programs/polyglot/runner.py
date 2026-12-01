"""Runs a function (and its mutants) on many inputs, in Java, C, C++ or Prolog.

For compiled languages one harness program is generated that contains the original source (unchanged, so
line numbers in error reports match the student's code), every mutant as a renamed copy, and a table of all
test inputs. It is compiled once and prints one line per (version, case):
    @S v c            a case starts
    @R <value>        its result
    @E <type> <line> <message>    an exception (Java, C++)
A crash (division by zero, bad memory access) or an endless loop kills the process; the runner records it for
the current case and restarts the harness at the next case.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from mltest.programs.polyglot.languages import Func

WIN_CRASH = {0xC0000094: ("ZeroDivisionError", "it divides by zero"),
             0xC0000095: ("OverflowError", "an integer calculation overflows"),
             0xC0000005: ("MemoryError", "it reads or writes memory it should not (index out of range or bad pointer)"),
             0xC00000FD: ("StackOverflow", "it keeps calling itself and never stops"),
             0xC000001D: ("UndefinedBehaviour", "it does something the language does not allow"),
             0xC0000409: ("Abort", "it stops with a failed check"), 3: ("Abort", "it stops with a failed check"),
             -8: ("ZeroDivisionError", "it divides by zero"), -11: ("MemoryError", "bad memory access"),
             -6: ("Abort", "it stops with a failed check")}


@dataclass
class Outcome:
    value: str | None = None      # canonical text of the result
    error: str | None = None      # exception / crash type
    message: str = ""
    line: int | None = None       # source line of the error, when known
    printed: str = ""

    def key(self) -> str:
        return f"!{self.error}" if self.error else f"{self.value}|{self.printed.strip()}"


# ============================================================================ tools
def zig() -> list[str] | None:
    try:
        import ziglang  # noqa: F401
        return [sys.executable, "-m", "ziglang"]
    except ImportError:
        return None


def compiler_for(language: str) -> list[str] | None:
    if language in ("c", "cpp"):
        name = "gcc" if language == "c" else "g++"
        if shutil.which(name):
            return [shutil.which(name)]
        z = zig()
        return z + (["cc"] if language == "c" else ["c++"]) if z else None
    if language == "java":
        return [shutil.which("javac")] if shutil.which("javac") else None
    return None


def available(language: str) -> bool:
    return language == "prolog" or compiler_for(language) is not None


# ============================================================================ value literals
def canon(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.6g}"
    if isinstance(v, list):
        return "[" + ",".join(canon(x) for x in v) + "]"
    if isinstance(v, str):
        return json.dumps(v)
    return str(v)


def c_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def c_char(ch: str) -> str:
    return "'" + {"'": "\\'", "\\": "\\\\"}.get(ch, ch) + "'"


# ============================================================================ C / C++ harness
def _c_harness(func: Func, versions: list[str], cases: list[tuple]) -> str:
    cpp = func.language == "cpp"
    params = func.params
    lines = []
    if cpp:
        lines += ["#include <cstdio>", "#include <cstdlib>", "#include <cstring>", "#include <string>",
                  "#include <vector>", "#include <exception>"]
    else:
        lines += ["#include <stdio.h>", "#include <stdlib.h>", "#include <string.h>", "#include <stdbool.h>"]
    lines.append('#line 1 "source"')
    src = re.sub(r"\bint\s+main\s*\(", "int __user_main(", func.source)
    src = re.sub(r"\bvoid\s+main\s*\(", "void __user_main(", src)
    lines.append(src)
    lines.append('#line 1 "mutants"')
    for k, text in enumerate(versions[1:], 1):
        lines.append(re.sub(rf"\b{func.name}\b(?=\s*\()", f"{func.name}__m{k}", text))
    lines.append('#line 1 "harness"')
    n = len(cases)
    for i, p in enumerate(params):
        vals = [c[i] for c in cases]
        if p.type == "int":
            lines.append(f"static long long P{i}[] = {{{','.join(str(v) for v in vals)}}};")
        elif p.type == "float":
            lines.append(f"static double P{i}[] = {{{','.join(repr(float(v)) for v in vals)}}};")
        elif p.type == "bool":
            lines.append(f"static int P{i}[] = {{{','.join('1' if v else '0' for v in vals)}}};")
        elif p.type == "char":
            lines.append(f"static char P{i}[] = {{{','.join(c_char(v) for v in vals)}}};")
        elif p.type == "str":
            lines.append(f"static const char* P{i}[] = {{{','.join(c_str(v) for v in vals)}}};")
        elif p.type in ("int[]", "float[]"):
            flat, off, ln = [], [], []
            for v in vals:
                off.append(len(flat))
                ln.append(len(v))
                flat.extend(v)
            ctype = "int" if p.type == "int[]" else "double"
            lines.append(f"static {ctype} P{i}d[] = {{{','.join(str(x) for x in flat) or '0'}}};")
            lines.append(f"static int P{i}o[] = {{{','.join(map(str, off))}}};")
            lines.append(f"static int P{i}n[] = {{{','.join(map(str, ln))}}};")
    # printers
    lines += [
        "static void pr_int(long long v){printf(\"%lld\",v);}",
        "static void pr_float(double v){printf(\"%.6g\",v);}",
        "static void pr_bool(int v){printf(v?\"true\":\"false\");}",
        "static void pr_char(char v){printf(\"\\\"%c\\\"\",v);}",
        "static void pr_str(const char* s){putchar('\"'); if(!s){printf(\"(null)\");} else for(;*s;s++){"
        "if(*s=='\"'||*s=='\\\\')putchar('\\\\'); if(*s=='\\n'){printf(\"\\\\n\");continue;} putchar(*s);} putchar('\"');}",
    ]
    if cpp:
        lines += ["static void pr_vec(const std::vector<int>& v){putchar('[');for(size_t i=0;i<v.size();i++)"
                  "{if(i)putchar(',');printf(\"%d\",v[i]);}putchar(']');}",
                  "static void pr_vecd(const std::vector<double>& v){putchar('[');for(size_t i=0;i<v.size();i++)"
                  "{if(i)putchar(',');printf(\"%.6g\",v[i]);}putchar(']');}"]
    printer = {"int": "pr_int", "float": "pr_float", "bool": "pr_bool", "char": "pr_char",
               "str": "pr_str" if not cpp else "pr_str", "int[]": "pr_vec", "float[]": "pr_vecd"}
    lines.append("static void run(int v, int c){")
    prep, args = [], []
    size_of = {v: k for k, v in func.size_params.items()}
    for i, p in enumerate(params):
        if p.name in size_of:                         # length parameter of an array
            arr = [j for j, q in enumerate(params) if q.name == size_of[p.name]][0]
            args.append(f"P{arr}n[c]")
            continue
        if p.type in ("int[]", "float[]"):
            ctype = "int" if p.type == "int[]" else "double"
            if cpp and p.name not in func.size_params:
                prep.append(f"std::vector<{ctype}> a{i}(P{i}d+P{i}o[c], P{i}d+P{i}o[c]+P{i}n[c]);")
            else:
                prep.append(f"{ctype} a{i}[64]; memcpy(a{i}, P{i}d+P{i}o[c], sizeof({ctype})*P{i}n[c]);")
            args.append(f"a{i}")
        elif p.type == "str":
            if cpp and not re.search(rf"char\s*\*\s*{p.name}\b", func.text):
                prep.append(f"std::string a{i}(P{i}[c]);")
            else:
                prep.append(f"char a{i}[256]; strcpy(a{i}, P{i}[c]);")
            args.append(f"a{i}")
        elif p.type == "bool":
            args.append(f"(P{i}[c]!=0)")
        else:
            args.append(f"P{i}[c]")
    call_args = ", ".join(args)
    lines.append("  switch(v){")
    for k in range(len(versions)):
        name = func.name if k == 0 else f"{func.name}__m{k}"
        body = " ".join(prep)
        if func.ret == "void":
            stmt = f"{name}({call_args}); fflush(stdout); printf(\"\\n@R void\\n\");"
        elif func.ret == "str" and cpp and re.search(r"\bstring\b", func.text[:func.body_start - func.start]):
            stmt = f"std::string r = {name}({call_args}); printf(\"\\n@R \"); pr_str(r.c_str()); printf(\"\\n\");"
        else:
            rtype = {"int": "long long", "float": "double", "bool": "int", "char": "char", "str": "const char*",
                     "int[]": "std::vector<int>", "float[]": "std::vector<double>"}[func.ret]
            stmt = f"{rtype} r = {name}({call_args}); printf(\"\\n@R \"); {printer[func.ret]}(r); printf(\"\\n\");"
        if cpp:
            stmt = f"try {{ {stmt} }} catch (const std::exception& e) {{ printf(\"\\n@E exception 0 %s\\n\", e.what()); }}"
        lines.append(f"    case {k}: {{ {body} {stmt} }} break;")
    lines.append("  }")
    lines.append("}")
    lines += [f"int main(int argc, char** argv){{ int v0 = atoi(argv[1]), c0 = atoi(argv[2]);",
              "  setvbuf(stdout, NULL, _IONBF, 0);",
              f"  for(int v=v0; v<{len(versions)}; v++) for(int c=(v==v0?c0:0); c<{n}; c++){{"
              " printf(\"\\n@S %d %d\\n\", v, c); run(v, c); }",
              "  printf(\"\\n@DONE\\n\"); return 0; }"]
    return "\n".join(lines) + "\n"


# ============================================================================ Java harness
def _java_literal(p, v) -> str:
    if p.type == "int":
        return f"{v}L"
    if p.type == "float":
        return repr(float(v))
    if p.type == "bool":
        return "true" if v else "false"
    if p.type == "char":
        return "'" + {"'": "\\'", "\\": "\\\\"}.get(v, v) + "'"
    if p.type == "str":
        return json.dumps(v)
    return "{" + ",".join(str(x) if p.type == "int[]" else repr(float(x)) for x in v) + "}"


def _java_harness(func: Func, versions: list[str], cases: list[tuple]) -> str:
    src = re.sub(r"\bpublic\s+(?=(final\s+)?class\b)", "", func.source)
    src = re.sub(r"\bpublic\s+(?=interface\b|enum\b)", "", src)
    cls = func.class_name
    # the class body of the target class, copied once per mutant
    cm = re.search(rf"\bclass\s+{cls}\b", src)
    cbrace = src.index("{", cm.end())
    from mltest.programs.polyglot.languages import match_brace
    cend = match_brace(src, cbrace)
    class_text = src[cm.start():cend]
    out = [src, ""]
    orig_func = func.text
    for k, mutated in enumerate(versions[1:], 1):
        copy = class_text.replace(orig_func, mutated, 1)
        copy = re.sub(rf"\b{cls}\b", f"{cls}__m{k}", copy)
        copy = re.sub(r"\bpublic\s+static\s+void\s+main\s*\(", "static void __user_main(", copy)
        out.append(copy)
    jt = {"int": "long", "float": "double", "bool": "boolean", "char": "char", "str": "String",
          "int[]": "int[]", "float[]": "double[]"}
    lines = ["class Harness {"]
    for i, p in enumerate(func.params):
        vals = ",".join(_java_literal(p, c[i]) for c in cases)
        lines.append(f"  static {jt[p.type]}[] P{i} = {{{vals}}};")
    lines += [
        "  static String q(String s){ if(s==null) return \"null\"; StringBuilder b=new StringBuilder(\"\\\"\");"
        " for(char ch: s.toCharArray()){ if(ch=='\"'||ch=='\\\\') b.append('\\\\'); if(ch=='\\n'){b.append(\"\\\\n\");continue;}"
        " b.append(ch);} return b.append('\"').toString(); }",
        "  static String f(Object o){ if(o==null) return \"null\";"
        " if(o instanceof Double||o instanceof Float) return String.format(java.util.Locale.ROOT, \"%.6g\", ((Number)o).doubleValue())"
        ".replaceAll(\"(\\\\.[0-9]*?)0+(e|$)\",\"$1$2\").replaceAll(\"\\\\.(e|$)\",\"$1\");"
        " if(o instanceof String) return q((String)o); if(o instanceof Character) return q(String.valueOf(o));"
        " if(o instanceof int[]){ int[] a=(int[])o; StringBuilder b=new StringBuilder(\"[\"); for(int i=0;i<a.length;i++){if(i>0)b.append(',');b.append(a[i]);} return b.append(']').toString(); }"
        " if(o instanceof long[]){ long[] a=(long[])o; StringBuilder b=new StringBuilder(\"[\"); for(int i=0;i<a.length;i++){if(i>0)b.append(',');b.append(a[i]);} return b.append(']').toString(); }"
        " if(o instanceof double[]){ double[] a=(double[])o; StringBuilder b=new StringBuilder(\"[\"); for(int i=0;i<a.length;i++){if(i>0)b.append(',');b.append(f(a[i]));} return b.append(']').toString(); }"
        " return String.valueOf(o); }",
        "  static Object call(int v, int c) throws Throwable { switch(v){"]
    for k in range(len(versions)):
        target = cls if k == 0 else f"{cls}__m{k}"
        args = []
        for i, p in enumerate(func.params):
            e = f"P{i}[c]"
            if p.type == "int":
                e = f"({_java_param_type(func, p)})P{i}[c]"
            elif p.type in ("int[]", "float[]", "str"):
                e = f"P{i}[c]" if p.type == "str" else f"P{i}[c].clone()"
                if p.type == "int[]" and _java_param_type(func, p) == "long[]":
                    e = f"java.util.Arrays.stream(P{i}[c]).asLongStream().toArray()"
            elif p.type == "float" and _java_param_type(func, p) == "float":
                e = f"(float)P{i}[c]"
            args.append(e)
        call = f"{target}.{func.name}({', '.join(args)})"
        lines.append(f"    case {k}: {'{ ' + call + '; return VOID; }' if func.ret == 'void' else 'return ' + call + ';'}")
    lines += ["  } return null; }",
              "  static final Object VOID = new Object();",
              "  public static void main(String[] a) throws Exception {",
              "    int v0 = Integer.parseInt(a[0]), c0 = Integer.parseInt(a[1]);",
              "    java.io.PrintStream real = System.out;",
              f"    for(int v=v0; v<{len(versions)}; v++) for(int c=(v==v0?c0:0); c<{len(cases)}; c++){{",
              "      real.println(\"@S \" + v + \" \" + c); real.flush();",
              "      java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();",
              "      System.setOut(new java.io.PrintStream(buf));",
              "      try { Object r = call(v, c); System.setOut(real); real.print(buf.toString());",
              "        real.println(\"\\n@R \" + (r == VOID ? \"void\" : f(r))); }",
              "      catch (Throwable t) { System.setOut(real); real.print(buf.toString()); int line = -1;",
              f"        for (StackTraceElement s : t.getStackTrace()) if (s.getClassName().equals(\"{cls}\")) {{ line = s.getLineNumber(); break; }}",
              "        String m = String.valueOf(t.getMessage()).replace('\\n', ' ');",
              "        real.println(\"\\n@E \" + t.getClass().getSimpleName() + \" \" + line + \" \" + m); }",
              "      real.flush(); }",
              "    real.println(\"@DONE\"); } }"]
    return "\n".join(out) + "\n" + "\n".join(lines) + "\n"


def _java_param_type(func: Func, p) -> str:
    m = re.search(rf"([\w\[\]]+)\s+{p.name}\b", func.text[:func.body_start - func.start])
    return m.group(1) if m else "int"


# ============================================================================ running
def _parse(text: str, results: dict, nver: int, ncase: int) -> tuple[tuple[int, int] | None, bool]:
    current, printed, done = None, [], False
    for line in text.splitlines():
        if line.startswith("@S "):
            parts = line.split()
            current, printed = (int(parts[1]), int(parts[2])), []
        elif line.startswith("@R ") and current:
            results[current] = Outcome(value=line[3:].strip(), printed="\n".join(printed))
        elif line.startswith("@E ") and current:
            parts = line.split(" ", 3)
            ln = int(parts[2]) if len(parts) > 2 and parts[2].lstrip("-").isdigit() and int(parts[2]) > 0 else None
            results[current] = Outcome(error=parts[1], line=ln, message=parts[3] if len(parts) > 3 else "",
                                       printed="\n".join(printed))
        elif line.startswith("@DONE"):
            done = True
        elif current is not None and line != "":
            printed.append(line)
    return current, done


def _ubsan_line(stderr: str) -> tuple[int | None, str | None]:
    """Line and reason from a sanitizer report: clang ('source:12:5: runtime error: division by zero')
    or zig ('panic: division by zero' followed by 'source:12: 0x... in f')."""
    m = re.search(r"source:(\d+):\d+: runtime error: (.+)", stderr)
    if m:
        return int(m.group(1)), m.group(2)
    m = re.search(r"panic: (.+)", stderr)
    if m:
        frame = re.search(r"(?:^|[\\/\s])source:(\d+)", stderr[m.end():], re.M)
        return (int(frame.group(1)) if frame else None), m.group(1).strip()
    return None, None


def run_all(func: Func, versions: list[str], cases: list[tuple], workdir: Path,
            timeout: float = 6.0) -> tuple[dict, str | None]:
    """Return ({(version, case): Outcome}, compile error or None)."""
    workdir.mkdir(parents=True, exist_ok=True)
    if func.language == "prolog":
        return _run_prolog(func, versions, cases), None
    nver, ncase = len(versions), len(cases)
    if func.language == "java":
        src = workdir / "Harness.java"
        src.write_text(_java_harness(func, versions, cases), encoding="utf-8")
        comp = subprocess.run(compiler_for("java") + ["-nowarn", "-encoding", "UTF-8", "-d", str(workdir), str(src)],
                              capture_output=True, text=True)
        if comp.returncode:
            return {}, comp.stderr[-2000:]
        base = [shutil.which("java") or "java", "-Xss64m", "-cp", str(workdir), "Harness"]
    else:
        ext = ".cpp" if func.language == "cpp" else ".c"
        src = workdir / f"harness{ext}"
        src.write_text(_c_harness(func, versions, cases), encoding="utf-8")
        exe = workdir / ("harness.exe" if os.name == "nt" else "harness")
        flags = ["-O0", "-g", "-w", "-fsanitize=undefined", "-fno-sanitize-trap=undefined",
                 "-fno-sanitize=alignment,function,vptr"]
        if func.language == "c":
            flags.append("-lm")
        comp = subprocess.run(compiler_for(func.language) + [str(src), "-o", str(exe)] + flags,
                              capture_output=True, text=True)
        if comp.returncode:                     # retry without the sanitizer (not every toolchain has it)
            flags = ["-O0", "-g", "-w"] + (["-lm"] if func.language == "c" else [])
            comp = subprocess.run(compiler_for(func.language) + [str(src), "-o", str(exe)] + flags,
                                  capture_output=True, text=True)
            if comp.returncode:
                return {}, comp.stderr[-2000:]
        base = [str(exe)]
    results: dict = {}
    v, c = 0, 0
    while v < nver:
        try:
            p = subprocess.run(base + [str(v), str(c)], capture_output=True, text=True, timeout=timeout,
                               errors="replace")
            out, err, code, timed_out = p.stdout, p.stderr, p.returncode, False
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err, code, timed_out = "", None, True
        current, done = _parse(out, results, nver, ncase)
        if done:
            break
        if current is None:
            current = (v, c)
        if current not in results:
            if timed_out:
                results[current] = Outcome(error="StepLimitExceeded", message="never stops (endless loop)")
            else:
                line, why = _ubsan_line(err)
                kind = WIN_CRASH.get(code & 0xFFFFFFFF if code is not None and code > 0 else code,
                                     ("Crash", f"the program stops (exit code {code})"))
                if why and "division by zero" in why:
                    kind = ("ZeroDivisionError", "it divides by zero")
                elif why and ("out of bounds" in why or "index" in why or "null pointer" in why):
                    kind = ("IndexError", "it reads past the end of an array")
                elif why and "overflow" in why:
                    kind = ("OverflowError", "an integer calculation overflows")
                results[current] = Outcome(error=kind[0], message=why or kind[1],
                                           line=line if current[0] == 0 else None)
        if timed_out:                            # an endless loop: give up on the rest of this version
            for cc in range(current[1] + 1, ncase):
                results.setdefault((current[0], cc), Outcome(error="StepLimitExceeded", message="endless loop"))
            v, c = current[0] + 1, 0
        else:
            v, c = (current[0], current[1] + 1) if current[1] + 1 < ncase else (current[0] + 1, 0)
    return results, None


def _run_prolog(func: Func, versions: list[str], cases: list[tuple]) -> dict:
    from mltest.programs.polyglot.prolog import Prolog, PrologError
    results = {}
    for k, text in enumerate(versions):
        source = func.source if k == 0 else func.source[:func.start] + text + func.source[func.end:]
        p = Prolog(max_steps=20_000)
        try:
            p.consult(source)
        except PrologError as exc:
            for c in range(len(cases)):
                results[(k, c)] = Outcome(error="SyntaxError", message=exc.message, line=exc.line)
            continue
        for c, res in enumerate(p.call_many(func.name, [list(x) for x in cases],
                                            give_up_after=None if k == 0 else 3)):
            if isinstance(res, PrologError):
                results[(k, c)] = Outcome(error=res.kind, message=res.message, line=res.line if k == 0 else None)
            else:
                value, printed = res
                results[(k, c)] = Outcome(value=canon(value) if not isinstance(value, str) else
                                          (value if value == "false" else json.dumps(value)), printed=printed)
    return results
