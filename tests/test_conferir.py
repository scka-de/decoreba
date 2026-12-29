import pytest

from curso import conferir


def passes():
    """Um teste que passa"""


def fails():
    """Um teste que falha"""
    assert 1 == 2, "deu 1"


def unsolved():
    raise NotImplementedError("Escreva aqui a sua solução.")


def crashes():
    return 1 / 0


def test_all_passing_returns_true(capsys):
    assert conferir(passes) is True
    out = capsys.readouterr().out
    assert "✓ Um teste que passa" in out and "1 de 1 passaram." in out


def test_failure_is_reported_with_message_and_does_not_raise(capsys):
    assert conferir(passes, fails) is False
    out = capsys.readouterr().out
    assert "✗ Um teste que falha: deu 1" in out and "1 de 2 passaram." in out


def test_unsolved_exercise_is_reported_as_unsolved(capsys):
    assert conferir(unsolved) is False
    assert "✗ unsolved: exercício ainda não resolvido" in capsys.readouterr().out


def test_any_other_error_is_shown_and_does_not_stop_the_rest(capsys):
    assert conferir(crashes, passes) is False
    out = capsys.readouterr().out
    assert "ZeroDivisionError" in out and "✓ Um teste que passa" in out


def test_strict_mode_raises(monkeypatch, capsys):
    monkeypatch.setenv("CURSO_ESTRITO", "1")
    with pytest.raises(AssertionError):
        conferir(fails)
    assert conferir(passes) is True
