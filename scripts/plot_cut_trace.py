"""Draw one question cut by the caller as a PNG: the caller, the agent, its LLM
calls and its tools on four rows, with the cut marked. It shows what Jaeger's
waterfall of the same trace shows, without the other spans.

  python scripts/plot_cut_trace.py docs/img/cut-4s.png traces/disconnect/gpu3-cut.json

needs the "plot" extra. Times are counted as in plot_cut.py, so the two
figures agree: seconds from when AgentCore received the question (the start of
the agent Runtime's AgentCore.Runtime.Invoke), all on AWS's clocks, since the
caller's can be off by up to a second (DESIGN §7 20). The caller's row and the
cut are its caller.cut_after_s from that start; they are late by the time the
question took to arrive (0.4 to 0.65 s through AgentCore, DESIGN §8).
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tracing.published import from_otlp

# Same colors as plot_cut.py and plot_breakdown.py.
_CALLER = "#52514e"
_AGENT = "#2a78d6"
_LLM = "#eda100"
_TOOL = "#3a9e6f"
_CUT = "#d0453b"
_TEXT = "#0b0b0b"
_MUTED = "#52514e"
_GRID = "#e4e3df"
_SURFACE = "#fcfcfb"
# The service name of the agent Runtime, as AgentCore reports it.
_AGENT_RUNTIME = "agent_latency_tracer_agent."
_installed = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
plt.rcParams["font.family"] = [f for f in ("Yu Gothic", "Meiryo", "Noto Sans CJK JP", "IPAexGothic")
                               if f in _installed] + ["sans-serif"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("png", type=Path)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    spans = from_otlp(json.loads(args.trace.read_text(encoding="utf-8")))

    received = min(s["start_time_unix_nano"] / 1e9 for s in spans
                   if s["name"] == "AgentCore.Runtime.Invoke" and s["resource"].get("service.name", "").startswith(_AGENT_RUNTIME))

    def times(prefix: str) -> list[tuple[float, float]]:
        return sorted((s["start_time_unix_nano"] / 1e9 - received, s["end_time_unix_nano"] / 1e9 - received) for s in spans
                      if s["resource"].get("service.name") == "agent" and s["name"].startswith(prefix))

    cut, = (s["attributes"]["caller.cut_after_s"] for s in spans if s["name"] == "InvokeAgentRuntime")
    (agent_start, agent_end), = times("invoke_agent")
    llm = times("chat ")
    rows = [
        ("呼び出し側", [(0.0, cut)], _CALLER, 1.0),
        ("エージェント", [(agent_start, agent_end)], _AGENT, 0.3),
        ("LLMの生成", llm, _LLM, 1.0),
        ("ツール", times("execute_tool"), _TOOL, 1.0),
    ]
    right = agent_end * 1.07

    fig, ax = plt.subplots(figsize=(9, 2.6), dpi=150)
    fig.patch.set_facecolor(_SURFACE)
    ax.set_facecolor(_SURFACE)
    ax.axvspan(cut, agent_end, color=_CUT, alpha=0.06, linewidth=0)
    for i, (label, bars, color, alpha) in enumerate(rows):
        y = len(rows) - 1 - i
        for start, stop in bars:
            ax.barh(y, stop - start, left=start, height=0.5, color=color, alpha=alpha,
                    edgecolor=_SURFACE, linewidth=1)
        ax.text(-0.5, y, label, va="center", ha="right", fontsize=9, color=_TEXT)
    for n, (start, stop) in enumerate(llm, 1):
        # Name the calls long enough to hold their label; the first one fits only its number.
        text = f"{n}回目 {stop - start:.1f}秒" if stop - start > 4 else f"{n}回目"
        ax.text((start + stop) / 2, 1, text, va="center", ha="center", fontsize=8, color=_TEXT)
    ax.text(agent_end + 0.3, 2, f"{agent_end:.1f}秒", va="center", fontsize=8.5, color=_MUTED)
    ax.axvline(cut, color=_CUT, linewidth=2)
    top = len(rows) - 0.45
    ax.text(cut + 0.3, top, f"{cut:g}秒で切った", va="center", fontsize=9, color=_CUT)
    ax.text(agent_end - 0.3, top, "ここから先は誰にも届かない", va="center", ha="right", fontsize=9, color=_CUT)

    ax.set_yticks([])
    ax.set_xlim(0, right)
    ax.set_ylim(-0.6, len(rows) - 0.1)
    ax.set_xlabel("AgentCoreが質問を受けてからの秒数", fontsize=8.5, color=_MUTED)
    ax.tick_params(axis="x", colors=_MUTED, labelsize=8.5)
    ax.grid(axis="x", color=_GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(_GRID)
    fig.tight_layout()
    args.png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.png, facecolor=_SURFACE)


if __name__ == "__main__":
    main()
