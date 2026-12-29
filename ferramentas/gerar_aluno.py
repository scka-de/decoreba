"""Gera a versão do aluno, em .ipynb, a partir das aulas de autoria.

As aulas de autor/ são arquivos .py no formato percent do Jupytext. As soluções
dos exercícios ficam entre dois marcadores:

    # SOLUÇÃO: início
    ...
    # SOLUÇÃO: fim

Para cada aula, este script:

1. troca cada bloco marcado por um `raise NotImplementedError`;
2. converte o resultado em notebook Jupyter, sem saídas;
3. acrescenta a célula de preparação do ambiente e, quando o endereço do repo
   está configurado no pyproject.toml, o botão "Abrir no Colab";
4. grava o .ipynb no caminho espelhado fora de autor/.

Um notebook em que o aluno já trabalhou nunca é sobrescrito, a menos que o
script receba --forcar.

Uso:
    python ferramentas/gerar_aluno.py                  # todas as aulas de autor/
    python ferramentas/gerar_aluno.py autor/modulos/00-revisao/nucleo/01-funcoes.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import jupytext
import nbformat

ROOT = Path(__file__).resolve().parent.parent
AUTHOR_DIR = ROOT / "autor"
STUDENT_DIR = ROOT
MANIFEST = ROOT / ".gerado.json"
PYPROJECT = ROOT / "pyproject.toml"

START = "# SOLUÇÃO: início"
END = "# SOLUÇÃO: fim"
PLACEHOLDER = 'raise NotImplementedError("Escreva aqui a sua solução.")'
PACKAGE = "decoreba"

GITHUB_URL = re.compile(r"^https://github\.com/(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?/?$")


class MarkerError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    """Onde o repo está publicado. Vazio enquanto o repo não é público."""

    repo_url: str = ""
    branch: str = "main"

    def github(self) -> tuple[str, str] | None:
        match = GITHUB_URL.match(self.repo_url)
        return (match["owner"], match["repo"]) if match else None


def load_config(pyproject: Path = PYPROJECT) -> Config:
    if not pyproject.exists():
        return Config()
    section = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool", {}).get("curso", {})
    config = Config(repo_url=section.get("repo_url", "").strip(), branch=section.get("branch", "main"))
    if config.repo_url and config.github() is None:
        raise ValueError(f"repo_url precisa ser um endereço do GitHub, e é: {config.repo_url}")
    return config


def strip_solutions(source: str, name: str = "<aula>") -> str:
    """Troca cada bloco de solução pelo marcador de exercício, mantendo a indentação."""
    out: list[str] = []
    inside = False
    for number, line in enumerate(source.splitlines(keepends=True), start=1):
        stripped = line.strip()
        if stripped == START:
            if inside:
                raise MarkerError(f"{name}:{number}: bloco de solução aberto dentro de outro")
            inside = True
            indent = line[: len(line) - len(line.lstrip())]
            out.append(f"{indent}{PLACEHOLDER}\n")
        elif stripped == END:
            if not inside:
                raise MarkerError(f"{name}:{number}: fim de solução sem início")
            inside = False
        elif not inside:
            out.append(line)
    if inside:
        raise MarkerError(f"{name}: bloco de solução sem fim")
    return "".join(out)


def setup_cell(config: Config) -> str:
    """Célula que deixa a biblioteca do curso disponível no Colab, no Kaggle e localmente."""
    lines = [
        "# Preparação do ambiente. Rode esta célula antes das outras.",
        "# No Colab e no Kaggle ela instala a biblioteca do curso. No seu computador,",
        "# com o repo instalado, ela não faz nada.",
        "import importlib",
        "import importlib.util",
    ]
    if config.github():
        lines += [
            "import subprocess",
            "import sys",
            "",
            'if importlib.util.find_spec("curso") is None:',
            "    subprocess.check_call(",
            f'        [sys.executable, "-m", "pip", "install", "--quiet", "{PACKAGE} @ git+{config.repo_url}@{config.branch}"]',
            "    )",
            "    importlib.invalidate_caches()",
        ]
    else:
        lines += [
            "",
            'if importlib.util.find_spec("curso") is None:',
            "    raise RuntimeError(",
            '        "A biblioteca do curso não está instalada. Na pasta do repo, rode: pip install -e ."',
            "    )",
        ]
    return "\n".join(lines)


def colab_badge(config: Config, notebook_path: str) -> str | None:
    github = config.github()
    if github is None:
        return None
    owner, repo = github
    url = f"https://colab.research.google.com/github/{owner}/{repo}/blob/{config.branch}/{notebook_path}"
    return f"[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)]({url})"


def build_notebook(source: str, notebook_path: str, config: Config) -> nbformat.NotebookNode:
    """Monta o notebook a partir de uma fonte percent. Não remove soluções: isso é feito antes."""
    notebook = jupytext.reads(source, fmt="py:percent")
    course = dict(notebook.metadata.get("curso", {}))

    cells = list(notebook.cells)
    if not cells or cells[0].cell_type != "markdown":
        raise ValueError(f"{notebook_path}: a primeira célula precisa ser o cabeçalho, em Markdown")

    badge = colab_badge(config, notebook_path)
    if badge:
        cells[0].source = f"{badge}\n\n{cells[0].source}"
    cells.insert(1, nbformat.v4.new_code_cell(setup_cell(config)))

    for index, cell in enumerate(cells):
        cell["id"] = f"celula-{index:03d}"
        cell.metadata = {}
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None

    metadata: dict = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
        "colab": {"provenance": []},
    }
    if course.get("gpu"):
        metadata["accelerator"] = "GPU"
        metadata["colab"]["gpuType"] = "T4"

    result = nbformat.v4.new_notebook(cells=cells, metadata=metadata)
    nbformat.validate(result)
    return result


def render(source: str, notebook_path: str, config: Config) -> str:
    """Texto final do .ipynb do aluno para uma fonte de autoria."""
    student_source = strip_solutions(source, notebook_path)
    return nbformat.writes(build_notebook(student_source, notebook_path, config)) + "\n"


def target_for(author_file: Path) -> tuple[Path, str]:
    relative = author_file.resolve().relative_to(AUTHOR_DIR).with_suffix(".ipynb")
    return STUDENT_DIR / relative, relative.as_posix()


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_manifest() -> dict[str, str]:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {}


def generate(author_file: Path, manifest: dict[str, str], config: Config, force: bool) -> str:
    target, key = target_for(author_file)
    text = render(author_file.read_text(encoding="utf-8"), key, config)

    if target.exists() and not force:
        current = digest(target.read_text(encoding="utf-8"))
        if current == digest(text):
            manifest[key] = current
            return f"igual      {key}"
        if manifest.get(key) != current:
            return f"PRESERVADO {key} (o aluno alterou o notebook; use --forcar para sobrescrever)"

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    manifest[key] = digest(text)
    return f"gerado     {key}"


def author_files() -> list[Path]:
    return sorted(AUTHOR_DIR.rglob("*.py"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("arquivos", nargs="*", type=Path, help="aulas de autor/; sem argumentos, todas")
    parser.add_argument("--forcar", action="store_true", help="sobrescreve notebooks que o aluno alterou")
    args = parser.parse_args(argv)

    config = load_config()
    manifest = load_manifest()
    status = 0
    for author_file in args.arquivos or author_files():
        try:
            print(generate(author_file, manifest, config, args.forcar))
        except ValueError as error:
            print(f"ERRO       {error}", file=sys.stderr)
            status = 1
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
