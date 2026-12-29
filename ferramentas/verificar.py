"""Verifica as aulas: forma, execução da versão de autoria e da versão do aluno.

Para cada aula de autor/:

1. Forma. O título é uma pergunta, há pelo menos um exercício conferido com
   `conferir`, nenhum trecho passa de cinco parágrafos sem código e existe a
   seção de fecho. Vale para as aulas de nucleo/ e para o modelo de aula.
2. Autoria. O notebook com as soluções roda do início ao fim, e todos os testes
   de `conferir` passam.
3. Aluno. O .ipynb gerado está em dia com a fonte, não tem saídas nem soluções,
   e roda do início ao fim com um único tipo de erro: o NotImplementedError dos
   exercícios ainda não resolvidos.

Uso:
    python ferramentas/verificar.py                 # todas as aulas
    python ferramentas/verificar.py autor/modelos/aula.py
    python ferramentas/verificar.py --sem-executar  # só forma e sincronia
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import jupytext
import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gerar_aluno import (  # noqa: E402
    END,
    ROOT,
    START,
    Config,
    author_files,
    build_notebook,
    load_config,
    render,
    target_for,
)

MAX_PARAGRAPHS = 5
CELL_TIMEOUT_S = 1800
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def is_lesson(key: str) -> bool:
    return "/nucleo/" in f"/{key}" or key == "modelos/aula.ipynb"


def count_paragraphs(markdown: str) -> int:
    """Conta parágrafos de prosa: ignora títulos, fórmulas em bloco, tabelas e blocos de código."""
    blocks = [block.strip() for block in re.split(r"\n\s*\n", markdown) if block.strip()]
    return sum(1 for block in blocks if not block.startswith(("#", "$$", "|", "```")))


def check_form(source: str, key: str) -> list[str]:
    problems: list[str] = []
    notebook = jupytext.reads(source, fmt="py:percent")
    cells = notebook.cells

    first_line = cells[0].source.strip().splitlines()[0] if cells and cells[0].cell_type == "markdown" else ""
    if not first_line.startswith("# "):
        problems.append("a primeira célula precisa começar pelo título, com '# '")
    elif not first_line.rstrip().endswith("?"):
        problems.append(f"o título precisa ser uma pergunta: {first_line[2:]!r}")

    if source.count(START) == 0:
        problems.append("não há nenhum exercício (bloco de solução)")
    if "conferir(" not in source:
        problems.append("nenhum exercício é conferido com conferir(...)")
    if not any(c.cell_type == "markdown" and re.search(r"^## Fecho\b", c.source, re.M) for c in cells):
        problems.append("falta a seção '## Fecho'")

    run = 0
    for index, cell in enumerate(cells):
        if cell.cell_type == "code":
            run = 0
            continue
        run += count_paragraphs(cell.source)
        if run > MAX_PARAGRAPHS:
            problems.append(f"mais de {MAX_PARAGRAPHS} parágrafos seguidos sem código, perto da célula {index + 1}")
            run = 0
    return problems


def execute(notebook: nbformat.NotebookNode, workdir: Path, allow_errors: bool) -> nbformat.NotebookNode:
    client = NotebookClient(
        notebook,
        timeout=CELL_TIMEOUT_S,
        kernel_name="python3",
        allow_errors=allow_errors,
        resources={"metadata": {"path": str(workdir)}},
    )
    client.execute()
    return notebook


def errors_of(notebook: nbformat.NotebookNode) -> list[tuple[int, str, str]]:
    found = []
    for index, cell in enumerate(notebook.cells):
        for output in cell.get("outputs", []):
            if output.get("output_type") == "error":
                found.append((index + 1, output.get("ename", ""), output.get("evalue", "")))
    return found


def check_author_run(source: str, key: str, workdir: Path) -> list[str]:
    notebook = build_notebook(source, key, Config())
    os.environ["CURSO_ESTRITO"] = "1"
    try:
        execute(notebook, workdir, allow_errors=False)
    except CellExecutionError as error:
        last_line = ANSI.sub("", str(error)).strip().splitlines()[-1]
        return [f"a versão de autoria não roda até o fim: {last_line}"]
    finally:
        os.environ.pop("CURSO_ESTRITO", None)
    return []


def check_student(source: str, target: Path, key: str, config: Config, run: bool) -> list[str]:
    if not target.exists():
        return ["a versão do aluno não foi gerada; rode ferramentas/gerar_aluno.py"]

    problems: list[str] = []
    text = target.read_text(encoding="utf-8")
    if text != render(source, key, config):
        problems.append("a versão do aluno está diferente da fonte; gere de novo")
    if START in text or END in text:
        problems.append("a versão do aluno contém um marcador de solução")

    notebook = nbformat.reads(text, as_version=4)
    if any(cell.get("outputs") for cell in notebook.cells if cell.cell_type == "code"):
        problems.append("a versão do aluno foi gravada com saídas")

    if run and not problems:
        os.environ.pop("CURSO_ESTRITO", None)
        executed = execute(notebook, target.parent, allow_errors=True)
        errors = errors_of(executed)
        for cell_number, name, value in errors:
            if name != "NotImplementedError":
                problems.append(f"célula {cell_number} da versão do aluno falha com {name}: {value}")
        if not any(name == "NotImplementedError" for _, name, _ in errors) and "conferir(" not in text:
            problems.append("a versão do aluno não tem exercício por resolver")
    return problems


def verify(author_file: Path, config: Config, run: bool) -> list[str]:
    target, key = target_for(author_file)
    source = author_file.read_text(encoding="utf-8")
    problems: list[str] = []
    if is_lesson(key):
        problems += check_form(source, key)
    if run:
        workdir = target.parent if target.parent.exists() else ROOT
        problems += check_author_run(source, key, workdir)
    problems += check_student(source, target, key, config, run)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("arquivos", nargs="*", type=Path, help="aulas de autor/; sem argumentos, todas")
    parser.add_argument("--sem-executar", action="store_true", help="confere só a forma e a sincronia")
    args = parser.parse_args(argv)

    config = load_config()
    failed = 0
    files = args.arquivos or author_files()
    for author_file in files:
        _, key = target_for(author_file)
        problems = verify(author_file, config, run=not args.sem_executar)
        if problems:
            failed += 1
            print(f"FALHOU  {key}")
            for problem in problems:
                print(f"        - {problem}")
        else:
            print(f"ok      {key}")
    print(f"\n{len(files) - failed} de {len(files)} aulas em ordem.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
