"""Build the LaTeX report with Tectonic or XeLaTeX; no application edits."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("auto", "tectonic", "xelatex"), default="auto")
    parser.add_argument("--tectonic-path", type=Path)
    args = parser.parse_args()
    tectonic = str(args.tectonic_path.resolve()) if args.tectonic_path else shutil.which("tectonic")
    portable = HERE.parents[1] / "tmp/report-build/tools/tectonic.exe"
    if not tectonic and portable.is_file():
        tectonic = str(portable)
    xelatex = shutil.which("xelatex")
    engine = args.engine
    if engine == "auto":
        engine = "tectonic" if tectonic else "xelatex"
    if engine == "tectonic":
        if not tectonic:
            parser.error("Tectonic is missing: add it to PATH or use --tectonic-path.")
        commands = [[tectonic, "-X", "compile", "main.tex", "--keep-logs", "--keep-intermediates"]]
    else:
        bibtex = shutil.which("bibtex")
        if not xelatex or not bibtex:
            parser.error("XeLaTeX/BibTeX are missing. Install TeX Live or MiKTeX, or use Tectonic.")
        command = [xelatex, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error", "main.tex"]
        commands = [command, [bibtex, "main"], command, command]
    evidence = HERE / "evidence"
    evidence.mkdir(exist_ok=True)
    build_env = os.environ.copy()
    if tectonic and Path(tectonic).resolve() == portable.resolve():
        build_env.setdefault("TECTONIC_CACHE_DIR", str(portable.parent.parent / "cache"))
    with tempfile.TemporaryDirectory(prefix=".build-", dir=HERE) as temporary:
        build_dir = Path(temporary).resolve()
        if build_dir.parent != HERE or not build_dir.name.startswith(".build-"):
            raise RuntimeError("Temporary build directory is outside report/")
        for filename in ("main.tex", "references.bib"):
            shutil.copyfile(HERE / filename, build_dir / filename)
        shutil.copytree(HERE / "figures", build_dir / "figures")
        for pattern in ("*.png", "*.jpg", "*.jpeg"):
            for picture in HERE.glob(pattern):
                shutil.copyfile(picture, build_dir / picture.name)
        with (evidence / "build.log").open("w", encoding="utf-8") as log:
            for command in commands:
                log.write("$ " + subprocess.list2cmdline(command) + "\n")
                log.flush()
                result = subprocess.run(command, cwd=build_dir, env=build_env,
                                        stdout=log, stderr=subprocess.STDOUT, timeout=600)
                if (build_dir / "main.log").exists():
                    shutil.copyfile(build_dir / "main.log", evidence / "latex.log")
                if result.returncode:
                    print(f"Build failed ({result.returncode}); see {evidence / 'build.log'}", file=sys.stderr)
                    return result.returncode
        pdf = build_dir / "main.pdf"
        if not pdf.exists():
            raise RuntimeError("Compiler returned success without main.pdf")
        shutil.copyfile(pdf, HERE / "report.pdf")
    print(f"Built {HERE / 'report.pdf'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
