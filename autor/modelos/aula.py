# ---
# jupyter:
#   curso:
#     gpu: false
# ---

# %% [markdown]
# # Quanto dá para confiar em uma acurácia medida em 50 exemplos?
#
# **Modelo de aula** · 30 minutos · roda em CPU
#
# Você testou um classificador em 50 exemplos e ele acertou 41, ou seja, 82%.
# Um colega testou outro classificador nos mesmos 50 exemplos e conseguiu 86%.
# O dele é melhor?
#
# **Ao terminar, você consegue:** dizer quanto uma acurácia medida pode variar só
# por causa dos exemplos que caíram no teste, e calcular essa margem.
#
# **Você precisa saber:** média e desvio padrão (módulo 0, aula de estatística) e
# criar arrays com NumPy (módulo 0, aula de NumPy).

# %%
import matplotlib.pyplot as plt
import numpy as np
from ipywidgets import FloatSlider, IntSlider, interact

from curso import conferir

# %% [markdown]
# ## Ideia: a mesma medida, repetida, dá números diferentes
#
# ### Intuição
#
# Imagine que o classificador acerta 80% de todos os exemplos que existem. Você
# não tem todos: tem os 50 que separou para o teste. Nesses 50 pode ter caído um
# pouco mais de exemplos fáceis, ou um pouco mais de difíceis. A acurácia que
# você mede é 80% mais ou menos essa sorte.
#
# Se outra pessoa separasse outros 50 exemplos, mediria outro número. Nenhum dos
# dois está errado. A pergunta útil é de que tamanho é esse "mais ou menos".

# %% [markdown]
# ### Código
#
# Dá para ver essa sorte simulando. A função abaixo repete o teste muitas vezes,
# cada vez com exemplos novos, e devolve a acurácia medida em cada repetição.

# %%
def simulate_accuracies(true_accuracy, n_examples, n_repeats=2000, seed=0):
    """Acurácia medida em cada uma de n_repeats repetições do teste."""
    rng = np.random.default_rng(seed)
    hits = rng.binomial(n_examples, true_accuracy, size=n_repeats)
    return hits / n_examples


accuracies = simulate_accuracies(true_accuracy=0.8, n_examples=50)
print("Dez medidas do mesmo classificador:", accuracies[:10])
print(f"Menor: {accuracies.min():.2f}   Maior: {accuracies.max():.2f}")

# %% [markdown]
# ### Mexa e observe
#
# Antes de mexer, anote um palpite: para a largura do histograma cair pela
# metade, quantos exemplos a mais você precisa? O dobro?
#
# Depois mova `n_examples` de 50 para 100 e para 200, e repare na largura.

# %%
def show_spread(n_examples=50, true_accuracy=0.8):
    measured = simulate_accuracies(true_accuracy, n_examples)
    plt.figure(figsize=(7, 3))
    plt.hist(measured, bins=np.linspace(0.5, 1.0, 41), color="#3b6ea5")
    plt.axvline(true_accuracy, color="black", linestyle="--", label="acurácia real")
    plt.xlabel("acurácia medida")
    plt.ylabel("repetições")
    plt.title(f"{n_examples} exemplos: desvio padrão das medidas = {measured.std():.3f}")
    plt.legend()
    plt.show()


interact(
    show_spread,
    n_examples=IntSlider(value=50, min=10, max=1000, step=10, continuous_update=False),
    true_accuracy=FloatSlider(value=0.8, min=0.5, max=0.99, step=0.01, continuous_update=False),
);

# %% [markdown]
# ### Fórmula
#
# O desvio padrão que aparece no título do gráfico tem nome: **erro padrão**
# (*standard error*). Para uma proporção $p$ medida em $n$ exemplos, ele vale
#
# $$\text{EP} = \sqrt{\frac{p\,(1 - p)}{n}}$$
#
# O $n$ está dentro de uma raiz quadrada. Por isso dobrar os exemplos não corta
# a largura pela metade: para isso é preciso quatro vezes mais exemplos.

# %% [markdown]
# ## Exercício: `standard_error`
#
# Escreva a função que calcula o erro padrão de uma proporção. Depois rode a
# célula seguinte para conferir.

# %%
def standard_error(p, n):
    """Erro padrão de uma proporção p medida em n exemplos."""
    # SOLUÇÃO: início
    return float(np.sqrt(p * (1 - p) / n))
    # SOLUÇÃO: fim


# %%
def test_known_value():
    """Com p = 0,5 e n = 100, o erro padrão é 0,05"""
    result = standard_error(0.5, 100)
    assert abs(result - 0.05) < 1e-9, f"deu {result}"


def test_shrinks_with_more_examples():
    """Com quatro vezes mais exemplos, o erro padrão cai pela metade"""
    small, large = standard_error(0.8, 50), standard_error(0.8, 200)
    assert abs(large - small / 2) < 1e-9, f"com 50 deu {small:.4f} e com 200 deu {large:.4f}"


def test_matches_simulation():
    """O resultado bate com o desvio padrão das medidas simuladas"""
    simulated = simulate_accuracies(0.8, 50, n_repeats=20000).std()
    assert abs(standard_error(0.8, 50) - simulated) < 0.005, f"a simulação deu {simulated:.4f}"


conferir(test_known_value, test_shrinks_with_more_examples, test_matches_simulation);

# %% [markdown]
# ## De volta ao caso do início
#
# Com a sua função, dá para responder à pergunta do começo da aula.

# %%
error = standard_error(0.82, 50)
print(f"Acurácia medida: 82%, com erro padrão de {100 * error:.1f} pontos percentuais.")
print(f"A diferença para o colega é de 4 pontos: {4 / (100 * error):.1f} erro(s) padrão.")

# %% [markdown]
# Quatro pontos de diferença são menos que um erro padrão. Com 50 exemplos, não
# dá para dizer qual dos dois classificadores é melhor.
#
# ## Fecho
#
# - Uma acurácia medida é a acurácia real mais a sorte dos exemplos que caíram no teste.
# - O tamanho dessa sorte é o erro padrão, $\sqrt{p(1-p)/n}$.
# - Para cortar o erro pela metade, é preciso quatro vezes mais exemplos.
#
# **Para o entregável do módulo:** todo número de acurácia que você publicar vem
# com o erro padrão ao lado.
#
# **Próxima aula:** se a diferença de 4 pontos não basta, de quanto ela precisa ser?
