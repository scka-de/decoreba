import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ferramentas"))

from gerar_aluno import PLACEHOLDER, MarkerError, strip_solutions  # noqa: E402

AUTHOR = """def f(x):
    # SOLUÇÃO: início
    y = x + 1
    return y
    # SOLUÇÃO: fim


def g():
    return 2
"""


def test_solution_block_becomes_placeholder_with_same_indent():
    student = strip_solutions(AUTHOR)
    assert f"    {PLACEHOLDER}\n" in student
    assert "x + 1" not in student
    assert "SOLUÇÃO" not in student


def test_code_outside_blocks_is_untouched():
    assert "def g():\n    return 2\n" in strip_solutions(AUTHOR)


def test_source_without_markers_is_unchanged():
    assert strip_solutions("a = 1\n") == "a = 1\n"


@pytest.mark.parametrize(
    "broken",
    [
        "# SOLUÇÃO: início\nx = 1\n",
        "x = 1\n# SOLUÇÃO: fim\n",
        "# SOLUÇÃO: início\n# SOLUÇÃO: início\n# SOLUÇÃO: fim\n",
    ],
)
def test_unbalanced_markers_are_rejected(broken):
    with pytest.raises(MarkerError):
        strip_solutions(broken)


# --- notebook do aluno -------------------------------------------------------

import nbformat  # noqa: E402

from gerar_aluno import Config, load_config, render  # noqa: E402

LESSON = """# ---
# jupyter:
#   curso:
#     gpu: {gpu}
# ---

# %% [markdown]
# # Uma pergunta?

# %%
def f(x):
    # SOLUÇÃO: início
    return x + 1
    # SOLUÇÃO: fim
"""

PUBLISHED = Config(repo_url="https://github.com/alguem/decoreba", branch="main")


def notebook(gpu="false", config=Config()):
    return nbformat.reads(render(LESSON.format(gpu=gpu), "modulos/m/nucleo/01-x.ipynb", config), as_version=4)


def test_student_notebook_has_no_solution_and_no_outputs():
    nb = notebook()
    code = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
    assert "x + 1" not in code and PLACEHOLDER in code
    assert all(not c.outputs and c.execution_count is None for c in nb.cells if c.cell_type == "code")


def test_setup_cell_comes_right_after_the_header():
    nb = notebook()
    assert nb.cells[0].cell_type == "markdown" and nb.cells[0].source.startswith("# Uma pergunta?")
    assert nb.cells[1].cell_type == "code" and 'find_spec("curso")' in nb.cells[1].source


def test_unpublished_repo_has_no_badge_and_asks_for_local_install():
    nb = notebook()
    assert "colab.research.google.com" not in nb.cells[0].source
    assert "pip install -e ." in nb.cells[1].source


def test_published_repo_gets_badge_and_pip_install():
    nb = notebook(config=PUBLISHED)
    assert (
        "https://colab.research.google.com/github/alguem/decoreba/blob/main/modulos/m/nucleo/01-x.ipynb"
        in nb.cells[0].source
    )
    assert "decoreba @ git+https://github.com/alguem/decoreba@main" in nb.cells[1].source


def test_gpu_lesson_asks_colab_for_a_gpu():
    assert "accelerator" not in notebook().metadata
    assert notebook(gpu="true").metadata["accelerator"] == "GPU"


def test_output_is_deterministic():
    source = LESSON.format(gpu="false")
    assert render(source, "a.ipynb", Config()) == render(source, "a.ipynb", Config())


def test_first_cell_must_be_markdown():
    with pytest.raises(ValueError):
        render("# %%\nx = 1\n", "a.ipynb", Config())


def test_repo_url_must_be_github(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[tool.curso]\nrepo_url = "https://exemplo.com/curso"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(pyproject)
