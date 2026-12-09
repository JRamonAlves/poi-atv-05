"""Gera gráficos e tabelas a partir de resultados/<cenário>/.

Uso: uv run --no-project --with pandas --with matplotlib python analise/analisar.py
"""
import gzip
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
RES = RAIZ / "resultados"
SAIDA = RES / "graficos"
SAIDA.mkdir(parents=True, exist_ok=True)

CENARIOS = {"0-base": "Sem autoscaling", "1-hpa": "HPA", "2-vpa": "VPA"}
CORES = {"0-base": "#257de0", "1-hpa": "#f47230", "2-vpa": "#00b894"}
APPS = {"cpu": "api-cpu-bound", "io": "api-io-bound", "memory": "api-memory-bound"}
JANELA = 15  # segundos por ponto nas séries temporais
FASES = [(0, 60, "2 VUs"), (60, 180, "2→8"), (180, 300, "8→16"), (300, 360, "16→2")]
PICO = (240, 300)  # janela de maior carga (12 a 16 VUs)

TEXTO, TEXTO2, GRADE = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": GRADE, "axes.labelcolor": TEXTO2,
    "xtick.color": TEXTO2, "ytick.color": TEXTO2, "axes.titlecolor": TEXTO,
    "axes.grid": True, "grid.color": GRADE, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
})


def cpu_m(v):
    v = str(v).strip()
    if v in ("", "nan", "<none>", "None"):
        return float("nan")
    return float(v[:-1]) if v.endswith("m") else float(v) * 1000


def mem_mi(v):
    v = str(v).strip()
    if v in ("", "nan", "<none>", "None"):
        return float("nan")
    m = re.fullmatch(r"([\d.]+)([A-Za-z]*)", v)
    if not m:
        return float("nan")
    n, u = float(m.group(1)), m.group(2)
    fator = {"": 1 / 2**20, "k": 1e3 / 2**20, "M": 1e6 / 2**20, "G": 1e9 / 2**20,
             "Ki": 1 / 1024, "Mi": 1, "Gi": 1024}.get(u)
    return n * fator if fator else float("nan")


def app_do_pod(pod):
    return pod.rsplit("-", 2)[0]


def carregar(cen):
    d = RES / cen
    with gzip.open(d / "k6.csv.gz", "rt") as f:
        k6 = pd.read_csv(f, usecols=["metric_name", "timestamp", "metric_value", "scenario", "status"])
    k6 = k6[k6.metric_name.isin(["http_req_duration", "http_req_failed"])]
    t0 = k6.timestamp.min()
    k6["t"] = k6.timestamp - t0
    k6["app"] = k6.scenario.map(APPS)

    def ler(nome):
        p = d / nome
        df = pd.read_csv(p) if p.exists() and p.stat().st_size else pd.DataFrame()
        if "ts" in df:
            df["t"] = df.ts - t0
        return df

    top = ler("top.csv")
    if not top.empty:
        top["app"] = top.pod.map(app_do_pod)
    pods = ler("pods.csv")
    if not pods.empty:
        pods["cpu_req"] = pods.cpu_request.map(cpu_m)
        pods["mem_req"] = pods.mem_request.map(mem_mi)
    vpa = ler("vpa.csv")
    if not vpa.empty:
        for c in ["cpu_alvo", "cpu_min", "cpu_max"]:
            vpa[c] = vpa[c].map(cpu_m)
        for c in ["mem_alvo", "mem_min", "mem_max"]:
            vpa[c] = vpa[c].map(mem_mi)
    return dict(k6=k6, top=top, rep=ler("replicas.csv"), pods=pods, vpa=vpa, hpa=ler("hpa.csv"))


