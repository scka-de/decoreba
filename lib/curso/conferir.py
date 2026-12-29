"""Confere os exercícios de uma aula e mostra o resultado de cada teste."""

from __future__ import annotations

import os
from collections.abc import Callable

STRICT_VARIABLE = "CURSO_ESTRITO"


def _describe(test: Callable[[], None]) -> str:
    doc = (test.__doc__ or "").strip()
    return doc.splitlines()[0] if doc else test.__name__


def conferir(*tests: Callable[[], None]) -> bool:
    """Roda cada teste, mostra o que passou e o que falhou, e devolve True se todos passaram.

    Um teste é uma função sem argumentos que usa `assert`. A primeira linha da
    docstring, quando existe, é o texto mostrado ao aluno.

    Com a variável de ambiente CURSO_ESTRITO=1, uma falha levanta AssertionError.
    É assim que a verificação automática roda as aulas de autoria.
    """
    failures: list[str] = []
    for test in tests:
        label = _describe(test)
        try:
            test()
        except NotImplementedError:
            failures.append(label)
            print(f"✗ {label}: exercício ainda não resolvido")
        except AssertionError as error:
            failures.append(label)
            detail = f": {error}" if str(error) else ""
            print(f"✗ {label}{detail}")
        except Exception as error:  # noqa: BLE001 - o aluno precisa ver qualquer erro do próprio código
            failures.append(label)
            print(f"✗ {label}: {type(error).__name__}: {error}")
        else:
            print(f"✓ {label}")

    total = len(tests)
    passed = total - len(failures)
    print(f"\n{passed} de {total} passaram.")

    if failures and os.environ.get(STRICT_VARIABLE) == "1":
        raise AssertionError(f"{len(failures)} teste(s) falharam: " + "; ".join(failures))
    return not failures
