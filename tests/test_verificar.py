import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ferramentas"))

from gerar_aluno import Config, render  # noqa: E402
from verificar import check_author_run, check_form, check_student, count_paragraphs  # noqa: E402

GOOD = """# %% [markdown]
# # Isto é uma pergunta?

# %%
from curso import conferir


def f(x):
    # SOLUÇÃO: início
    return x + 1
    # SOLUÇÃO: fim


# %%
def test_f():
    assert f(1) == 2


conferir(test_f);

# %% [markdown]
# ## Fecho
#
# Uma frase.
"""


def test_good_lesson_has_no_form_problems():
    assert check_form(GOOD, "x.ipynb") == []


def test_title_must_be_a_question():
    problems = check_form(GOOD.replace("Isto é uma pergunta?", "Uma afirmação"), "x.ipynb")
    assert any("pergunta" in p for p in problems)


def test_lesson_needs_exercise_check_and_closing():
    bare = "# %% [markdown]\n# # Pergunta?\n\n# %%\nx = 1\n"
    problems = " ".join(check_form(bare, "x.ipynb"))
    assert "nenhum exercício" in problems and "conferir" in problems and "Fecho" in problems


def test_long_prose_without_code_is_flagged():
    wall = "\n#\n".join(f"# Parágrafo {i}." for i in range(7))
    source = GOOD.replace("# ## Fecho", wall + "\n#\n# ## Fecho")
    assert any("parágrafos seguidos" in p for p in check_form(source, "x.ipynb"))


def test_headings_formulas_and_tables_are_not_paragraphs():
    assert count_paragraphs("## Título\n\nTexto.\n\n$$x$$\n\n| a |\n| - |\n\nMais texto.") == 2


def test_author_version_runs_and_broken_solution_is_caught(tmp_path):
    assert check_author_run(GOOD, "x.ipynb", tmp_path) == []
    broken = GOOD.replace("return x + 1", "return x + 2")
    assert any("não roda até o fim" in p for p in check_author_run(broken, "x.ipynb", tmp_path))


def test_student_version_accepts_only_unsolved_exercises(tmp_path):
    target = tmp_path / "x.ipynb"
    target.write_text(render(GOOD, "x.ipynb", Config()), encoding="utf-8")
    assert check_student(GOOD, target, "x.ipynb", Config(), run=True) == []

    crashing = GOOD.replace("# ## Fecho", "# ## Fecho\n\n# %%\nundefined_name\n\n# %% [markdown]\n# Fim.")
    target.write_text(render(crashing, "x.ipynb", Config()), encoding="utf-8")
    problems = check_student(crashing, target, "x.ipynb", Config(), run=True)
    assert any("NameError" in p for p in problems)


def test_stale_student_version_is_caught(tmp_path):
    target = tmp_path / "x.ipynb"
    target.write_text(render(GOOD, "x.ipynb", Config()), encoding="utf-8")
    changed = GOOD.replace("Uma frase.", "Outra frase.")
    assert any("gere de novo" in p for p in check_student(changed, target, "x.ipynb", Config(), run=False))
