"""Gera as figuras da auditoria a partir dos CSVs derivados."""
import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from scripts.analisar_limiares import BETAS, DESTINO, EXEMPLOS, PREFIXO
from src.config import LIMIARES_COMPARACAO, LIMIAR_APROVACAO


CORES = ("#1B1B1B", "#A44700", "#14669C", "#517027", "#8A4277")
MARCAS = ("o", "s", "D", "^", "v")
TRACOS = ("-", "--", "-", "-.", ":")


def ler(nome):
    with (DESTINO / f"{PREFIXO}{nome}.csv").open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def salvar(fig, nome):
    caminho = DESTINO / f"{PREFIXO}{nome}.png"
    with caminho.open("xb") as arquivo:
        fig.savefig(arquivo, format="png", dpi=240, facecolor="white")
    plt.close(fig)


def beta():
    simulacao = ler("simulacao")
    linhas = [r for r in simulacao if r["limiar_beta"]]
    referencia = float(next(r["acuracia"] for r in simulacao if r["k"] == "16"))
    fig, axs = plt.subplots(1, 2, figsize=(10, 4.2), layout="constrained")
    for index, j in enumerate(("", "0.3", "0.5", "0.7", "0.9")):
        grupo = [r for r in linhas if r["limiar_judge"] == j]
        label = "Sem Judge" if not j else f"Judge {j.replace('.', ',')}"
        for ax, campo in zip(axs, ("acuracia", "economia_simulada"), strict=True):
            ax.plot(range(len(grupo)), [float(r[campo]) for r in grupo], marker=MARCAS[index],
                    linestyle=TRACOS[index], color=CORES[index], label=label, markersize=5)
    fig.suptitle("Limiar Beta, acurácia e economia simulada · 200 problemas")
    for ax, rotulo in zip(axs, ("Acurácia por problema", "Gerações poupadas vs. fixa 16"), strict=True):
        for b in LIMIARES_COMPARACAO:
            pos = BETAS.index(b)
            ax.axvspan(pos - .15, pos + .15, color="#ECEEF0", zorder=0)
        ax.set(xlabel="Limiar Beta testado", ylabel=rotulo, ylim=(0, 1),
               xticks=range(len(BETAS)), xticklabels=[f"{b:.2f}".replace(".", ",") for b in BETAS])
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(axis="y", alpha=.25)
    axs[0].axhline(referencia, color="#777777", linestyle=":", linewidth=1, label=f"Fixa 16 · {referencia:.0%}")
    axs[0].legend(loc="lower right", fontsize=8, ncols=2)
    salvar(fig, "curvas_beta")


def judge():
    linhas = [r for r in ler("judge") if r["escopo"] == "extraíveis"]
    x = [float(r["limiar_judge"]) for r in linhas]
    fig, axs = plt.subplots(1, 2, figsize=(9.2, 4), layout="constrained")
    fig.suptitle("Desempenho do Judge por limiar · 3.132 soluções com rótulo numérico")
    for i, (campo, nome) in enumerate((
        ("recall", "Recall"), ("precisao", "Precisão"), ("especificidade", "Especificidade"), ("acuracia", "Acurácia"),
    )):
        axs[0].plot(x, [float(r[campo]) for r in linhas], marker=MARCAS[i], color=CORES[i],
                    linestyle=TRACOS[i], label=nome)
    axs[0].set(ylabel="Proporção", ylim=(0, 1.055))
    axs[0].yaxis.set_major_formatter(PercentFormatter(1))
    largura = .065
    for i, (campo, nome) in enumerate((("fn", "Falsos negativos"), ("fp", "Falsos positivos"))):
        contagens = [int(r[campo]) for r in linhas]
        barras = axs[1].bar([t + largura * (i - .5) for t in x], contagens, largura,
                            color=CORES[i + 1], hatch=("", "//")[i], label=nome)
        axs[1].bar_label(barras, padding=2, fontsize=8)
    axs[1].set(ylabel="Soluções", ylim=(0, 1750))
    for ax in axs:
        ax.axvline(LIMIAR_APROVACAO, color="#A9A9A9", linestyle=":", zorder=0)
        ax.set(xlabel="Limiar do Judge", xticks=x, xticklabels=[str(v).replace(".", ",") for v in x])
        ax.grid(axis="y", alpha=.25)
        ax.legend(loc="center right" if ax is axs[0] else "upper center", fontsize=8)
    salvar(fig, "curvas_judge")


def trajetorias():
    linhas = ler("exemplos")
    fig, axs = plt.subplots(1, 3, figsize=(10.2, 3.7), sharey=True, layout="constrained")
    fig.suptitle("Trajetórias armazenadas · probabilidade Beta das duas respostas líderes")
    for ax, indice in zip(axs, EXEMPLOS, strict=True):
        grupo = [r for r in linhas if int(r["indice"]) == indice]
        x = [int(r["passo"]) for r in grupo]
        y = [float(r["prob_beta"]) if r["prob_beta"] else float("nan") for r in grupo]
        ax.plot(x, y, "o-", color=CORES[2], markersize=3, linewidth=1.2)
        for b, estilo in zip(LIMIARES_COMPARACAO, ("--", ":"), strict=True):
            ax.axhline(b, color="#555555", linestyle=estilo, linewidth=.8, label=f"β ≥ {b:.2f}".replace(".", ","))
            pos = next((i for i, v in enumerate(y) if v >= b), None)
            if pos is not None:
                ax.scatter(x[pos], y[pos], color=CORES[1], marker="x", zorder=3)
        ax.set(title=f"Problema {indice}", xlabel="Gerações acumuladas", xticks=(1, 4, 8, 12, 16), ylim=(.45, 1.015))
        ax.grid(alpha=.23)
    axs[0].set_ylabel("Probabilidade Beta · eixo 0,45–1,00")
    axs[-1].legend(loc="lower right", fontsize=8)
    salvar(fig, "trajetorias_beta")


if __name__ == "__main__":
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    beta()
    judge()
    trajetorias()