def series(dados, app):
    k6 = dados["k6"]
    dur = k6[(k6.app == app) & (k6.metric_name == "http_req_duration") & (k6.t < 360) & (k6.status == 200)].copy()
    dur["j"] = (dur.t // JANELA) * JANELA
    g = dur.groupby("j").metric_value
    lat = pd.DataFrame({"p95": g.quantile(0.95) / 1000, "rps": g.size() / JANELA})
    top = dados["top"]
    rec = pd.DataFrame()
    if not top.empty:
        a = top[top.app == app].groupby("t").agg(cpu=("cpu_m", "sum"), mem=("mem_mi", "sum"))
        rec = a
    rep = dados["rep"]
    r = rep[rep.deployment == app].set_index("t").prontas if not rep.empty else pd.Series(dtype=float)
    return lat, rec, r


def resumo(dados, cen, app):
    k6 = dados["k6"]
    sel = k6[k6.app == app]
    todas = sel[sel.metric_name == "http_req_duration"]
    dur = todas[todas.status == 200]
    falhas = todas[todas.status != 200]
    duracao = 360
    pico = dur[(dur.t >= PICO[0]) & (dur.t < PICO[1])]
    top = dados["top"]
    em_carga = top[(top.app == app) & (top.t >= 0) & (top.t <= 360)] if not top.empty else top
    cpu_t = em_carga.groupby("t").cpu_m.sum() if not em_carga.empty else pd.Series(dtype=float)
    mem_t = em_carga.groupby("t").mem_mi.sum() if not em_carga.empty else pd.Series(dtype=float)
    rep = dados["rep"]
    rep_app = rep[(rep.deployment == app)] if not rep.empty else rep
    pods = dados["pods"]
    pa = pods[(pods.app == app)] if not pods.empty else pods
    ms = dur.metric_value
    return {
        "aplicação": app, "cenário": CENARIOS[cen],
        "respostas 200": len(dur),
        "falhas": len(falhas),
        "segundos com falha": falhas.t.nunique(),
        "vazão média (req/s)": round(len(dur) / duracao, 2),
        "vazão no pico (req/s)": round(len(pico) / (PICO[1] - PICO[0]), 2),
        "latência média (ms)": round(ms.mean(), 1),
        "p50 (ms)": round(ms.quantile(0.5), 1),
        "p95 (ms)": round(ms.quantile(0.95), 1),
        "p99 (ms)": round(ms.quantile(0.99), 1),
        "p95 no pico (ms)": round(pico.metric_value.quantile(0.95), 1) if len(pico) else float("nan"),
        "CPU média (m)": round(cpu_t.mean(), 0) if len(cpu_t) else float("nan"),
        "CPU máx. (m)": round(cpu_t.max(), 0) if len(cpu_t) else float("nan"),
        "memória máx. (Mi)": round(mem_t.max(), 0) if len(mem_t) else float("nan"),
        "réplicas máx.": int(rep_app.prontas.max()) if len(rep_app) else float("nan"),
        "CPU request final (m)": pa[pa.t == pa.t.max()].cpu_req.max() if len(pa) else float("nan"),
        "mem. request final (Mi)": round(pa[pa.t == pa.t.max()].mem_req.max(), 0) if len(pa) else float("nan"),
    }


def marcar_fases(ax, rotulos=False):
    for ini, fim, nome in FASES:
        ax.axvline(ini, color=GRADE, lw=0.8, zorder=0)
        if rotulos:
            ax.text((ini + fim) / 2, 1.02, nome, transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=8, color=TEXTO2)
    ax.axvline(360, color=GRADE, lw=0.8, zorder=0)


def grafico_app(todos, app):
    fig, axs = plt.subplots(5, 1, figsize=(8, 10.5), sharex=True)
    titulos = ["Latência p95 das respostas 200 (s)", "Vazão de respostas 200 (req/s)", "CPU usada, soma dos pods (milicores)",
               "Memória usada, soma dos pods (MiB)", "Réplicas prontas"]
    for cen, dados in todos.items():
        lat, rec, rep = series(dados, app)
        kw = dict(color=CORES[cen], lw=2, label=CENARIOS[cen])
        axs[0].plot(lat.index, lat.p95, **kw)
        axs[1].plot(lat.index, lat.rps, **kw)
        if not rec.empty:
            axs[2].plot(rec.index, rec.cpu, **kw)
            axs[3].plot(rec.index, rec.mem, **kw)
        if len(rep):
            axs[4].step(rep.index, rep.values, where="post", **kw)
    for ax, t in zip(axs, titulos):
        ax.set_title(t, loc="left", fontsize=9, pad=16 if ax is axs[0] else 6)
        marcar_fases(ax, rotulos=(ax is axs[0]))
        ax.set_ylim(bottom=0)
    axs[4].yaxis.get_major_locator().set_params(integer=True)
    axs[-1].set_xlabel("segundos desde o início da carga")
    axs[-1].set_xlim(-30, 420)
    fig.suptitle(app, x=0.01, y=0.995, ha="left", fontsize=12, color=TEXTO)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", ncols=3, bbox_to_anchor=(0.99, 1.0))
    fig.savefig(SAIDA / f"{app}.png", dpi=150)
    plt.close(fig)


def grafico_vpa(dados):
    vpa, pods = dados["vpa"], dados["pods"]
    if vpa.empty:
        return
    fig, axs = plt.subplots(3, 2, figsize=(8, 7), sharex=True)
    for i, app in enumerate(APPS.values()):
        v = vpa[vpa.vpa == app]
        p = pods[(pods.app == app) & (pods.fase == "Running")].groupby("t").agg(cpu=("cpu_req", "max"), mem=("mem_req", "max"))
        for j, (col, req, nome) in enumerate([("cpu", "cpu", "CPU (milicores)"), ("mem", "mem", "Memória (MiB)")]):
            ax = axs[i, j]
            ax.fill_between(v.t, v[f"{col}_min"], v[f"{col}_max"].clip(upper=v[f"{col}_alvo"].max() * 3 if len(v) else None),
                            color=CORES["2-vpa"], alpha=0.15, lw=0, label="faixa recomendada")
            ax.plot(v.t, v[f"{col}_alvo"], color=CORES["2-vpa"], lw=2, label="recomendação (alvo)")
            ax.step(p.index, p[req], where="post", color=TEXTO, lw=1.2, ls="--", label="request do pod")
            ax.set_title(f"{app}: {nome}", loc="left", fontsize=9)
            marcar_fases(ax)
            ax.set_ylim(bottom=0)
    for ax in axs[-1]:
        ax.set_xlabel("segundos desde o início da carga")
        ax.set_xlim(-30, 420)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", ncols=3, bbox_to_anchor=(0.01, 1.0))
    fig.savefig(SAIDA / "vpa-recomendacoes.png", dpi=150)
    plt.close(fig)


def grafico_comparativo(tab):
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.2))
    apps = list(APPS.values())
    largura = 0.26
    for k, (cen, nome) in enumerate(CENARIOS.items()):
        t = tab[tab["cenário"] == nome].set_index("aplicação").reindex(apps)
        xs = [i + (k - 1) * largura for i in range(len(apps))]
        axs[0].bar(xs, t["vazão no pico (req/s)"], width=largura * 0.92, color=CORES[cen], label=nome)
        axs[1].bar(xs, t["p95 no pico (ms)"] / 1000, width=largura * 0.92, color=CORES[cen], label=nome)
    for ax, tit in zip(axs, ["Vazão no pico de carga (req/s)", "Latência p95 no pico de carga (s)"]):
        ax.set_xticks(range(len(apps)), [a.replace("api-", "") for a in apps])
        ax.set_title(tit, loc="left", fontsize=9)
        ax.grid(axis="x", visible=False)
    axs[0].legend(loc="upper left", ncols=3, bbox_to_anchor=(0, 1.25))
    fig.tight_layout()
    fig.savefig(SAIDA / "comparativo-pico.png", dpi=150)
    plt.close(fig)


def main():
    todos = {c: carregar(c) for c in CENARIOS if (RES / c / "k6.csv.gz").exists()}
    if not todos:
        sys.exit("nenhum resultado em resultados/")
    linhas = [resumo(d, c, a) for c, d in todos.items() for a in APPS.values()]
    tab = pd.DataFrame(linhas).sort_values(["aplicação", "cenário"], key=lambda s: s.map(
        {**{v: i for i, v in enumerate(CENARIOS.values())}, **{a: i for i, a in enumerate(APPS.values())}}))
    tab.to_csv(RES / "resumo.csv", index=False)
    (RES / "resumo.md").write_text(tab.to_markdown(index=False) + "\n")
    for app in APPS.values():
        grafico_app(todos, app)
    if "2-vpa" in todos:
        grafico_vpa(todos["2-vpa"])
    grafico_comparativo(tab)
    print(tab.to_string(index=False))


if __name__ == "__main__":
    main()
