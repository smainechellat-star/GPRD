"""Generates Matplotlib comparative graphs from stored data."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


class ChartBuilder:
    def __init__(self, output_dir):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def mineral_comparison_chart(self, samples_data, filename="minerals_comparison.png"):
        if not samples_data:
            return None

        mineral_names = set()
        for s in samples_data:
            for c in s["components"]:
                if c.name:
                    mineral_names.add(c.name)
        mineral_names = sorted(mineral_names)[:8]
        if not mineral_names:
            return None

        fig, ax = plt.subplots(figsize=(8, 5))
        x = list(range(len(samples_data)))
        width = 0.8 / max(1, len(mineral_names))

        for i, mineral in enumerate(mineral_names):
            vals = []
            for s in samples_data:
                v = next(
                    (c.percentage or 0 for c in s["components"] if c.name == mineral), 0
                )
                vals.append(v)
            offsets = [xx + i * width for xx in x]
            ax.bar(offsets, vals, width, label=mineral)

        ax.set_xticks([xx + width * len(mineral_names) / 2 for xx in x])
        ax.set_xticklabels([s["sample_code"] for s in samples_data], rotation=30)
        ax.set_ylabel("Abundance (%)")
        ax.set_title("Mineralogical composition by sample")
        ax.legend(fontsize=8)
        plt.tight_layout()
        out = self.output_dir / filename
        fig.savefig(out, dpi=150)
        plt.close(fig)
        return str(out)