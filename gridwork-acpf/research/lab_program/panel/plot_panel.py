"""Plot the registered voltage and terminal differences, keeping the six grids in frozen order."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path(__file__).resolve().parent
pairs = json.loads((folder/"ledger.json").read_bytes())["pairs"]
names = ["case10ba","case74ds","case1197","case59","case2737sop","case2848rte"]
lookup = {(r["case"],r["profile"]):r for r in pairs}
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"svg.fonttype":"none","svg.hashsalt":"panel-2026-12"})
fig, axes = plt.subplots(1,2,figsize=(10.5,4.1),sharey=True)
for ax,key,limit,title in zip(axes,("max_vm_pu","max_terminal_component_pu"),(1e-4,1e-3),
                               ("Maximum bus voltage gap (pu)","Maximum branch P or Q gap (pu)")):
    ax.set_xscale("log")
    ax.axvline(limit,color="#697682",linestyle="--",linewidth=1,label="Registered materiality threshold")
    for profile,dy,marker,color in (("basic",.12,"o","#215986"),("qlim",-.12,"s","#b95028")):
        ax.scatter([lookup[n,profile][key] for n in names],[i+dy for i in range(len(names))],
                   marker=marker,color=color,label=profile,zorder=3,s=32)
    ax.set_xlabel(title)
    ax.grid(axis="x",color="#dfe5eb")
    ax.set_axisbelow(True)
    ax.spines[["top","right"]].set_visible(False)
axes[0].set_yticks(range(len(names)),names)
axes[0].invert_yaxis()
handles,labels=axes[1].get_legend_handles_labels()
fig.legend([handles[i] for i in (1,2,0)],["Basic","Reactive limits","Registered threshold"],
           frameon=False,loc="lower center",ncols=3)
fig.suptitle("One of twelve native solver comparisons crossed the study thresholds",fontsize=14)
fig.subplots_adjust(left=.15,right=.98,top=.84,bottom=.24,wspace=.12)
fig.savefig(folder/"panel-voltage.svg",metadata={"Date":None},bbox_inches="tight")
